"""OR-Tools routing: pickup and delivery with time windows, mixed vehicle types, and hospital hourly capacity (S3)."""

import logging
import time

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from app import config
from app.plan import Plan, PlanRoute, PlanStop

log = logging.getLogger("opticare.solver")


class NoSolution(Exception):
    pass


def solve(
    patient_ids: list[int],
    patient_mobilities: list[str],
    loc: list[int],
    durations_s: list[list[int]],
    distances_m: list[list[int]],
    vehicle_caps: list[tuple[int, int, int]],
    hospital_slots_per_hour: int,
    time_limit_s: float | None = None,
) -> Plan:
    """Plan routes for the given (already eligible) patients.

    `loc[i]` is the matrix index of patient `patient_ids[i]` (the matrix has the hospital at 0).
    `vehicle_caps[v]` is `(seats, wheelchair, stretcher)` for vehicle `v`.
    Solver nodes: 0 = depot (hospital); for patient i, node 2i+1 is the pickup and 2i+2 the
    dropoff (a separate node at the hospital, so a vehicle can make several trips).
    Patients that cannot fit are returned in `Plan.unserved` with reason `no_capacity`.
    """
    n = len(patient_ids)
    vehicle_count = len(vehicle_caps)
    where = [0]  # matrix index of every solver node
    for i in range(n):
        where += [loc[i], 0]
    n_nodes = len(where)
    boarding = config.BOARDING_MIN * 60

    def is_pickup(node: int) -> bool:
        return node > 0 and node % 2 == 1

    dist = [[distances_m[where[a]][where[b]] for b in range(n_nodes)] for a in range(n_nodes)]
    dur = [[durations_s[where[a]][where[b]] for b in range(n_nodes)] for a in range(n_nodes)]

    max_arc = max((max(row) for row in dist), default=0) + 1
    penalty = max_arc * (n_nodes + vehicle_count) * 2
    horizon = config.VEHICLE_END * 60
    max_ride = (config.MAX_RIDE_MIN + config.BOARDING_MIN) * 60
    open_h = config.HOSPITAL_OPEN // 60
    close_h = config.HOSPITAL_CLOSE // 60
    pid_to_idx = {pid: i for i, pid in enumerate(patient_ids)}

    def _solve_once(
        min_dropoff_s: list[int],
        forced_drop: set[int],
        iter_limit_s: float,
    ) -> Plan:
        manager = pywrapcp.RoutingIndexManager(n_nodes, vehicle_count, 0)
        routing = pywrapcp.RoutingModel(manager)

        dist_cb = routing.RegisterTransitCallback(
            lambda a, b: dist[manager.IndexToNode(a)][manager.IndexToNode(b)]
        )
        routing.SetArcCostEvaluatorOfAllVehicles(dist_cb)

        def _make_demand_cb(mob_set: tuple[str, ...]):
            def demand(index: int) -> int:
                node = manager.IndexToNode(index)
                if node == 0:
                    return 0
                if patient_mobilities[(node - 1) // 2] not in mob_set:
                    return 0
                return 1 if is_pickup(node) else -1

            return demand

        for dim_name, mob_set, cap_idx in (
            ("seats", ("walks", "cane"), 0),
            ("wheelchair", ("wheelchair",), 1),
            ("stretcher", ("stretcher",), 2),
        ):
            cb = routing.RegisterUnaryTransitCallback(_make_demand_cb(mob_set))
            caps = [vc[cap_idx] for vc in vehicle_caps]
            routing.AddDimensionWithVehicleCapacity(cb, 0, caps, True, dim_name)

        def transit(a: int, b: int) -> int:
            na, nb = manager.IndexToNode(a), manager.IndexToNode(b)
            return dur[na][nb] + (boarding if is_pickup(na) else 0)

        time_cb = routing.RegisterTransitCallback(transit)
        routing.AddDimension(time_cb, horizon, horizon, False, "time")  # slack allows waiting
        time_dim = routing.GetDimensionOrDie("time")

        for v in range(vehicle_count):
            for idx in (routing.Start(v), routing.End(v)):
                time_dim.CumulVar(idx).SetRange(config.VEHICLE_START * 60, config.VEHICLE_END * 60)

        solver = routing.solver()
        for i in range(n):
            p, d = manager.NodeToIndex(2 * i + 1), manager.NodeToIndex(2 * i + 2)
            time_dim.CumulVar(d).SetRange(min_dropoff_s[i], config.HOSPITAL_CLOSE * 60)
            routing.AddPickupAndDelivery(p, d)
            solver.Add(routing.VehicleVar(p) == routing.VehicleVar(d))
            solver.Add(time_dim.CumulVar(p) <= time_dim.CumulVar(d))
            solver.Add(time_dim.CumulVar(d) - time_dim.CumulVar(p) <= max_ride)

            mob = patient_mobilities[i]
            if mob == "wheelchair":
                allowed = [v for v, vc in enumerate(vehicle_caps) if vc[1] >= 1]
            elif mob == "stretcher":
                allowed = [v for v, vc in enumerate(vehicle_caps) if vc[2] >= 1]
            else:
                allowed = [v for v, vc in enumerate(vehicle_caps) if vc[0] >= 1]

            if not allowed:
                log.error("patient %s (%s) has no allowed vehicles after pre-filtering", patient_ids[i], mob)
                routing.AddDisjunction([p, d], 0, 2)
                routing.VehicleVar(p).SetValues([-1])
                routing.VehicleVar(d).SetValues([-1])
            elif i in forced_drop:
                routing.AddDisjunction([p, d], 0, 2)
                routing.VehicleVar(p).SetValues([-1])
                routing.VehicleVar(d).SetValues([-1])
            else:
                routing.VehicleVar(p).SetValues([-1] + allowed)
                routing.VehicleVar(d).SetValues([-1] + allowed)
                routing.AddDisjunction([p, d], penalty, 2)

        params = pywrapcp.DefaultRoutingSearchParameters()
        # PATH_CHEAPEST_ARC (as first planned) often returned an all-dropped plan from which guided
        # local search never recovered (8+ patients); cheapest insertion builds a real first plan.
        params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
        params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
        params.time_limit.FromMilliseconds(int(max(0.1, iter_limit_s) * 1000))

        solution = routing.SolveWithParameters(params)
        if solution is None:
            raise NoSolution()

        plan = Plan()
        for v in range(vehicle_count):
            index = routing.Start(v)
            if routing.IsEnd(solution.Value(routing.NextVar(index))):
                continue
            stops = [PlanStop("start", None, solution.Value(time_dim.CumulVar(index)))]
            index = solution.Value(routing.NextVar(index))
            while not routing.IsEnd(index):
                node = manager.IndexToNode(index)
                pid = patient_ids[(node - 1) // 2]
                kind = "pickup" if is_pickup(node) else "dropoff"
                stops.append(PlanStop(kind, pid, solution.Value(time_dim.CumulVar(index))))
                index = solution.Value(routing.NextVar(index))
            stops.append(PlanStop("end", None, solution.Value(time_dim.CumulVar(index))))
            plan.routes.append(PlanRoute(v + 1, stops))

        for i, pid in enumerate(patient_ids):
            p = manager.NodeToIndex(2 * i + 1)
            if solution.Value(routing.NextVar(p)) == p:
                plan.unserved[pid] = "no_capacity"
        return plan

    limit = config.SOLVER_TIME_LIMIT_S if time_limit_s is None else time_limit_s
    if n <= hospital_slots_per_hour:
        return _solve_once([config.HOSPITAL_OPEN * 60] * n, set(), limit)

    min_dropoff_s = [config.HOSPITAL_OPEN * 60] * n
    forced_drop: set[int] = set()
    deadline = time.monotonic() + limit
    per_iter = max(0.25, limit / 6)

    while True:
        remaining = deadline - time.monotonic()
        plan = _solve_once(min_dropoff_s, forced_drop, min(per_iter, max(0.2, remaining)))

        by_hour: dict[int, list[tuple[int, int]]] = {}
        for r in plan.routes:
            for s in r.stops:
                if s.kind == "dropoff" and s.patient_id is not None:
                    h = min(s.time_s // 3600, close_h - 1)
                    by_hour.setdefault(h, []).append((s.time_s, pid_to_idx[s.patient_id]))

        overflow_hour = next(
            (h for h in sorted(by_hour) if len(by_hour[h]) > hospital_slots_per_hour),
            None,
        )
        if overflow_hour is None:
            return plan

        dropoffs = sorted(by_hour[overflow_hour])
        for _, idx in dropoffs[hospital_slots_per_hour:]:
            if overflow_hour < close_h - 1:
                min_dropoff_s[idx] = max(min_dropoff_s[idx], (overflow_hour + 1) * 3600)
            else:
                forced_drop.add(idx)
