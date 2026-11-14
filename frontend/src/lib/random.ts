import { naselja, granica } from './data';
import { isInside } from './geo';
import type { DepartmentKey, TimeWindow } from './api';
import type { Mobility, Patient } from './patients.svelte';

// Tunable mix (shares are relative weights).
const MOBILITY_MIX: [Mobility, number][] = [
	['walks', 55],
	['cane', 25],
	['wheelchair', 12],
	['stretcher', 8]
];
const DEPARTMENT_MIX: [DepartmentKey, number][] = [
	['interna', 25],
	['radiologija', 20],
	['fizikalna', 20],
	['kirurgija', 15],
	['neurologija', 12],
	['dijaliza', 8]
];
const TIME_WINDOW_MIX: [TimeWindow, number][] = [
	['any', 60],
	['morning', 25],
	['afternoon', 15]
];
const LIVES_ALONE_SHARE = 0.3;
const OWN_CAR_SHARE = 0.15; // only walks / cane
const TAKES_OTHERS_SHARE = 0.5; // of those with a car
const MAX_OFFERED_SEATS = 4;
const TOWN_WEIGHT = 5;
const VILLAGE_WEIGHT = 1;
const JITTER_M = 250;
const JITTER_TRIES = 5;

export type RandomFields = Omit<Patient, 'id' | 'label' | 'day'>;

/** Small seeded PRNG returning values in [0, 1). */
export function mulberry32(seed: number): () => number {
	let a = seed >>> 0;
	return () => {
		a = (a + 0x6d2b79f5) >>> 0;
		let t = a;
		t = Math.imul(t ^ (t >>> 15), t | 1);
		t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
}

function pick<T>(mix: [T, number][], rng: () => number): T {
	const total = mix.reduce((s, [, w]) => s + w, 0);
	let r = rng() * total;
	for (const [v, w] of mix) {
		r -= w;
		if (r < 0) return v;
	}
	return mix[mix.length - 1][0];
}

function randomLocation(rng: () => number): { lat: number; lon: number } {
	const s = pick(
		naselja.map((n) => [n, n.place === 'town' ? TOWN_WEIGHT : VILLAGE_WEIGHT] as [typeof n, number]),
		rng
	);
	const mPerDegLat = 111_320;
	const mPerDegLon = mPerDegLat * Math.cos((s.lat * Math.PI) / 180);
	for (let i = 0; i < JITTER_TRIES; i++) {
		const dist = JITTER_M * Math.sqrt(rng());
		const angle = rng() * 2 * Math.PI;
		const lat = s.lat + (dist * Math.sin(angle)) / mPerDegLat;
		const lon = s.lon + (dist * Math.cos(angle)) / mPerDegLon;
		if (isInside(lat, lon, granica.geometry)) {
			return { lat: Math.round(lat * 1e5) / 1e5, lon: Math.round(lon * 1e5) / 1e5 };
		}
	}
	return { lat: s.lat, lon: s.lon };
}

export function randomPatientFields(rng: () => number): RandomFields {
	const { lat, lon } = randomLocation(rng);
	const mobility = pick(MOBILITY_MIX, rng);
	const department = pick(DEPARTMENT_MIX, rng);
	const timeWindow = pick(TIME_WINDOW_MIX, rng);
	const livesAlone = rng() < LIVES_ALONE_SHARE;
	const independent = mobility === 'walks' || mobility === 'cane';
	const ownCar = independent && rng() < OWN_CAR_SHARE;
	const takesOthers = ownCar && rng() < TAKES_OTHERS_SHARE;
	const offeredSeats = takesOthers ? 1 + Math.floor(rng() * MAX_OFFERED_SEATS) : 0;
	return { lat, lon, mobility, department, timeWindow, livesAlone, ownCar, takesOthers, offeredSeats };
}
