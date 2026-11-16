import { bolnica } from './data';
import {
	requestSolve,
	buildSolveBody,
	SolveError,
	MAX_VEHICLES,
	OPEN_HOUR_MIN,
	OPEN_HOUR_MAX,
	CLOSE_HOUR_MIN,
	CLOSE_HOUR_MAX,
	SLOTS_PER_HOUR_MIN,
	SLOTS_PER_HOUR_MAX,
	VEHICLE_CATALOGUE,
	type ErrorKey,
	type SolveResponse,
	type Summary,
	type VehicleIn
} from './api';
import type { Patient } from './patients.svelte';

export const VEHICLE_COLORS = [
	'#6a3d9a',
	'#0b7285',
	'#c2255c',
	'#7f4f24',
	'#5f6b00',
	'#2b2d42',
	'#1864ab',
	'#e8590c',
	'#087f5b',
	'#862e9c'
];

export function vehicleColor(vehicle: number): string {
	return VEHICLE_COLORS[(vehicle - 1) % VEHICLE_COLORS.length];
}

export const plan: {
	status: 'idle' | 'loading' | 'done' | 'error';
	result?: SolveResponse;
	vehicles?: VehicleIn[];
	errorKey?: ErrorKey;
} = $state({ status: 'idle' });

export type PlanSnapshot = {
	summary: Summary;
	travel_time_source: SolveResponse['travel_time_source'];
	vehicleCount: number;
	patientCount: number;
	fingerprint: string;
};

/** In memory only. `last` is the latest successful run; `previous` is the one before it. */
export const history: { last?: PlanSnapshot; previous?: PlanSnapshot } = $state({});

export const hospitalCapacity = $state({
	open_hour: 7,
	close_hour: 15,
	slots_per_hour: 8
});

export const fleet: Record<string, number> = $state(
	Object.fromEntries(VEHICLE_CATALOGUE.map((v) => [v.key, v.key === 'kombi' ? 2 : 0]))
);

export function totalVehicles(): number {
	return Object.values(fleet).reduce((sum, count) => sum + count, 0);
}

let controller: AbortController | undefined;

/** Back to idle; cancels a running request so a stale result can never appear. */
export function clearPlan() {
	controller?.abort();
	controller = undefined;
	plan.status = 'idle';
	plan.result = undefined;
	plan.vehicles = undefined;
	plan.errorKey = undefined;
}

export function setOpenHour(hour: number) {
	const next = Math.min(OPEN_HOUR_MAX, Math.max(OPEN_HOUR_MIN, Math.trunc(hour)));
	if (next === hospitalCapacity.open_hour) return;
	hospitalCapacity.open_hour = next;
	clearPlan();
}

export function setCloseHour(hour: number) {
	const next = Math.min(CLOSE_HOUR_MAX, Math.max(CLOSE_HOUR_MIN, Math.trunc(hour)));
	if (next === hospitalCapacity.close_hour) return;
	hospitalCapacity.close_hour = next;
	clearPlan();
}

export function setSlotsPerHour(n: number) {
	const next = Math.min(SLOTS_PER_HOUR_MAX, Math.max(SLOTS_PER_HOUR_MIN, Math.trunc(n)));
	if (next === hospitalCapacity.slots_per_hour) return;
	hospitalCapacity.slots_per_hour = next;
	clearPlan();
}

export function setFleetCount(key: string, n: number) {
	const cur = fleet[key] ?? 0;
	const otherTotal = totalVehicles() - cur;
	const maxForKey = Math.max(0, MAX_VEHICLES - otherTotal);
	const next = Math.min(maxForKey, Math.max(0, n));
	if (next === cur) return;
	fleet[key] = next;
	clearPlan();
}

export function buildVehiclesPayload(): VehicleIn[] {
	const list: VehicleIn[] = [];
	for (const vt of VEHICLE_CATALOGUE) {
		const count = fleet[vt.key] ?? 0;
		for (let i = 0; i < count; i++) {
			list.push({ type: vt.key });
		}
	}
	return list;
}

export async function runPlan(patients: Patient[]) {
	clearPlan();
	const mine = new AbortController();
	controller = mine;
	plan.status = 'loading';
	const sentVehicles = buildVehiclesPayload();
	const fingerprint = JSON.stringify(
		buildSolveBody({ ...bolnica, ...hospitalCapacity }, sentVehicles, patients)
	);
	try {
		const result = await requestSolve(
			{ ...bolnica, ...hospitalCapacity },
			sentVehicles,
			patients,
			mine.signal
		);
		if (controller !== mine) return;
		history.previous = history.last;
		history.last = {
			summary: result.summary,
			travel_time_source: result.travel_time_source,
			vehicleCount: sentVehicles.length,
			patientCount: patients.length,
			fingerprint
		};
		plan.result = result;
		plan.vehicles = sentVehicles;
		plan.status = 'done';
	} catch (e) {
		if (controller !== mine) return; // cancelled because inputs changed
		plan.errorKey = e instanceof SolveError ? e.key : 'failed';
		plan.status = 'error';
	} finally {
		if (controller === mine) controller = undefined;
	}
}
