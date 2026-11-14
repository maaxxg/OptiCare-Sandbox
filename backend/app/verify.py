"""Independent plan verifier (no OR-Tools). Returns a list of violations; empty means valid.

`durations_s` is indexed like `points` in the planner: 0 is the hospital, i + 1 is
request patient i. Pickups are located at the patient, everything else at the hospital."""

from collections import Counter

from app import config
from app.models import PatientIn
from app.plan import Plan

BOARDING_S = config.BOARDING_MIN * 60


def verify(patients: list[PatientIn], durations_s: list[list[int]], plan: Plan) -> list[str]:
    v: list[str] = []
    index = {p.id: i + 1 for i, p in enumerate(patients)}
    mobility = {p.id: p.mobility for p in patients}

    # Rule 3: every request id exactly once in served or unserved.
    pickups = Counter(s.patient_id for r in plan.routes for s in r.stops if s.kind == "pickup")
    served = set(pickups)
    for pid, n in pickups.items():
        if n > 1:
            v.append(f"patient {pid} picked up {n} times")
    for pid in served | set(plan.unserved):
        if pid not in index:
            v.append(f"unknown patient id {pid}")
    for pid in index:
        in_served, in_unserved = pid in served, pid in plan.unserved
        if in_served and in_unserved:
            v.append(f"patient {pid} is both served and unserved")
        if not in_served and not in_unserved:
            v.append(f"patient {pid} is missing from the plan")

    seen_dropoffs: Counter = Counter()
    for r in plan.routes:
        tag = f"vehicle {r.vehicle}"
        stops = r.stops
        if len(stops) < 2 or stops[0].kind != "start" or stops[-1].kind != "end":
            v.append(f"{tag}: route must begin with start and finish with end")
            continue
        if not (config.VEHICLE_START * 60 <= stops[0].time_s):
            v.append(f"{tag}: starts before the vehicle window")
        if not (stops[-1].time_s <= config.VEHICLE_END * 60):
            v.append(f"{tag}: ends after the vehicle window")

        load = 0
        picked: dict[int, int] = {}  # patient id -> pickup arrival time
        for prev, cur in zip(stops, stops[1:]):
            loc = lambda s: index.get(s.patient_id, 0) if s.kind == "pickup" else 0  # noqa: E731
            if prev.patient_id is not None and prev.patient_id not in index:
                continue
            service = BOARDING_S if prev.kind == "pickup" else 0
            need = prev.time_s + service + durations_s[loc(prev)][loc(cur)]
            if cur.time_s < need:
                v.append(f"{tag}: not enough time between stops ({prev.kind} to {cur.kind})")

        for s in stops:
            if s.kind == "pickup":
                if s.patient_id not in index:
                    continue
                if mobility[s.patient_id] not in ("walks", "cane"):
                    v.append(f"patient {s.patient_id} ({mobility[s.patient_id]}) must not ride in the kombi")
                load += 1
                picked[s.patient_id] = s.time_s
            elif s.kind == "dropoff":
                seen_dropoffs[s.patient_id] += 1
                load -= 1
                if s.patient_id not in picked:
                    v.append(f"patient {s.patient_id}: dropoff without an earlier pickup on the same vehicle")
                else:
                    ride = s.time_s - (picked[s.patient_id] + BOARDING_S)
                    if ride > config.MAX_RIDE_MIN * 60:
                        v.append(f"patient {s.patient_id}: ride time {ride // 60} min exceeds the maximum")
                if not (config.HOSPITAL_OPEN * 60 <= s.time_s <= config.HOSPITAL_CLOSE * 60):
                    v.append(f"patient {s.patient_id}: arrival outside hospital hours")
            if load > config.VEHICLE_SEATS:
                v.append(f"{tag}: {load} patients on board, only {config.VEHICLE_SEATS} seats")
            if load < 0:
                v.append(f"{tag}: negative load")
        if load != 0:
            v.append(f"{tag}: patients still on board at the end")

    for pid in served:
        if seen_dropoffs[pid] != 1:
            v.append(f"patient {pid}: {seen_dropoffs[pid]} dropoffs, expected 1")
    return v
