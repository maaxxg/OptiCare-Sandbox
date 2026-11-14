import { bolnica } from './data';
import { requestSolve, SolveError, MAX_VEHICLES, type ErrorKey, type SolveResponse } from './api';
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

export const plan: { status: 'idle' | 'loading' | 'done' | 'error'; result?: SolveResponse; errorKey?: ErrorKey } =
	$state({ status: 'idle' });

export const vehicles = $state({ count: 2 });

let controller: AbortController | undefined;

/** Back to idle; cancels a running request so a stale result can never appear. */
export function clearPlan() {
	controller?.abort();
	controller = undefined;
	plan.status = 'idle';
	plan.result = undefined;
	plan.errorKey = undefined;
}

export function setVehicleCount(n: number) {
	const next = Math.min(MAX_VEHICLES, Math.max(1, n));
	if (next === vehicles.count) return;
	vehicles.count = next;
	clearPlan();
}

export async function runPlan(patients: Patient[]) {
	clearPlan();
	const mine = new AbortController();
	controller = mine;
	plan.status = 'loading';
	try {
		const result = await requestSolve(bolnica, vehicles.count, patients, mine.signal);
		if (controller !== mine) return;
		plan.result = result;
		plan.status = 'done';
	} catch (e) {
		if (controller !== mine) return; // cancelled because inputs changed
		plan.errorKey = e instanceof SolveError ? e.key : 'failed';
		plan.status = 'error';
	} finally {
		if (controller === mine) controller = undefined;
	}
}
