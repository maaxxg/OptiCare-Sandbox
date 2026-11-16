<script lang="ts">
	import { plan } from './plan.svelte';
	import { playback, getTracks, getRange, play, pause, reset, seek, type SpeedKey } from './playback.svelte';
	import { patientStateAt } from './playback';
	import { playbackText as T, formatTime } from './texts';

	const range = $derived(getRange());
	const total = $derived(getTracks().reduce((n, tr) => n + tr.patients.length, 0));
	const arrived = $derived.by(() => {
		let n = 0;
		for (const state of patientStateAt(playback.t, getTracks()).values()) if (state === 'arrived') n++;
		return n;
	});
	const finished = $derived(range != null && playback.active && playback.t >= range.end);

	const speeds: { key: SpeedKey; label: string }[] = [
		{ key: 'slow', label: T.slow },
		{ key: 'normal', label: T.normal },
		{ key: 'fast', label: T.fast }
	];

	// A new or cleared plan, or leaving the page, ends the playback and removes its map layers.
	$effect(() => {
		void plan.result;
		return () => reset();
	});

	// The animation must not run while nobody can see it.
	$effect(() => {
		const onHidden = () => {
			if (document.hidden) pause();
		};
		document.addEventListener('visibilitychange', onHidden);
		return () => document.removeEventListener('visibilitychange', onHidden);
	});
</script>

{#if range}
	<div class="playback">
		<h3>{T.heading}</h3>
		<div class="buttons">
			{#if playback.running}
				<button type="button" class="main" onclick={pause}>{T.pause}</button>
			{:else}
				<button type="button" class="main" onclick={play}>
					{playback.active && !finished ? T.resume : T.start}
				</button>
			{/if}
			<button type="button" onclick={reset} disabled={!playback.active}>{T.restart}</button>
		</div>
		<div class="speed" role="group" aria-label={T.speed}>
			<span class="speed-label">{T.speed}</span>
			{#each speeds as s (s.key)}
				<button
					type="button"
					class="seg"
					aria-pressed={playback.speed === s.key}
					onclick={() => (playback.speed = s.key)}>{s.label}</button
				>
			{/each}
		</div>
		<input
			type="range"
			min={range.start}
			max={range.end}
			step="1"
			value={Math.floor(playback.active ? playback.t : range.start)}
			aria-label={T.slider}
			oninput={(e) => seek(e.currentTarget.valueAsNumber)}
		/>
		<p class="readout">
			<strong>{T.clock(formatTime(Math.floor(playback.active ? playback.t : range.start)))}</strong>
			<span>{T.atHospital(playback.active ? arrived : 0, total)}</span>
		</p>
	</div>
{/if}

<style>
	.playback {
		margin-top: 0.75rem;
	}
	h3 {
		font-size: 0.95rem;
		margin: 0 0 0.4rem;
	}
	.buttons,
	.speed {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 0.4rem;
		margin-bottom: 0.4rem;
	}
	button {
		font: inherit;
		font-size: 0.85rem;
		padding: 0.3rem 0.6rem;
		background: #fff;
		border: 1px solid #c9ccd1;
		border-radius: 6px;
		cursor: pointer;
	}
	button:disabled {
		cursor: not-allowed;
		opacity: 0.6;
	}
	.main {
		background: #6a3d9a;
		border-color: #6a3d9a;
		color: #fff;
		font-weight: 600;
	}
	.speed-label {
		font-size: 0.85rem;
		color: #444;
	}
	.seg[aria-pressed='true'] {
		background: #eee6f5;
		border-color: #6a3d9a;
		font-weight: 600;
	}
	input[type='range'] {
		width: 100%;
		margin: 0.2rem 0;
		accent-color: #6a3d9a;
	}
	.readout {
		display: flex;
		justify-content: space-between;
		flex-wrap: wrap;
		gap: 0 0.5rem;
		margin: 0;
		font-size: 0.85rem;
	}
</style>
