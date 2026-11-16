import { clearPlan, hospitalCapacity } from './plan.svelte';
import { randomPatientFields } from './random';
import { naselja } from './data';
import { haversineM } from './geo';
import { MAX_PATIENTS, type DepartmentKey, type TimeWindow } from './api';

export type Mobility = 'walks' | 'cane' | 'wheelchair' | 'stretcher';

export type Patient = {
	id: number;
	label: string;
	/** Nearest settlement; display only, never sent to the backend. */
	place: string;
	lat: number;
	lon: number;
	mobility: Mobility;
	department: DepartmentKey;
	timeWindow: TimeWindow;
	livesAlone: boolean;
	ownCar: boolean;
	takesOthers: boolean;
	offeredSeats: number;
	day: number;
};

export const MOBILITY: Record<Mobility, { label: string; color: string }> = {
	walks: { label: 'Hoda', color: '#009E73' },
	cane: { label: 'Hoda uz štap', color: '#56B4E9' },
	wheelchair: { label: 'Invalidska kolica', color: '#E69F00' },
	stretcher: { label: 'Nosila', color: '#CC79A7' }
};

export const MOBILITY_ORDER: Mobility[] = ['walks', 'cane', 'wheelchair', 'stretcher'];

export const TIME_WINDOWS: { key: TimeWindow; label: string }[] = [
	{ key: 'any', label: 'Bilo kada' },
	{ key: 'morning', label: 'Prijepodne' },
	{ key: 'afternoon', label: 'Poslijepodne' }
];

export const patients: Patient[] = $state([]);

/** Patient whose card should be open on the map (set from the list or after adding). */
export const ui: { selectedId: number | null; fromMap: boolean } = $state({ selectedId: null, fromMap: false });

let counter = 0; // only increases between clears, so labels are not reused; clearPatients resets it

function nearestSettlement(lat: number, lon: number): string {
	let best = '';
	let bestM = Infinity;
	for (const n of naselja) {
		const m = haversineM([lat, lon], [n.lat, n.lon]);
		if (m < bestM) {
			bestM = m;
			best = n.name;
		}
	}
	return best;
}

function pushPatient(fields: Omit<Patient, 'id' | 'label' | 'place' | 'day'>): Patient {
	counter += 1;
	const place = nearestSettlement(fields.lat, fields.lon); // once, at creation
	patients.push({ id: counter, label: `Pacijent ${counter}`, place, day: 0, ...fields });
	return patients[patients.length - 1];
}

export function addPatient(lat: number, lon: number): Patient | null {
	if (patients.length >= MAX_PATIENTS) return null;
	clearPlan();
	return pushPatient({
		lat,
		lon,
		mobility: 'walks',
		department: 'interna',
		timeWindow: 'any',
		livesAlone: false,
		ownCar: false,
		takesOthers: false,
		offeredSeats: 0
	});
}

/** Adds up to n random patients (never above the cap). Returns how many were added. */
export function addRandomPatients(
	n: number,
	rng: () => number = Math.random,
	hours: { open_hour: number; close_hour: number } = hospitalCapacity
): number {
	const count = Math.max(0, Math.min(Math.trunc(n), MAX_PATIENTS - patients.length));
	if (count === 0) return 0;
	clearPlan();
	for (let i = 0; i < count; i++) pushPatient(randomPatientFields(rng, hours));
	return count;
}

export function clearPatients() {
	patients.splice(0, patients.length);
	ui.selectedId = null;
	counter = 0;
	clearPlan();
}

export function setMobility(id: number, mobility: Mobility) {
	const p = patients.find((x) => x.id === id);
	if (p && p.mobility !== mobility) {
		p.mobility = mobility;
		if (mobility !== 'walks' && mobility !== 'cane') {
			p.takesOthers = false;
			p.offeredSeats = 0;
		}
		clearPlan();
	}
}

export function setDepartment(id: number, department: DepartmentKey) {
	const p = patients.find((x) => x.id === id);
	if (p && p.department !== department) {
		p.department = department;
		clearPlan();
	}
}

export function setTimeWindow(id: number, timeWindow: TimeWindow) {
	const p = patients.find((x) => x.id === id);
	if (p && p.timeWindow !== timeWindow) {
		p.timeWindow = timeWindow;
		clearPlan();
	}
}

export function setLivesAlone(id: number, livesAlone: boolean) {
	const p = patients.find((x) => x.id === id);
	if (p && p.livesAlone !== livesAlone) {
		p.livesAlone = livesAlone;
		clearPlan();
	}
}

export function setOwnCar(id: number, ownCar: boolean) {
	const p = patients.find((x) => x.id === id);
	if (p && p.ownCar !== ownCar) {
		p.ownCar = ownCar;
		if (!ownCar) {
			p.takesOthers = false;
			p.offeredSeats = 0;
		}
		clearPlan();
	}
}

export function setTakesOthers(id: number, takesOthers: boolean) {
	const p = patients.find((x) => x.id === id);
	if (p && p.takesOthers !== takesOthers) {
		if (takesOthers && (!p.ownCar || (p.mobility !== 'walks' && p.mobility !== 'cane'))) return;
		p.takesOthers = takesOthers;
		p.offeredSeats = takesOthers ? 2 : 0;
		clearPlan();
	}
}

export function setOfferedSeats(id: number, seats: number) {
	const p = patients.find((x) => x.id === id);
	if (!p || !p.takesOthers) return;
	const next = Math.min(4, Math.max(1, Math.trunc(seats)));
	if (p.offeredSeats !== next) {
		p.offeredSeats = next;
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
