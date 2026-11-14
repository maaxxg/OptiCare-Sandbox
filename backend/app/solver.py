"""OR-Tools routing: pickup and delivery with time windows, one kombi type (S2)."""

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from app import config
from app.plan import Plan, PlanRoute, PlanStop


class NoSolution(Exception):
    pass


def solve(
    patient_ids: list[int],
    loc: list[int],
    durations_s: list[list[int]],
    distances_m: list[list[int]],
    vehicle_count: int,
    vehicle_seats: list[int] | None = None,
    time_limit_s: float | None = None,
) -> Plan:
    """Plan routes for the given (already eligible) patients.

    `loc[i]` is the matrix index of patient `patient_ids[i]` (the matrix has the hospital at 0).
    Solver nodes: 0 = depot (hospital); for patient i, node 2i+1 is the pickup and 2i+2 the
    dropoff (a separate node at the hospital, so a vehicle can make several trips).
    Patients that cannot fit are returned in `Plan.unserved` with reason `no_capacity`.
    """
    n = len(patient_ids)
    where = [0]  # matrix index of every solver node
    for i in range(n):
        where += [loc[i], 0]
    n_nodes = len(where)
    boarding = config.BOARDING_MIN * 60

    def is_pickup(node: int) -> bool:
        return node > 0 and node % 2 == 1

    dist = [[distances_m[where[a]][where[b]] for b in range(n_nodes)] for a in range(n_nodes)]
    dur = [[durations_s[where[a]][where[b]] for b in range(n_nodes)] for a in range(n_nodes)]

    manager = pywrapcp.RoutingIndexManager(n_nodes, vehicle_count, 0)
    routing = pywrapcp.RoutingModel(manager)

    dist_cb = routing.RegisterTransitCallback(
        lambda a, b: dist[manager.IndexToNode(a)][manager.IndexToNode(b)]
    )
    routing.SetArcCostEvaluatorOfAllVehicles(dist_cb)

    def demand(index: int) -> int:
        node = manager.IndexToNode(index)
        return 1 if is_pickup(node) else (-1 if node > 0 else 0)

    demand_cb = routing.RegisterUnaryTransitCallback(demand)
    seats = vehicle_seats if vehicle_seats is not None else [config.VEHICLE_SEATS] * vehicle_count
    routing.AddDimensionWithVehicleCapacity(
        demand_cb, 0, seats, True, "seats"
    )

    def transit(a: int, b: int) -> int:
        na, nb = manager.IndexToNode(a), manager.IndexToNode(b)
        return dur[na][nb] + (boarding if is_pickup(na) else 0)

    horizon = config.VEHICLE_END * 60
    time_cb = routing.RegisterTransitCallback(transit)
    routing.AddDimension(time_cb, horizon, horizon, False, "time")  # slack allows waiting
    time_dim = routing.GetDimensionOrDie("time")

    for v in range(vehicle_count):
        for idx in (routing.Start(v), routing.End(v)):
            time_dim.CumulVar(idx).SetRange(config.VEHICLE_START * 60, config.VEHICLE_END * 60)

    # Penalty larger than any possible route cost, so as many patients as possible are served.
    max_arc = max((max(row) for row in dist), default=0) + 1
    penalty = max_arc * (n_nodes + vehicle_count) * 2

    solver = routing.solver()
    max_ride = (config.MAX_RIDE_MIN + config.BOARDING_MIN) * 60
    for i in range(n):
        p, d = manager.NodeToIndex(2 * i + 1), manager.NodeToIndex(2 * i + 2)
        time_dim.CumulVar(d).SetRange(config.HOSPITAL_OPEN * 60, config.HOSPITAL_CLOSE * 60)
        routing.AddPickupAndDelivery(p, d)
        solver.Add(routing.VehicleVar(p) == routing.VehicleVar(d))
        solver.Add(time_dim.CumulVar(p) <= time_dim.CumulVar(d))
        solver.Add(time_dim.CumulVar(d) - time_dim.CumulVar(p) <= max_ride)
        routing.AddDisjunction([p, d], penalty, 2)

    params = pywrapcp.DefaultRoutingSearchParameters()
    # PATH_CHEAPEST_ARC (as first planned) often returned an all-dropped plan from which guided
    # local search never recovered (8+ patients); cheapest insertion builds a real first plan.
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    limit = config.SOLVER_TIME_LIMIT_S if time_limit_s is None else time_limit_s
    params.time_limit.FromMilliseconds(int(limit * 1000))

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
