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
