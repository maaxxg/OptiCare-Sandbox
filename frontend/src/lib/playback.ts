import type { Route } from './api';
import {
	routeLatLngs,
	stopVertexIndices,
	cumulativeM,
	sampleAt,
	type LatLng
} from './routeGeometry';

export type PatientState = 'waiting' | 'in_vehicle' | 'arrived';

/** Per-route data that does not depend on time, so a frame only does lookups. */
export type Track = {
	route: Route;
	pts: LatLng[];
	cum: number[];
	/** Polyline vertex of every stop. */
	vertex: number[];
	/** Pickup time, dropoff time and whether the patient drives the route. */
	patients: { id: number; pickup: number; dropoff: number; driver: boolean }[];
};

export function buildTracks(routes: Route[]): Track[] {
	return routes.map((route) => {
		const pts = routeLatLngs(route);
		const dropoffs = new Map<number, number>();
		for (const s of route.stops) {
			if (s.kind === 'dropoff' && s.patient_id != null) dropoffs.set(s.patient_id, s.time);
		}
		const patients: Track['patients'] = [];
		for (const s of route.stops) {
			if (s.kind !== 'pickup' || s.patient_id == null) continue;
			const dropoff = dropoffs.get(s.patient_id);
			if (dropoff === undefined) continue;
			const driver = s.patient_id === route.driver_patient_id;
			// A patient-driver is in the car from the start of their route.
			patients.push({ id: s.patient_id, pickup: driver ? route.stops[0].time : s.time, dropoff, driver });
		}
		return { route, pts, cum: cumulativeM(pts), vertex: stopVertexIndices(route, pts), patients };
	});
}

/** First departure and last return over all routes (minutes). */
export function timeRange(tracks: Track[]): { start: number; end: number } | null {
	if (tracks.length === 0) return null;
	let start = Infinity;
	let end = -Infinity;
	for (const { route } of tracks) {
		start = Math.min(start, route.stops[0].time);
		end = Math.max(end, route.stops[route.stops.length - 1].time);
	}
	return { start, end };
}

const flat = (p: LatLng) => ({ x: p[1], y: p[0] });

/** Where one vehicle is at minute `t`, using only the stop times from the plan and the drawn polyline. */
export function positionAt(track: Track, t: number): LatLng {
	const { route, pts, cum, vertex } = track;
	const stops = route.stops;
	const last = stops.length - 1;
	if (t <= stops[0].time) return pts[vertex[0]];
	if (t >= stops[last].time) return pts[vertex[last]];
	let i = 0;
	while (i < last - 1 && stops[i + 1].time <= t) i++;
	const from = stops[i];
	const to = stops[i + 1];
	const leave = from.depart_time ?? from.time;
	if (t <= leave || to.time <= leave) return pts[vertex[i]];
	const f = (t - leave) / (to.time - leave);
	const d = cum[vertex[i]] + f * (cum[vertex[i + 1]] - cum[vertex[i]]);
	return sampleAt(pts, cum, d, flat).point;
}

/** Position of every vehicle at minute `t`, keyed by vehicle number. */
export function vehiclePositionsAt(t: number, tracks: Track[]): Map<number, LatLng> {
	return new Map(tracks.map((tr) => [tr.route.vehicle, positionAt(tr, t)]));
}

/** State of every planned patient at minute `t`. Unserved patients are not included. */
export function patientStateAt(t: number, tracks: Track[]): Map<number, PatientState> {
	const out = new Map<number, PatientState>();
	for (const tr of tracks) {
		for (const p of tr.patients) {
			out.set(p.id, t < p.pickup ? 'waiting' : t < p.dropoff ? 'in_vehicle' : 'arrived');
		}
	}
	return out;
}
