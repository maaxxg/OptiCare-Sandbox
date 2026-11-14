import type { ErrorKey, SolveResponse } from './api';

export const REASON_TEXT: Record<string, string> = {
	no_wheelchair_vehicle: 'Nema vozila s mjestom za invalidska kolica.',
	no_stretcher_vehicle: 'Nema vozila s mjestom za nosila.',
	not_reachable: 'Predaleko za vožnju do bolnice u dopuštenom vremenu.',
	no_capacity: 'Nema slobodnog mjesta u planu. Pokušajte dodati vozilo.',
	no_road: 'Na ovom mjestu nema ceste. Postavite pacijenta bliže cesti ili naselju.',
	no_time_slot: 'Pregled ne stane u radno vrijeme bolnice u odabranom dijelu dana.',
	no_slot: 'Nema slobodnog termina u bolnici u odabranom dijelu dana.'
};
export const REASON_FALLBACK = 'Nije uključen u plan.';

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
	failed: 'Plan nije moguće izračunati.'
};

export const PATIENT_CAP_TEXT = 'Najviše 50 pacijenata u jednom scenariju.';

/** Minutes since midnight to HH:MM. */
export function formatTime(minutes: number): string {
	const h = Math.floor(minutes / 60) % 24;
	const m = Math.round(minutes % 60);
	return `${h}:${String(m).padStart(2, '0')}`;
}
