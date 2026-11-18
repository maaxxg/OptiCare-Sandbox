import type { Mobility, Patient } from './patients.svelte';

export const MAX_PATIENTS = 50;
export const MAX_VEHICLES = 10;
export const OPEN_HOUR_MIN = 6;
export const OPEN_HOUR_MAX = 11;
export const CLOSE_HOUR_MIN = 13;
export const CLOSE_HOUR_MAX = 20;
export const SLOTS_PER_HOUR_MIN = 1;
export const SLOTS_PER_HOUR_MAX = 20;
const TIMEOUT_MS = 30_000;

export const VEHICLE_CATALOGUE = [
	{ key: 'kombi', label: 'Kombi (8 sjedala)', seats: 8, wheelchair: 0, stretcher: 0 },
	{ key: 'kombi_wc', label: 'Kombi s rampom (6+1)', seats: 6, wheelchair: 1, stretcher: 0 },
	{ key: 'sanitet', label: 'Sanitetsko vozilo', seats: 1, wheelchair: 0, stretcher: 1 }
] as const;

export type VehicleTypeKey = (typeof VEHICLE_CATALOGUE)[number]['key'];
export type VehicleIn = { type: VehicleTypeKey };

export const VEHICLE_LABEL: Record<string, string> = Object.fromEntries(
	VEHICLE_CATALOGUE.map((v) => [v.key, v.label])
);

export const DEPARTMENTS = [
	{ key: 'interna', label: 'Interna medicina', durationMin: 30 },
	{ key: 'kirurgija', label: 'Kirurgija', durationMin: 30 },
	{ key: 'neurologija', label: 'Neurologija', durationMin: 45 },
	{ key: 'radiologija', label: 'Radiologija', durationMin: 20 },
	{ key: 'fizikalna', label: 'Fizikalna medicina i rehabilitacija', durationMin: 60 },
	{ key: 'dijaliza', label: 'Dijaliza', durationMin: 240 }
] as const;

export type DepartmentKey = (typeof DEPARTMENTS)[number]['key'];
export type TimeWindow = 'any' | 'morning' | 'afternoon';

// Mirrors backend/app/models.py. Times are minutes since midnight.
export type UnservedReason =
	| 'no_wheelchair_vehicle'
	| 'no_stretcher_vehicle'
	| 'not_reachable'
	| 'no_capacity'
	| 'no_road'
	| 'no_time_slot'
	| 'no_slot';

export type Stop = {
	kind: 'start' | 'pickup' | 'dropoff' | 'end';
	patient_id: number | null;
	lat: number;
	lon: number;
	time: number;
	/** When the vehicle leaves this stop (null for the last stop). */
	depart_time?: number | null;
	road_point?: [number, number] | null;
};
export type Route = {
	vehicle: number;
	driver_patient_id?: number | null;
	stops: Stop[];
	distance_m: number;
	geometry?: [number, number][] | null;
};
export type Served = { patient_id: number; vehicle: number; pickup_time: number; arrival_time: number };
export type Unserved = { patient_id: number; reason: string };
export type Summary = {
	served: number;
	total: number;
	distance_m: number;
	trips: number;
	trips_one_per_patient: number;
};
export type SolveResponse = {
	travel_time_source: 'straight_line' | 'road';
	routes: Route[];
	served: Served[];
	unserved: Unserved[];
	summary: Summary;
};

export type ErrorKey = 'unavailable' | 'timeout' | 'invalid' | 'verification' | 'failed' | 'rate_limited';

export class SolveError extends Error {
	constructor(public key: ErrorKey) {
		super(key);
	}
}

export type Hospital = {
	lat: number;
	lon: number;
	open_hour: number;
	close_hour: number;
	slots_per_hour: number;
};
export type SolveRequest = {
	hospital: Hospital;
	vehicles: { type: string }[];
	patients: {
		id: number;
		lat: number;
		lon: number;
		mobility: Mobility;
		department: DepartmentKey;
		time_window: TimeWindow;
		lives_alone: boolean;
		own_car: boolean;
		takes_others: boolean;
		offered_seats: number;
		day: number;
	}[];
};

const API_URL = import.meta.env.VITE_API_URL ?? '/api';

/** Every patient must appear exactly once in served + unserved. */
function coversAll(res: SolveResponse, ids: number[]): boolean {
	const seen = [...res.served.map((s) => s.patient_id), ...res.unserved.map((u) => u.patient_id)];
	return seen.length === ids.length && new Set(seen).size === ids.length && ids.every((id) => seen.includes(id));
}

/**
 * Calls POST /solve. Throws SolveError with a key; never exposes the response body.
 * `signal` lets the caller cancel (a cancel is rethrown as AbortError, a timeout is a SolveError).
 */
export function buildSolveBody(
	hospital: Hospital,
	vehicles: VehicleIn[],
	patients: Patient[]
): SolveRequest {
	// Explicit fields only: the backend rejects unknown ones (e.g. label).
	return {
		hospital: {
			lat: hospital.lat,
			lon: hospital.lon,
			open_hour: hospital.open_hour,
			close_hour: hospital.close_hour,
			slots_per_hour: hospital.slots_per_hour
		},
		vehicles: vehicles.map((v) => ({ type: v.type })),
		patients: patients.map((p) => ({
			id: p.id,
			lat: p.lat,
			lon: p.lon,
			mobility: p.mobility,
			department: p.department,
			time_window: p.timeWindow,
			lives_alone: p.livesAlone,
			own_car: p.ownCar,
			takes_others: p.takesOthers,
			offered_seats: p.offeredSeats,
			day: p.day
		}))
	};
}

export async function requestSolve(
	hospital: Hospital,
	vehicles: VehicleIn[],
	patients: Patient[],
	signal: AbortSignal
): Promise<SolveResponse> {
	const body = buildSolveBody(hospital, vehicles, patients);

	const timeout = new AbortController();
	const timer = setTimeout(() => timeout.abort(), TIMEOUT_MS);
	let res: Response;
	try {
		res = await fetch(`${API_URL}/solve`, {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(body),
			signal: AbortSignal.any([signal, timeout.signal])
		});
		if (res.status === 200) {
			const data = (await res.json()) as SolveResponse;
			if (!Array.isArray(data?.served) || !Array.isArray(data?.unserved) || !Array.isArray(data?.routes) || !data?.summary) {
				throw new SolveError('failed');
			}
			if (!coversAll(data, body.patients.map((p) => p.id))) throw new SolveError('failed');
			return data;
		}
	} catch (e) {
		if (e instanceof SolveError) throw e;
		if (signal.aborted) throw e; // cancelled by the caller
		if (timeout.signal.aborted) throw new SolveError('timeout');
		if (e instanceof TypeError) throw new SolveError('unavailable');
		throw new SolveError('failed');
	} finally {
		clearTimeout(timer);
	}

	// A dev proxy or gateway answers 502/503/504 when the backend is not running.
	if (res.status === 502 || res.status === 503 || res.status === 504) throw new SolveError('unavailable');
	if (res.status === 429) throw new SolveError('rate_limited');
	if (res.status === 422 || res.status === 413) throw new SolveError('invalid');
	if (res.status === 500) {
		const detail = await res.json().then((j) => j?.detail).catch(() => null);
		if (detail === 'plan_verification_failed') throw new SolveError('verification');
	}
	throw new SolveError('failed');
}
