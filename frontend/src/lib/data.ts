import granicaRaw from '../../../data/lika-granica.geojson?raw';
import bolnicaJson from '../../../data/bolnica.json';
import type { Feature, MultiPolygon } from 'geojson';

export const granica = JSON.parse(granicaRaw) as Feature<MultiPolygon>;
export const bolnica = bolnicaJson as { name: string; lat: number; lon: number };
