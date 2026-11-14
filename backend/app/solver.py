"""OR-Tools routing: pickup and delivery with time windows, mixed vehicle types, and hospital hourly capacity (S3)."""

import logging
import time

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from app import config
from app.plan import PatientWindow, Plan, PlanRoute, PlanStop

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
    hours: config.Hours,
    time_limit_s: float | None = None,
    patient_windows: list[PatientWindow] | None = None,
    patient_own_car: list[bool] | None = None,
    patient_offered_seats: list[int] | None = None,
) -> Plan:
    """Plan routes for the given (already eligible) patients.

    `loc[i]` is the matrix index of patient `patient_ids[i]` (the matrix has the hospital at 0).
    `vehicle_caps[v]` is `(seats, wheelchair, stretcher)` for catalogue vehicle `v`.
    Solver nodes: 0 = depot (hospital); for patient i, node 2i+1 is the pickup and 2i+2 the
    dropoff (a separate node at the hospital, so a vehicle can make several trips).
    Each eligible own-car patient gets an extra vehicle starting at `1 + 2n + k` (their home)
    and ending at 0 (hospital).
    Patients that cannot fit are returned in `Plan.unserved` with reason `no_capacity`
    (or `no_slot` for own-car patients).
    """
    n = len(patient_ids)
    own_car = patient_own_car or [False] * n
    offered_seats = patient_offered_seats or [0] * n
    num_cat = len(vehicle_caps)
    driver_indices = [i for i in range(n) if own_car[i]]
    driver_vehicle_of = {i: num_cat + k for k, i in enumerate(driver_indices)}
    driver_patient_ids = [patient_ids[i] for i in driver_indices]
    all_vehicle_caps = list(vehicle_caps) + [(offered_seats[i], 0, 0) for i in driver_indices]
    vehicle_count = len(all_vehicle_caps)

    where = [0]  # matrix index of every solver node
    for i in range(n):
        where += [loc[i], 0]
    for i in driver_indices:
        where.append(loc[i])
    n_nodes = len(where)
    starts = [0] * num_cat + [1 + 2 * n + k for k in range(len(driver_indices))]
    ends = [0] * vehicle_count

    if patient_windows is None:
        p_earliest = [hours.open_s] * n
        p_latest = [hours.close_s] * n
        p_boarding = [config.BOARDING_MIN * 60] * n
    else:
        p_earliest = [w.earliest_s for w in patient_windows]
        p_latest = [w.latest_s for w in patient_windows]
        p_boarding = [w.boarding_s for w in patient_windows]

    def is_pickup(node: int) -> bool:
        return 1 <= node <= 2 * n and node % 2 == 1

    dist = [[distances_m[where[a]][where[b]] for b in range(n_nodes)] for a in range(n_nodes)]
    dur = [[durations_s[where[a]][where[b]] for b in range(n_nodes)] for a in range(n_nodes)]

    max_arc = max((max(row) for row in dist), default=0) + 1
    penalty = max_arc * (n_nodes + vehicle_count) * 2
    horizon = hours.vehicle_end_s
    max_ride_s = config.MAX_RIDE_MIN * 60
    open_h = hours.open_s // 3600
    close_h = hours.close_s // 3600
    total_slots = (close_h - open_h) * hours.slots_per_hour
    pid_to_idx = {pid: i for i, pid in enumerate(patient_ids)}
    limit = config.SOLVER_TIME_LIMIT_S if time_limit_s is None else time_limit_s

    def _hour_bounds(h: int) -> tuple[int, int]:
        return h * 3600, (hours.close_s if h == close_h - 1 else (h + 1) * 3600 - 1)

    def _solve_once(
        locked_hour: dict[int, int],
        blocked_hours: list[set[int]],
        forced_drop: set[int],
        iter_limit_s: float,
        use_gls: bool,
    ) -> Plan:
        manager = pywrapcp.RoutingIndexManager(n_nodes, vehicle_count, starts, ends)
        routing = pywrapcp.RoutingModel(manager)

        dist_cb = routing.RegisterTransitCallback(
            lambda a, b: dist[manager.IndexToNode(a)][manager.IndexToNode(b)]
        )
        routing.SetArcCostEvaluatorOfAllVehicles(dist_cb)

        def _make_demand_cb(mob_set: tuple[str, ...]):
            def demand(index: int) -> int:
                node = manager.IndexToNode(index)
                if node == 0 or node > 2 * n:
                    return 0
                pi = (node - 1) // 2
                if own_car[pi] or patient_mobilities[pi] not in mob_set:
                    return 0
                return 1 if is_pickup(node) else -1

            return demand

        for dim_name, mob_set, cap_idx in (
            ("seats", ("walks", "cane"), 0),
            ("wheelchair", ("wheelchair",), 1),
            ("stretcher", ("stretcher",), 2),
        ):
            cb = routing.RegisterUnaryTransitCallback(_make_demand_cb(mob_set))
            caps = [vc[cap_idx] for vc in all_vehicle_caps]
            routing.AddDimensionWithVehicleCapacity(cb, 0, caps, True, dim_name)

        def transit(a: int, b: int) -> int:
            na, nb = manager.IndexToNode(a), manager.IndexToNode(b)
            service = p_boarding[(na - 1) // 2] if is_pickup(na) else 0
            return dur[na][nb] + service

        time_cb = routing.RegisterTransitCallback(transit)
        routing.AddDimension(time_cb, horizon, horizon, False, "time")  # slack allows waiting
        time_dim = routing.GetDimensionOrDie("time")

        for v in range(vehicle_count):
            for idx in (routing.Start(v), routing.End(v)):
                time_dim.CumulVar(idx).SetRange(hours.vehicle_start_s, hours.vehicle_end_s)

        solver = routing.solver()
        active_vars = []
        for i in range(n):
            p, d = manager.NodeToIndex(2 * i + 1), manager.NodeToIndex(2 * i + 2)
            active_vars.append(routing.ActiveVar(d))
            routing.AddPickupAndDelivery(p, d)
            solver.Add(routing.VehicleVar(p) == routing.VehicleVar(d))
            solver.Add(time_dim.CumulVar(p) <= time_dim.CumulVar(d))
            solver.Add(time_dim.CumulVar(d) - time_dim.CumulVar(p) <= max_ride_s + p_boarding[i])

            mob = patient_mobilities[i]
            if own_car[i]:
                dv = driver_vehicle_of[i]
                allowed = [dv]
                solver.Add(time_dim.CumulVar(routing.End(dv)) == time_dim.CumulVar(d))
                solver.Add(
                    routing.NextVar(routing.Start(dv))
                    == p * routing.ActiveVar(p) + routing.End(dv) * (1 - routing.ActiveVar(p))
                )
            else:
                if mob == "wheelchair":
                    allowed = [v for v in range(num_cat) if vehicle_caps[v][1] >= 1]
                elif mob == "stretcher":
                    allowed = [v for v in range(num_cat) if vehicle_caps[v][2] >= 1]
                else:
                    allowed = [v for v, vc in enumerate(all_vehicle_caps) if vc[0] >= 1]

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
                lo, hi = p_earliest[i], p_latest[i]
                if i in locked_hour:
                    hs, he = _hour_bounds(locked_hour[i])
                    lo, hi = max(lo, hs), min(hi, he)
                time_dim.CumulVar(d).SetRange(lo, hi)
                if i not in locked_hour:
                    for bh in blocked_hours[i]:
                        hs, he = _hour_bounds(bh)
                        time_dim.CumulVar(d).RemoveInterval(hs, he)
                routing.VehicleVar(p).SetValues([-1] + allowed)
                routing.VehicleVar(d).SetValues([-1] + allowed)
                routing.AddDisjunction([p, d], penalty, 2)

        if n > total_slots:
            solver.Add(solver.Sum(active_vars) <= total_slots)

        params = pywrapcp.DefaultRoutingSearchParameters()
        # PATH_CHEAPEST_ARC (as first planned) often returned an all-dropped plan from which guided
        # local search never recovered (8+ patients); cheapest insertion builds a real first plan.
        params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
        if use_gls:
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
            driver_pid = driver_patient_ids[v - num_cat] if v >= num_cat else None
            plan.routes.append(PlanRoute(v + 1, stops, driver_patient_id=driver_pid))

        for i, pid in enumerate(patient_ids):
            p = manager.NodeToIndex(2 * i + 1)
            if solution.Value(routing.NextVar(p)) == p:
                plan.unserved[pid] = "no_slot" if own_car[i] else "no_capacity"
        return plan

    empty_blocked: list[set[int]] = [set() for _ in range(n)]
    if n <= hours.slots_per_hour:
        return _solve_once({}, empty_blocked, set(), limit, use_gls=True)

    def _dropoffs_by_hour(plan: Plan) -> dict[int, list[tuple[int, int]]]:
        by_h: dict[int, list[tuple[int, int]]] = {}
        for r in plan.routes:
            for s in r.stops:
                if s.kind == "dropoff" and s.patient_id is not None:
                    h = min(s.time_s // 3600, close_h - 1)
                    by_h.setdefault(h, []).append((s.time_s, pid_to_idx[s.patient_id]))
        return by_h

    locked_hour: dict[int, int] = {}
    blocked_hours = empty_blocked
    forced_drop: set[int] = set()
    deadline = time.monotonic() + limit

    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise NoSolution()
        plan = _solve_once(locked_hour, blocked_hours, forced_drop, min(0.8, remaining), use_gls=False)
        by_hour = _dropoffs_by_hour(plan)
        overflow = [h for h in sorted(by_hour) if len(by_hour[h]) > hours.slots_per_hour]
        if not overflow:
            remaining = deadline - time.monotonic()
            if remaining < 0.3:
                return plan
            polish_locked = dict(locked_hour)
            full_hours = {h for h, items in by_hour.items() if len(items) >= hours.slots_per_hour}
            for h, items in by_hour.items():
                for _, idx in items:
                    polish_locked[idx] = h
            polish_blocked = [
                bh | full_hours if idx not in polish_locked else bh
                for idx, bh in enumerate(blocked_hours)
            ]
            polish_drop = set(forced_drop)
            for idx in range(n):
                if idx not in polish_locked and idx not in polish_drop:
                    if all(
                        not (p_earliest[idx] <= _hour_bounds(hh)[1] and p_latest[idx] >= _hour_bounds(hh)[0])
                        for hh in range(open_h, close_h)
                        if hh not in polish_blocked[idx]
                    ):
                        polish_drop.add(idx)
            try:
                polished = _solve_once(
                    polish_locked, polish_blocked, polish_drop, min(2.0, remaining), use_gls=True
                )
            except NoSolution:
                return plan
            polished_by_h = _dropoffs_by_hour(polished)
            if any(len(v) > hours.slots_per_hour for v in polished_by_h.values()):
                return plan
            return polished

        for h in overflow:
            kept = {idx for _, idx in sorted(by_hour[h])[: hours.slots_per_hour]}
            for idx in kept:
                locked_hour[idx] = h
            for idx in range(n):
                if idx not in kept and idx not in locked_hour:
                    blocked_hours[idx].add(h)
                    if all(
                        not (p_earliest[idx] <= _hour_bounds(hh)[1] and p_latest[idx] >= _hour_bounds(hh)[0])
                        for hh in range(open_h, close_h)
                        if hh not in blocked_hours[idx]
                    ):
                        forced_drop.add(idx)
