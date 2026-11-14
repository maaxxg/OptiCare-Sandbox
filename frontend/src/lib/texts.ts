import type { ErrorKey } from './api';

export const REASON_TEXT: Record<string, string> = {
	no_wheelchair_vehicle: 'Nema vozila s mjestom za invalidska kolica.',
	no_stretcher_vehicle: 'Nema vozila s mjestom za nosila.',
	not_reachable: 'Predaleko za vožnju do bolnice u dopuštenom vremenu.',
	no_capacity: 'Nema slobodnog mjesta u planu. Pokušajte dodati vozilo.'
};
export const REASON_FALLBACK = 'Nije uključen u plan.';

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
