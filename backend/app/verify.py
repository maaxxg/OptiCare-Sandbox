"""Independent plan verifier (no OR-Tools). Returns a list of violations; empty means valid.

`durations_s` is indexed like `points` in the planner: 0 is the hospital, i + 1 is
request patient i. Pickups are located at the patient, everything else at the hospital."""

from collections import Counter

from app import config
from app.config import Hours, VehicleType
from app.models import PatientIn
from app.plan import Plan, patient_window


def verify(
    patients: list[PatientIn],
    durations_s: list[list[int]],
    plan: Plan,
    vehicle_types: list[VehicleType],
    hours: Hours,
) -> list[str]:
    v: list[str] = []
    index = {p.id: i + 1 for i, p in enumerate(patients)}
    patient_by_id = {p.id: p for p in patients}
    mobility = {p.id: p.mobility for p in patients}
    windows = {p.id: patient_window(p, hours) for p in patients}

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
    last_open_hour = (hours.close_s // 3600) - 1

    for r in plan.routes:
        tag = f"vehicle {r.vehicle}"
        dpid = r.driver_patient_id
        if dpid is None:
            if not (1 <= r.vehicle <= len(vehicle_types)):
                v.append(f"{tag}: unknown vehicle index")
                continue
            vt = vehicle_types[r.vehicle - 1]
            start_loc = 0
        else:
            if dpid not in index:
                v.append(f"{tag}: unknown driver patient {dpid}")
                continue
            driver = patient_by_id[dpid]
            if not driver.own_car:
                v.append(f"{tag}: driver patient {dpid} does not have own_car")
            if r.vehicle <= len(vehicle_types):
                v.append(f"{tag}: driver route uses catalogue vehicle index")
            offered = driver.offered_seats if driver.takes_others else 0
            vt = VehicleType(key="own_car", label_hr="own_car", seats=offered, wheelchair=0, stretcher=0)
            start_loc = index[dpid]

        stops = r.stops
        if len(stops) < 2 or stops[0].kind != "start" or stops[-1].kind != "end":
            v.append(f"{tag}: route must begin with start and finish with end")
            continue
        if dpid is not None:
            if len(stops) < 4 or stops[1].kind != "pickup" or stops[1].patient_id != dpid:
                v.append(f"{tag}: driver route must start with driver {dpid} pickup")
            d_drop = next(
                (idx for idx, st in enumerate(stops) if st.kind == "dropoff" and st.patient_id == dpid),
                None,
            )
            if d_drop is not None:
                d_time = stops[d_drop].time_s
                for after in stops[d_drop + 1 : -1]:
                    if after.kind != "dropoff" or after.time_s != d_time:
                        v.append(f"{tag}: stop after driver {dpid} dropoff")
                        break

        if not (hours.vehicle_start_s <= stops[0].time_s):
            v.append(f"{tag}: starts before the vehicle window")
        if not (stops[-1].time_s <= hours.vehicle_end_s):
            v.append(f"{tag}: ends after the vehicle window")

        seats_load = 0
        wc_load = 0
        st_load = 0
        picked: dict[int, int] = {}  # patient id -> pickup arrival time
        for prev, cur in zip(stops, stops[1:]):
            def loc(s):
                if s.kind == "start":
                    return start_loc
                return index.get(s.patient_id, 0) if s.kind == "pickup" else 0
            if prev.patient_id is not None and prev.patient_id not in index:
                continue
            service = windows[prev.patient_id].boarding_s if prev.kind == "pickup" else 0
            need = prev.time_s + service + durations_s[loc(prev)][loc(cur)]
            if cur.time_s < need:
                v.append(f"{tag}: not enough time between stops ({prev.kind} to {cur.kind})")

        for s in stops:
            if s.kind == "pickup":
                if s.patient_id not in index:
                    continue
                is_driver = dpid is not None and s.patient_id == dpid
                if dpid is None and patient_by_id[s.patient_id].own_car:
                    v.append(f"{tag}: own-car patient {s.patient_id} on catalogue vehicle")
                if dpid is not None and not is_driver and patient_by_id[s.patient_id].own_car:
                    v.append(f"{tag}: own-car patient {s.patient_id} riding as passenger on driver route")
                mob = mobility[s.patient_id]
                if not is_driver:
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
                is_driver = dpid is not None and s.patient_id == dpid
                if s.patient_id in index and not is_driver:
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
                    boarding_s = windows[s.patient_id].boarding_s if s.patient_id in windows else config.BOARDING_MIN * 60
                    ride = s.time_s - (picked[s.patient_id] + boarding_s)
                    if ride > config.MAX_RIDE_MIN * 60:
                        v.append(f"patient {s.patient_id}: ride time {ride // 60} min exceeds the maximum")
                w = windows.get(s.patient_id)
                if w is not None and not (w.earliest_s <= s.time_s <= w.latest_s):
                    v.append(f"patient {s.patient_id}: arrival outside patient window")
                if not (hours.open_s <= s.time_s <= hours.close_s):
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
        if count > hours.slots_per_hour:
            v.append(f"hospital hour {hour:02d}:00: {count} arrivals, max {hours.slots_per_hour}")
    return v
