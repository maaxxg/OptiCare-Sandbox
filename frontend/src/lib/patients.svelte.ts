import { clearPlan } from './plan.svelte';
import { MAX_PATIENTS } from './api';

export type Mobility = 'walks' | 'cane' | 'wheelchair' | 'stretcher';

export type Patient = {
	id: number;
	label: string;
	lat: number;
	lon: number;
	mobility: Mobility;
	day: number;
};

export const MOBILITY: Record<Mobility, { label: string; color: string }> = {
	walks: { label: 'Hoda', color: '#009E73' },
	cane: { label: 'Hoda uz štap', color: '#56B4E9' },
	wheelchair: { label: 'Invalidska kolica', color: '#E69F00' },
	stretcher: { label: 'Nosila', color: '#CC79A7' }
};

export const MOBILITY_ORDER: Mobility[] = ['walks', 'cane', 'wheelchair', 'stretcher'];

export const patients: Patient[] = $state([]);

/** Patient whose card should be open on the map (set from the list or after adding). */
export const ui: { selectedId: number | null } = $state({ selectedId: null });

let counter = 0; // only increases, so labels are never reused

export function addPatient(lat: number, lon: number): Patient | null {
	if (patients.length >= MAX_PATIENTS) return null;
	clearPlan();
	counter += 1;
	patients.push({
		id: counter,
		label: `Pacijent ${counter}`,
		lat,
		lon,
		mobility: 'walks',
		day: 0
	});
	return patients[patients.length - 1];
}

export function setMobility(id: number, mobility: Mobility) {
	const p = patients.find((x) => x.id === id);
	if (p && p.mobility !== mobility) {
		p.mobility = mobility;
		clearPlan();
	}
}

export function removePatient(id: number) {
	const i = patients.findIndex((x) => x.id === id);
	if (i >= 0) {
		patients.splice(i, 1);
		clearPlan();
	}
	if (ui.selectedId === id) ui.selectedId = null;
}
