import { plan } from './plan.svelte';
import { buildTracks, timeRange } from './playback';

/** Real milliseconds per plan minute. */
export const SPEEDS = { slow: 1000, normal: 500, fast: 150 } as const;
export type SpeedKey = keyof typeof SPEEDS;

/** `active`: the playback view is on (moving icons, patient states); off, the map shows the plan as is. */
export const playback = $state({ active: false, running: false, t: 0, speed: 'normal' as SpeedKey });

const tracksD = $derived(plan.status === 'done' && plan.result ? buildTracks(plan.result.routes) : []);
const rangeD = $derived(timeRange(tracksD));

export const getTracks = () => tracksD;
export const getRange = () => rangeD;

let raf = 0;
let last = 0;
const MAX_STEP_MS = 250;

function frame(now: number) {
	const range = rangeD;
	if (!range) return pause();
	const dt = Math.min(MAX_STEP_MS, now - last);
	last = now;
	playback.t = Math.min(range.end, playback.t + dt / SPEEDS[playback.speed]);
	if (playback.t >= range.end) return pause();
	raf = requestAnimationFrame(frame);
}

export function pause() {
	if (raf) cancelAnimationFrame(raf);
	raf = 0;
	playback.running = false;
}

/** Start, resume, or restart when the day has ended. */
export function play() {
	const range = rangeD;
	if (!range) return;
	if (!playback.active || playback.t >= range.end) playback.t = range.start;
	playback.active = true;
	playback.running = true;
	last = performance.now();
	if (!raf) raf = requestAnimationFrame(frame);
}

/** Back to the plain map and the start of the day. */
export function reset() {
	pause();
	playback.active = false;
	playback.t = rangeD?.start ?? 0;
}

export function seek(t: number) {
	const range = rangeD;
	if (!range) return;
	pause();
	playback.active = true;
	playback.t = Math.min(range.end, Math.max(range.start, t));
}
