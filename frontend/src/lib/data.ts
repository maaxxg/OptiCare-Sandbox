import granicaRaw from '../../../data/lika-granica.geojson?raw';
import bolnicaJson from '../../../data/bolnica.json';
import naseljaJson from '../../../data/naselja.json';
import type { Feature, MultiPolygon } from 'geojson';

export const granica = JSON.parse(granicaRaw) as Feature<MultiPolygon>;
export const bolnica = bolnicaJson as { name: string; lat: number; lon: number };
export const naselja = naseljaJson as { name: string; place: 'town' | 'village'; lat: number; lon: number }[];
