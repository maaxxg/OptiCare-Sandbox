<script lang="ts">
	import {
		patients,
		ui,
		MOBILITY,
		MOBILITY_ORDER,
		removePatient,
		addRandomPatients,
		clearPatients
	} from './patients.svelte';
	import PatientCard from './PatientCard.svelte';
	import PatientBadge from './PatientBadge.svelte';
	import { plan, vehicleColor } from './plan.svelte';
	import { MAX_PATIENTS } from './api';
	import { formatTime, randomText, stepText, PATIENT_CAP_TEXT } from './texts';

	let wanted = $state(10);
	const room = $derived(MAX_PATIENTS - patients.length);
	const amount = $derived(Math.max(1, Math.min(wanted, room)));
	const busy = $derived(plan.status === 'loading');

	const servedById = $derived(
		new Map((plan.status === 'done' ? (plan.result?.served ?? []) : []).map((s) => [s.patient_id, s]))
	);

	let cardBox: HTMLDivElement | undefined = $state();
	$effect(() => {
		if (ui.selectedId === null || !cardBox) return;
		// On a phone, a tap on the map must not move the page (the visitor may keep adding patients).
		const skip = ui.fromMap && window.matchMedia('(max-width: 760px)').matches;
		ui.fromMap = false;
		if (!skip) cardBox.scrollIntoView({ block: 'nearest' });
	});

	function onKeydown(e: KeyboardEvent) {
		if (e.key !== 'Escape' || ui.selectedId === null) return;
		if ((e.target as HTMLElement | null)?.tagName === 'SELECT') return;
		ui.selectedId = null;
	}
</script>

<svelte:window onkeydown={onKeydown} />

<section>
	<h2>{stepText.patients(patients.length)}</h2>

	{#if ui.selectedId !== null}
		<div class="card-box" bind:this={cardBox}>
			<PatientCard id={ui.selectedId} />
			<button type="button" class="close" onclick={() => (ui.selectedId = null)}>Zatvori</button>
		</div>
	{/if}

	<div class="random">
		<label for="random-count">{randomText.label}: <strong>{amount}</strong></label>
		<input
			id="random-count"
			type="range"
			min="1"
			max={Math.max(1, room)}
			value={amount}
			disabled={room <= 0 || busy}
			oninput={(e) => (wanted = Number(e.currentTarget.value))}
		/>
		<div class="actions">
			<button type="button" disabled={room <= 0 || busy} onclick={() => addRandomPatients(amount)}>
				{randomText.add(amount)}
			</button>
			{#if patients.length > 0}
				<button type="button" class="secondary" disabled={busy} onclick={clearPatients}>
					{randomText.removeAll}
				</button>
			{/if}
		</div>
		<p class="hint">{randomText.hint}</p>
		{#if room <= 0}<p class="hint">{PATIENT_CAP_TEXT}</p>{/if}
	</div>

	<ul class="legend">
		{#each MOBILITY_ORDER as m (m)}
			<li><span class="dot" style:background={MOBILITY[m].color}></span>{MOBILITY[m].label}</li>
		{/each}
	</ul>

	{#if patients.length === 0}
		<p class="empty">{randomText.empty}</p>
	{:else}
		<ul class="list scroll">
			{#each patients as p (p.id)}
				<li class:selected={ui.selectedId === p.id}>
					<button type="button" class="row" onclick={() => (ui.selectedId = p.id)}>
						<PatientBadge id={p.id} color={MOBILITY[p.mobility].color} selected={ui.selectedId === p.id} />
						<span class="name">{p.label} · {p.place}</span>
						<span class="mob">{MOBILITY[p.mobility].label}</span>
						{#if servedById.get(p.id)}
							{@const s = servedById.get(p.id)!}
							<span class="trip" title="Vozilo {s.vehicle}, dolazak u bolnicu u {formatTime(s.arrival_time)}">
								<span class="vsw" style:background={vehicleColor(s.vehicle)}></span>Vozilo {s.vehicle} · u bolnici {formatTime(s.arrival_time)}
							</span>
						{/if}
					</button>
					<button
						type="button"
						class="remove"
						aria-label="Ukloni: {p.label}"
						title="Ukloni"
						onclick={() => removePatient(p.id)}>Ukloni</button
					>
				</li>
			{/each}
		</ul>
	{/if}
</section>

<style>
	section {
		margin-top: 1.5rem;
		padding-top: 0.25rem;
		border-top: 1px solid #e3e5e8;
	}
	h2 {
		font-size: 1rem;
		margin: 0.9rem 0 0.5rem;
	}
	ul {
		list-style: none;
		padding: 0;
		margin: 0;
	}
	.legend {
		display: flex;
		flex-wrap: wrap;
		gap: 0.25rem 0.9rem;
		font-size: 0.85rem;
		margin-bottom: 0.75rem;
	}
	.legend li {
		display: flex;
		align-items: center;
		gap: 0.35rem;
	}
	.random {
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
		margin-bottom: 0.9rem;
		font-size: 0.9rem;
	}
	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
	}
	.random button {
		font: inherit;
		cursor: pointer;
	}
	.random button:disabled {
		cursor: not-allowed;
	}
	.hint {
		margin: 0;
		color: #555;
		font-size: 0.8rem;
	}
	.dot {
		flex: none;
		width: 0.8rem;
		height: 0.8rem;
		border-radius: 50%;
	}
	.card-box {
		padding: 0.6rem 0.7rem;
		margin-bottom: 0.9rem;
		border: 1px solid #1d4e89;
		border-radius: 6px;
		background: #fff;
	}
	.close {
		font: inherit;
		cursor: pointer;
		margin-top: 0.4rem;
	}
	.list li.selected {
		background: #eef4fb;
	}
	.empty {
		color: #555;
		font-size: 0.9rem;
	}
	.scroll {
		max-height: 40vh;
		overflow-y: auto;
	}
	.list li {
		display: flex;
		align-items: center;
		gap: 0.25rem;
		border-bottom: 1px solid #eee;
	}
	.row {
		flex: 1;
		min-width: 0;
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.1rem 0.5rem;
		padding: 0.4rem 0;
		border: 0;
		background: none;
		font: inherit;
		text-align: left;
		cursor: pointer;
	}
	.name {
		flex: 0 1 auto;
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.mob {
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		color: #555;
		font-size: 0.85rem;
	}
	.trip {
		flex: 0 0 100%;
		padding-left: 2rem;
		box-sizing: border-box;
		display: flex;
		align-items: center;
		gap: 0.3rem;
		font-size: 0.8rem;
		white-space: nowrap;
	}
	.vsw {
		width: 0.9rem;
		height: 0.3rem;
		border-radius: 2px;
	}
	.remove {
		flex: none;
		font: inherit;
		font-size: 0.8rem;
		cursor: pointer;
	}
</style>
