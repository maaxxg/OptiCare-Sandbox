"""Independent plan verifier (no OR-Tools). Returns a list of violations; empty means valid.

`durations_s` is indexed like `points` in the planner: 0 is the hospital, i + 1 is
request patient i. Pickups are located at the patient, everything else at the hospital."""

from collections import Counter

from app import config
from app.config import VehicleType
from app.models import PatientIn
from app.plan import Plan

BOARDING_S = config.BOARDING_MIN * 60


def verify(
    patients: list[PatientIn],
    durations_s: list[list[int]],
    plan: Plan,
    vehicle_types: list[VehicleType],
    hospital_slots_per_hour: int,
) -> list[str]:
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
    hourly_dropoffs: Counter = Counter()
    last_open_hour = (config.HOSPITAL_CLOSE // 60) - 1

    for r in plan.routes:
        tag = f"vehicle {r.vehicle}"
        if not (1 <= r.vehicle <= len(vehicle_types)):
            v.append(f"{tag}: unknown vehicle index")
            continue
        vt = vehicle_types[r.vehicle - 1]
        stops = r.stops
        if len(stops) < 2 or stops[0].kind != "start" or stops[-1].kind != "end":
            v.append(f"{tag}: route must begin with start and finish with end")
            continue
        if not (config.VEHICLE_START * 60 <= stops[0].time_s):
            v.append(f"{tag}: starts before the vehicle window")
        if not (stops[-1].time_s <= config.VEHICLE_END * 60):
            v.append(f"{tag}: ends after the vehicle window")

        seats_load = 0
        wc_load = 0
        st_load = 0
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
                mob = mobility[s.patient_id]
                if mob == "wheelchair":
                    if vt.wheelchair < 1:
                        v.append(f"{tag}: wheelchair patient {s.patient_id} on {vt.key} (no wheelchair place)")
                    wc_load += 1
                elif mob == "stretcher":
                    if vt.stretcher < 1:
                        v.append(f"{tag}: stretcher patient {s.patient_id} on {vt.key} (no stretcher place)")
                    st_load += 1
                else:
                    seats_load += 1
                picked[s.patient_id] = s.time_s
            elif s.kind == "dropoff":
                seen_dropoffs[s.patient_id] += 1
                if s.patient_id in index:
                    mob = mobility[s.patient_id]
                    if mob == "wheelchair":
                        wc_load -= 1
                    elif mob == "stretcher":
                        st_load -= 1
                    else:
                        seats_load -= 1
                if s.patient_id not in picked:
                    v.append(f"patient {s.patient_id}: dropoff without an earlier pickup on the same vehicle")
                else:
                    ride = s.time_s - (picked[s.patient_id] + BOARDING_S)
                    if ride > config.MAX_RIDE_MIN * 60:
                        v.append(f"patient {s.patient_id}: ride time {ride // 60} min exceeds the maximum")
                if not (config.HOSPITAL_OPEN * 60 <= s.time_s <= config.HOSPITAL_CLOSE * 60):
                    v.append(f"patient {s.patient_id}: arrival outside hospital hours")
                else:
                    hour = min(s.time_s // 3600, last_open_hour)
                    hourly_dropoffs[hour] += 1
            if seats_load > vt.seats:
                v.append(f"{tag}: {seats_load} seated patients on board, only {vt.seats} seats")
            if wc_load > vt.wheelchair:
                v.append(f"{tag}: {wc_load} wheelchair patients on board, only {vt.wheelchair} places")
            if st_load > vt.stretcher:
                v.append(f"{tag}: {st_load} stretcher patients on board, only {vt.stretcher} places")
            if seats_load < 0 or wc_load < 0 or st_load < 0:
                v.append(f"{tag}: negative load")
        if seats_load != 0 or wc_load != 0 or st_load != 0:
            v.append(f"{tag}: patients still on board at the end")

    for pid in served:
        if seen_dropoffs[pid] != 1:
            v.append(f"patient {pid}: {seen_dropoffs[pid]} dropoffs, expected 1")
    for hour, count in sorted(hourly_dropoffs.items()):
        if count > hospital_slots_per_hour:
            v.append(f"hospital hour {hour:02d}:00: {count} arrivals, max {hospital_slots_per_hour}")
    return v
