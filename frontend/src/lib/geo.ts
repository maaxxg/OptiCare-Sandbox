import type { Polygon, MultiPolygon } from 'geojson';

type Ring = number[][];

function inRing(lat: number, lon: number, ring: Ring): boolean {
	let inside = false;
	for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
		const [xi, yi] = ring[i];
		const [xj, yj] = ring[j];
		if (yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) {
			inside = !inside;
		}
	}
	return inside;
}

function inPolygon(lat: number, lon: number, rings: Ring[]): boolean {
	// First ring is the outer boundary, the rest are holes.
	if (!inRing(lat, lon, rings[0])) return false;
	return !rings.slice(1).some((hole) => inRing(lat, lon, hole));
}

/** Ray casting over Polygon / MultiPolygon (GeoJSON coordinates are [lon, lat]). */
export function isInside(lat: number, lon: number, geometry: Polygon | MultiPolygon): boolean {
	const polygons = geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates;
	return polygons.some((rings) => inPolygon(lat, lon, rings));
}

/** Great-circle distance in metres between two [lat, lon] points. */
export function haversineM(a: [number, number], b: [number, number]): number {
	const r = 6_371_000;
	const toRad = Math.PI / 180;
	const dLat = (b[0] - a[0]) * toRad;
	const dLon = (b[1] - a[1]) * toRad;
	const la1 = a[0] * toRad;
	const la2 = b[0] * toRad;
	const h =
		Math.sin(dLat / 2) ** 2 + Math.cos(la1) * Math.cos(la2) * Math.sin(dLon / 2) ** 2;
	return 2 * r * Math.asin(Math.sqrt(h));
}
