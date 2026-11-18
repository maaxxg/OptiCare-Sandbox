import type { ErrorKey, SolveResponse } from './api';

export const REASON_TEXT: Record<string, string> = {
	no_wheelchair_vehicle: 'Nema vozila s mjestom za invalidska kolica.',
	no_stretcher_vehicle: 'Nema vozila s mjestom za nosila.',
	not_reachable: 'Predaleko za vožnju do bolnice u dopuštenom vremenu.',
	no_capacity: 'Nema mjesta u planu s ovim vozilima i terminima. Pokušajte dodati vozilo ili termine.',
	no_road: 'Na ovom mjestu nema ceste. Postavite pacijenta bliže cesti ili naselju.',
	no_time_slot: 'Pregled ne stane u radno vrijeme bolnice u odabranom dijelu dana.',
	no_slot: 'Nema slobodnog termina u bolnici u odabranom dijelu dana.'
};
export const REASON_FALLBACK = 'Nije u planu.';

export const TRAVEL_SOURCE_TEXT: Record<SolveResponse['travel_time_source'], string> = {
	road: 'Vrijeme vožnje izračunato je po stvarnim cestama.',
	straight_line:
		'Podaci o cestama trenutačno nisu dostupni, pa su udaljenosti i vrijeme vožnje procijenjeni zračnom linijom.'
};

export const MISSING_GEOMETRY_TEXT =
	'Za dio ruta nije bilo moguće učitati prikaz po cestama, pa su ti dijelovi prikazani isprekidanom zračnom linijom.';

export const ERROR_TEXT: Record<ErrorKey, string> = {
	unavailable: 'Planiranje trenutačno nije dostupno. Pokušajte ponovno za nekoliko trenutaka.',
	timeout: 'Izračun traje predugo. Pokušajte ponovno ili s manje pacijenata.',
	invalid: 'Podaci za izračun nisu ispravni. Provjerite pacijente i pokušajte ponovno.',
	verification: 'Plan nije prošao provjeru pa se ne prikazuje.',
	failed: 'Plan nije moguće izračunati.',
	rate_limited: 'Previše izračuna u kratkom vremenu. Pričekajte minutu pa pokušajte ponovno.'
};

export const randomText = {
	label: 'Nasumični pacijenti',
	add: (n: number) => `Dodaj ${n} ${plural(n, 'pacijenta', 'pacijenta', 'pacijenata')}`,
	hint: 'Mjesta su stvarna naselja u Lici. Pacijenti su izmišljeni.',
	removeAll: 'Ukloni sve pacijente',
	empty: 'Kliknite na kartu unutar označenog područja ili dodajte nasumične pacijente.'
};

export const PATIENT_CAP_TEXT = 'Najviše 50 pacijenata u jednom scenariju.';

/** Minutes since midnight to HH:MM. */
export function formatTime(minutes: number): string {
	const h = Math.floor(minutes / 60) % 24;
	const m = Math.round(minutes % 60);
	return `${h}:${String(m).padStart(2, '0')}`;
}

/** Croatian plural of "vožnja": 1 vožnja, 2-4 vožnje, 5+ vožnji (11-14 vožnji). */
export function tripsText(n: number): string {
	return `${n} ${plural(n, 'vožnja', 'vožnje', 'vožnji')}`;
}

/** Whole kilometres; "< 1 km" for a positive distance under 1 km. */
export function kmText(distanceM: number): string {
	if (distanceM > 0 && distanceM < 1000) return '< 1 km';
	return `${Math.round(distanceM / 1000)} km`;
}

export const TIMELINE_HEADING = 'Raspored vozila';
export const PICKUP_ORDER_NOTE = 'Broj u kvadratiću na karti pokazuje redoslijed ukrcaja u tom vozilu.';
export const TIMELINE_BETWEEN_TRIPS = 'Vozilo između dvije vožnje';
export const timelineText = {
	vehicleRow: (n: number, label?: string) => (label ? `Vozilo ${n} — ${label}` : `Vozilo ${n}`),
	driverRow: (label: string) => `${label} — vlastiti prijevoz`,
	pickupTip: (label: string, t: string) => `${label} — ukrcaj ${t}`,
	arrivalTip: (t: string) => `Dolazak u bolnicu ${t}`,
	departHospital: (t: string) => `${t} polazak iz bolnice`,
	departHome: (t: string, label: string) => `${t} polazak od kuće — ${label}`,
	pickup: (n: number, t: string, label: string) => `${t} ukrcaj (${n}.) — ${label}`,
	arrival: (t: string, label: string, dept: string, from: string, to: string) =>
		`${t} dolazak u bolnicu — ${label} (${dept}, pregled ${from}–${to})`,
	back: (t: string) => `${t} vozilo je ponovno u bolnici`
};

export const playbackText = {
	heading: 'Prikaz dana',
	start: 'Pokreni prikaz dana',
	pause: 'Pauziraj',
	resume: 'Nastavi',
	restart: 'Ispočetka',
	speed: 'Brzina',
	slow: 'Sporo',
	normal: 'Normalno',
	fast: 'Brzo',
	clock: (t: string) => `Vrijeme: ${t}`,
	atHospital: (arrived: number, total: number) => `Pacijenti u bolnici: ${arrived} od ${total}`,
	slider: 'Vrijeme u prikazu dana'
};

export function plural(n: number, one: string, few: string, many: string): string {
	const mod10 = n % 10;
	const mod100 = n % 100;
	return mod10 === 1 && mod100 !== 11 ? one : mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14) ? few : many;
}

export const compareText = {
	heading: 'Prethodni plan',
	context: (patients: number, vehicles: number) =>
		`Prethodni izračun: ${patients} ${plural(patients, 'pacijent', 'pacijenta', 'pacijenata')}, ${vehicles} ${plural(vehicles, 'vozilo', 'vozila', 'vozila')}.`,
	servedBefore: (served: number, total: number) => `prije: ${served} od ${total}`,
	kmBefore: (km: string, source?: SolveResponse['travel_time_source']) =>
		`prije: ${km}${source === 'straight_line' ? ' (procjena zračnom linijom)' : source === 'road' ? ' (po stvarnim cestama)' : ''}`,
	blockLine: (served: number, total: number, km: string, trips: number) =>
		`${served} od ${total} u planu · ${km} · ${tripsText(trips)}`,
	tripsBefore: (trips: number) => `prije: ${tripsText(trips)}`,
	sameInput:
		'Isti podaci kao u prethodnom izračunu. Moguće su male razlike jer se plan računa u ograničenom vremenu.'
};

export const presetText = {
	heading: 'Gotovi scenariji',
	line: (n: number, v: number, s: number) =>
		`${n} ${plural(n, 'pacijent', 'pacijenta', 'pacijenata')} · ${v} ${plural(v, 'vozilo', 'vozila', 'vozila')} · ${s} ${plural(s, 'termin', 'termina', 'termina')} po satu`
};

export const introText =
	'Postavite bolnicu i vozila, dodajte pacijente na karti i pokrenite izračun. AI planiranje svakom pacijentu dodjeljuje vozilo i termin te planira rute.';

export const stepText = {
	hospitalAndVehicles: '1. Bolnica i vozila',
	patients: (n: number) => `2. Pacijenti (${n})`,
	result: '3. Rezultat',
	needVehicle: 'Odaberite barem jedno vozilo.',
	needPatient: 'Dodajte barem jednog pacijenta.',
	readyHint: 'Pritisnite „Izračunaj plan” za rute, raspored vozila i brojke.',
	loadingHint: 'Izračun traje desetak sekundi.',
	unservedHeading: (n: number) => `Nisu uključeni u plan (${n})`,
	allServed: 'Svi su pacijenti u planu.'
};

export const errorPageText = {
	heading: 'Došlo je do pogreške',
	body: 'Osvježite stranicu i pokušajte ponovno.'
};
