import { bolnica } from './data';
import {
	requestSolve,
	SolveError,
	MAX_VEHICLES,
	VEHICLE_CATALOGUE,
	type ErrorKey,
	type SolveResponse,
	type VehicleIn
} from './api';
import type { Patient } from './patients.svelte';

export const VEHICLE_COLORS = [
	'#6a3d9a',
	'#7f4f24',
	'#2b2d42',
	'#0b7285',
	'#5f6b00',
	'#c2255c',
	'#868e96',
	'#5f3dc4',
	'#a0522d',
	'#087f5b'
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
	try {
		const result = await requestSolve(bolnica, sentVehicles, patients, mine.signal);
		if (controller !== mine) return;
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
