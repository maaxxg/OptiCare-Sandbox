import scenarijiJson from '../../../data/scenariji.json';
import { mulberry32 } from './random';
import { addRandomPatients, clearPatients } from './patients.svelte';
import { fleet, hospitalCapacity, clearPlan } from './plan.svelte';
import { VEHICLE_CATALOGUE } from './api';

export type Preset = {
	key: string;
	name: string;
	description: string;
	hospital: { open_hour: number; close_hour: number; slots_per_hour: number };
	fleet: Record<string, number>;
	patients: { seed: number; count: number };
};

export const presets = scenarijiJson as Preset[];

export function presetVehicleCount(p: Preset): number {
	return Object.values(p.fleet).reduce((s, n) => s + n, 0);
}

/** Replaces hospital settings, vehicles and patients; keeps `history` for comparison. Does not solve. */
export function loadPreset(p: Preset) {
	clearPatients();
	addRandomPatients(p.patients.count, mulberry32(p.patients.seed), p.hospital);
	Object.assign(hospitalCapacity, p.hospital);
	for (const vt of VEHICLE_CATALOGUE) fleet[vt.key] = p.fleet[vt.key] ?? 0;
	clearPlan();
}
