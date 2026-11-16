import { haversineM } from './geo';
import type { Route } from './api';

export type LatLng = [number, number];

/** Polyline of a route: road geometry if present, else the stops joined by straight lines. */
export function routeLatLngs(r: Route): LatLng[] {
	return r.geometry && r.geometry.length >= 2
		? r.geometry
		: r.stops.map((s) => (s.road_point ?? [s.lat, s.lon]) as LatLng);
}

/** Pickup numbers (patient id -> 1, 2, 3 …) in stop order. A patient-driver's own pickup is not numbered. */
export function pickupOrder(r: Route): Map<number, number> {
	const order = new Map<number, number>();
	for (const s of r.stops) {
		if (s.kind !== 'pickup' || s.patient_id == null) continue;
		if (s.patient_id === r.driver_patient_id) continue;
		order.set(s.patient_id, order.size + 1);
	}
	return order;
}

/** Index of the polyline vertex that each stop belongs to (non-decreasing, so out-and-back roads stay in order). */
export function stopVertexIndices(r: Route, pts: LatLng[]): number[] {
	if (pts.length === r.stops.length && !(r.geometry && r.geometry.length >= 2)) {
		return r.stops.map((_, i) => i);
	}
	let cursor = 0;
	return r.stops.map((s) => {
		const target = (s.road_point ?? [s.lat, s.lon]) as LatLng;
		const k = Math.cos((target[0] * Math.PI) / 180);
		let best = cursor;
		let bestD = Infinity;
		for (let i = cursor; i < pts.length; i++) {
			const dy = pts[i][0] - target[0];
			const dx = (pts[i][1] - target[1]) * k;
			const d = dx * dx + dy * dy;
			if (d < bestD) {
				bestD = d;
				best = i;
			}
		}
		cursor = best;
		return best;
	});
}

/** Cumulative length in metres at every vertex. */
export function cumulativeM(pts: LatLng[]): number[] {
	const cum = [0];
	for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + haversineM(pts[i - 1], pts[i]));
	return cum;
}

/** Point at distance `d` along the polyline and its bearing (degrees clockwise from north, zoom independent). */
export function sampleAt(
	pts: LatLng[],
	cum: number[],
	d: number,
	project: (p: LatLng) => { x: number; y: number }
): { point: LatLng; bearing: number } {
	let i = 1;
	while (i < pts.length - 1 && cum[i] < d) i++;
	const a = pts[i - 1];
	const b = pts[i];
	const segLen = cum[i] - cum[i - 1];
	const f = segLen > 0 ? Math.min(1, Math.max(0, (d - cum[i - 1]) / segLen)) : 0;
	const pa = project(a);
	const pb = project(b);
	return {
		point: [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f],
		bearing: (Math.atan2(pb.x - pa.x, pb.y - pa.y) * 180) / Math.PI
	};
}
