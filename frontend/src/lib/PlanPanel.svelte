<script lang="ts">
	import PatientList from './PatientList.svelte';
	import Timeline from './Timeline.svelte';
	import PlaybackControls from './PlaybackControls.svelte';
	import { playback } from './playback.svelte';
	import PatientBadge from './PatientBadge.svelte';
	import VehicleIcon from './VehicleIcon.svelte';
	import { routeIconType } from './vehicleIcon';
	import { presets, presetVehicleCount, loadPreset } from './scenarios';
	import { patients, ui, MOBILITY } from './patients.svelte';
	import {
		plan,
		history,
		fleet,
		hospitalCapacity,
		totalVehicles,
		vehicleColor,
		setOpenHour,
		setCloseHour,
		setSlotsPerHour,
		setFleetCount,
		runPlan
	} from './plan.svelte';
	import {
		MAX_VEHICLES,
		OPEN_HOUR_MIN,
		OPEN_HOUR_MAX,
		CLOSE_HOUR_MIN,
		CLOSE_HOUR_MAX,
		SLOTS_PER_HOUR_MIN,
		SLOTS_PER_HOUR_MAX,
		VEHICLE_CATALOGUE,
		VEHICLE_LABEL
	} from './api';
	import {
		ERROR_TEXT,
		stepText,
		MISSING_GEOMETRY_TEXT,
		REASON_TEXT,
		REASON_FALLBACK,
		TRAVEL_SOURCE_TEXT,
		tripsText,
		kmText,
		compareText,
		presetText,
		PICKUP_ORDER_NOTE
	} from './texts';

	const openHours = Array.from(
		{ length: OPEN_HOUR_MAX - OPEN_HOUR_MIN + 1 },
		(_, i) => OPEN_HOUR_MIN + i
	);
	const closeHours = Array.from(
		{ length: CLOSE_HOUR_MAX - CLOSE_HOUR_MIN + 1 },
		(_, i) => CLOSE_HOUR_MIN + i
	);

	let resultHeading: HTMLElement | undefined = $state();
	let lastStatus = plan.status;
	$effect(() => {
		const status = plan.status;
		if (status === 'done' && lastStatus !== 'done') {
			resultHeading?.scrollIntoView({ block: 'start', behavior: 'smooth' });
		}
		lastStatus = status;
	});

	const total = $derived(totalVehicles());
	const unserved = $derived(
		(plan.result?.unserved ?? []).map((u) => {
			const p = patients.find((p) => p.id === u.patient_id);
			return {
				id: u.patient_id,
				label: p ? `${p.label} · ${p.place}` : '',
				color: p ? MOBILITY[p.mobility].color : '#999',
				text: REASON_TEXT[u.reason] ?? REASON_FALLBACK
			};
		})
	);
	const sum = $derived(plan.result?.summary);
	const prev = $derived(plan.status === 'done' ? history.previous : undefined);
	const sameInput = $derived(prev != null && prev.fingerprint === history.last?.fingerprint);
	const prevSource = $derived(
		prev && prev.travel_time_source !== plan.result?.travel_time_source
			? prev.travel_time_source
			: undefined
	);
	const stale = $derived(plan.status !== 'done' ? history.last : undefined);
	const estimate = $derived(plan.result?.travel_time_source === 'straight_line');
	const usedRoutes = $derived(
		[...(plan.result?.routes ?? [])].sort((a, b) => a.vehicle - b.vehicle)
	);
	const hasMissingGeometry = $derived(
		plan.result?.travel_time_source === 'road' &&
			(plan.result.routes ?? []).some((r) => r.geometry == null)
	);
</script>

<section>
	<h2 class="first">{presetText.heading}</h2>
	<div class="presets">
		{#each presets as p (p.key)}
			<button
				type="button"
				class="preset"
				disabled={plan.status === 'loading'}
				onclick={() => loadPreset(p)}
			>
				<strong>{p.name}</strong>
				<span class="preset-line"
					>{presetText.line(p.patients.count, presetVehicleCount(p), p.hospital.slots_per_hour)}</span
				>
				<span class="preset-desc">{p.description}</span>
			</button>
		{/each}
	</div>
</section>

<section>
	<h2>{stepText.hospitalAndVehicles}</h2>
	<h3 class="first">Bolnica</h3>
	<div class="hospital-fields">
		<div class="field-row">
			<span class="field-label">Radno vrijeme</span>
			<div class="hours-selects">
				<label>
					<span>od</span>
					<select
						aria-label="Radno vrijeme od"
						value={hospitalCapacity.open_hour}
						disabled={plan.status === 'loading'}
						onchange={(e) => setOpenHour(Number(e.currentTarget.value))}
					>
						{#each openHours as h (h)}
							<option value={h}>{h}:00</option>
						{/each}
					</select>
				</label>
				<label>
					<span>do</span>
					<select
						aria-label="Radno vrijeme do"
						value={hospitalCapacity.close_hour}
						disabled={plan.status === 'loading'}
						onchange={(e) => setCloseHour(Number(e.currentTarget.value))}
					>
						{#each closeHours as h (h)}
							<option value={h}>{h}:00</option>
						{/each}
					</select>
				</label>
			</div>
		</div>
		<div class="vehicle-row">
			<span class="vehicle-label">Termina po satu</span>
			<div class="stepper">
				<button
					type="button"
					aria-label="Smanji broj termina po satu"
					disabled={hospitalCapacity.slots_per_hour <= SLOTS_PER_HOUR_MIN || plan.status === 'loading'}
					onclick={() => setSlotsPerHour(hospitalCapacity.slots_per_hour - 1)}>−</button
				>
				<output aria-live="polite">{hospitalCapacity.slots_per_hour}</output>
				<button
					type="button"
					aria-label="Povećaj broj termina po satu"
					disabled={hospitalCapacity.slots_per_hour >= SLOTS_PER_HOUR_MAX || plan.status === 'loading'}
					onclick={() => setSlotsPerHour(hospitalCapacity.slots_per_hour + 1)}>+</button
				>
			</div>
		</div>
	</div>

	<h3>Vozila ({total} od {MAX_VEHICLES})</h3>
	<div class="vehicle-list">
		{#each VEHICLE_CATALOGUE as vt (vt.key)}
			{@const count = fleet[vt.key] ?? 0}
			<div class="vehicle-row">
				<span class="vehicle-label"><VehicleIcon type={vt.key} size={20} />{vt.label}</span>
				<div class="stepper">
					<button
						type="button"
						aria-label="Smanji broj vozila: {vt.label}"
						disabled={count <= 0 || plan.status === 'loading'}
						onclick={() => setFleetCount(vt.key, count - 1)}>−</button
					>
					<output aria-live="polite">{count}</output>
					<button
						type="button"
						aria-label="Povećaj broj vozila: {vt.label}"
						disabled={total >= MAX_VEHICLES || plan.status === 'loading'}
						onclick={() => setFleetCount(vt.key, count + 1)}>+</button
					>
				</div>
			</div>
		{/each}
	</div>
</section>

<PatientList />

<section class="run">
	<h2 bind:this={resultHeading}>{stepText.result}</h2>
	<button
		type="button"
		class="primary"
		disabled={total === 0 || patients.length === 0 || plan.status === 'loading'}
		onclick={() => runPlan(patients)}
	>
		{#if plan.status === 'loading'}
			<span class="spinner" aria-hidden="true"></span>Računam…
		{:else}
			Izračunaj plan
		{/if}
	</button>
	{#if plan.status === 'loading'}
		<p class="hint" role="status">{stepText.loadingHint}</p>
	{:else}
		{#if total === 0}<p class="hint">{stepText.needVehicle}</p>{/if}
		{#if patients.length === 0}<p class="hint">{stepText.needPatient}</p>{/if}
		{#if total > 0 && patients.length > 0 && plan.status === 'idle' && !history.last}
			<p class="hint">{stepText.readyHint}</p>
		{/if}
	{/if}
	{#if plan.status === 'error' && plan.errorKey}
		<p class="error" role="alert">{ERROR_TEXT[plan.errorKey]}</p>
	{/if}
</section>

{#if stale}
	<section class="previous-block">
		<h3>{compareText.heading}</h3>
		<p class="note">{compareText.context(stale.patientCount, stale.vehicleCount)}</p>
		<p class="block-line">
			{compareText.blockLine(
				stale.summary.served,
				stale.summary.total,
				kmText(stale.summary.distance_m),
				stale.summary.trips
			)}
		</p>
	</section>
{/if}

{#if plan.status === 'done' && plan.result}
	<section class="result">
		<p
			class={plan.result.travel_time_source === 'straight_line' ? 'warning' : 'note'}
			role={plan.result.travel_time_source === 'straight_line' ? 'status' : undefined}
		>
			{TRAVEL_SOURCE_TEXT[plan.result.travel_time_source]}
		</p>
		{#if hasMissingGeometry}
			<p class="warning" role="status">{MISSING_GEOMETRY_TEXT}</p>
		{/if}
		{#if prev}
			<p class="note">{compareText.context(prev.patientCount, prev.vehicleCount)}</p>
			{#if sameInput}
				<p class="note">{compareText.sameInput}</p>
			{/if}
		{/if}
		{#if sum}
			<div class="tiles">
				<div class="tile">
					<strong>{sum.served} od {sum.total}</strong>
					<span>pacijenti u planu</span>
					{#if prev}<span class="before">{compareText.servedBefore(prev.summary.served, prev.summary.total)}</span>{/if}
				</div>
				<div class="tile">
					<strong>{estimate && sum.distance_m >= 1000 ? '≈ ' : ''}{kmText(sum.distance_m)}</strong>
					<span>{estimate ? 'procjena zračnom linijom, vozila bolnice' : 'prijeđeno vozilima bolnice'}</span>
					{#if prev}<span class="before">{compareText.kmBefore(kmText(prev.summary.distance_m), prevSource)}</span>{/if}
				</div>
				<div class="tile">
					<strong>{tripsText(sum.trips)}</strong>
					<span>umjesto {sum.trips_one_per_patient} da je svaki pacijent putovao zasebno</span>
					{#if prev}<span class="before">{compareText.tripsBefore(prev.summary.trips)}</span>{/if}
				</div>
			</div>
		{/if}
		{#if unserved.length > 0}
			<h3>{stepText.unservedHeading(unserved.length)}</h3>
			<ul class="unserved">
				{#each unserved as u (u.id)}
					<li>
						<button type="button" onclick={() => (ui.selectedId = u.id)}>
							<span class="name"><PatientBadge id={u.id} color={u.color} selected={ui.selectedId === u.id} /><strong>{u.label}</strong></span>
							<span>{u.text}</span>
						</button>
					</li>
				{/each}
			</ul>
		{:else}
			<p class="all-served">{stepText.allServed}</p>
		{/if}
		{#if usedRoutes.length > 0}
			<ul class="legend">
				{#each usedRoutes as r (r.vehicle)}
					{#if r.driver_patient_id != null}
						{@const driverLabel =
							patients.find((p) => p.id === r.driver_patient_id)?.label ?? ''}
						<li>
							<span class="swatch dashed" style:border-color={vehicleColor(r.vehicle)}></span>
							<span style:color={vehicleColor(r.vehicle)}><VehicleIcon type="car" size={16} /></span>{driverLabel} — vlastiti prijevoz
						</li>
					{:else}
						{@const vType = plan.vehicles?.[r.vehicle - 1]?.type}
						{@const vLabel = vType ? VEHICLE_LABEL[vType] : undefined}
						<li>
							<span class="swatch" style:background={vehicleColor(r.vehicle)}></span>
							<span style:color={vehicleColor(r.vehicle)}><VehicleIcon type={routeIconType(r, plan.vehicles)} size={16} /></span>
							Vozilo {r.vehicle}{#if vLabel} — {vLabel}{/if}
						</li>
					{/if}
				{/each}
			</ul>
			<p class="note">{PICKUP_ORDER_NOTE}</p>
		{/if}
		<PlaybackControls />
		<Timeline
			routes={usedRoutes}
			vehicles={plan.vehicles}
			openHour={hospitalCapacity.open_hour}
			closeHour={hospitalCapacity.close_hour}
			nowMinute={playback.active ? playback.t : null}
		/>
	</section>
{/if}

<style>
	h2 {
		font-size: 1rem;
		margin: 1.25rem 0 0.5rem;
	}
	h2.first {
		margin-top: 0;
	}
	.all-served {
		margin: 0.5rem 0 0.75rem;
		font-size: 0.9rem;
		font-weight: 600;
	}
	.presets {
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
	}
	.preset {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 0.15rem;
		padding: 0.5rem 0.65rem;
		text-align: left;
		font: inherit;
		background: #fff;
		border: 1px solid #c9ccd1;
		border-radius: 6px;
		cursor: pointer;
	}
	.preset:hover:not(:disabled) {
		border-color: #1d4e89;
	}
	.preset:disabled {
		cursor: not-allowed;
		opacity: 0.6;
	}
	.preset-line {
		font-size: 0.85rem;
		color: #333;
	}
	.preset-desc {
		font-size: 0.8rem;
		color: #555;
	}
	h3 {
		font-size: 0.95rem;
		margin: 0.75rem 0 0.4rem;
	}
	.hospital-fields {
		display: flex;
		flex-direction: column;
		gap: 0.45rem;
	}
	.field-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem;
	}
	.field-label {
		font-size: 0.9rem;
	}
	.hours-selects {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		font-size: 0.85rem;
	}
	.hours-selects label {
		display: flex;
		align-items: center;
		gap: 0.25rem;
	}
	.hours-selects select {
		font: inherit;
		padding: 0.2rem 0.3rem;
	}
	.hours-selects select:disabled {
		cursor: not-allowed;
	}
	.vehicle-list {
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
	}
	.vehicle-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem;
	}
	.vehicle-label {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		color: #444;
		font-size: 0.9rem;
	}
	.stepper {
		display: flex;
		align-items: center;
		gap: 0.45rem;
	}
	.stepper button {
		width: 2rem;
		height: 2rem;
		font-size: 1.1rem;
		cursor: pointer;
	}
	.stepper button:disabled,
	.primary:disabled {
		cursor: not-allowed;
	}
	output {
		min-width: 1.5rem;
		text-align: center;
		font-weight: 600;
	}
	.hint {
		color: #555;
		font-size: 0.85rem;
		margin: 0;
	}
	.run {
		margin-top: 1.5rem;
		padding-top: 0.25rem;
		border-top: 1px solid #e3e5e8;
	}
	.run h2 {
		margin-top: 0.9rem;
	}
	h3.first {
		margin-top: 0;
	}
	.run .hint {
		margin-top: 0.4rem;
	}
	.primary {
		width: 100%;
		padding: 0.6rem;
		font: inherit;
		font-weight: 600;
		color: #fff;
		background: #1d4e89;
		border: 0;
		border-radius: 6px;
		cursor: pointer;
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 0.5rem;
	}
	.primary:disabled {
		background: #8a9db5;
	}
	.spinner {
		width: 0.9rem;
		height: 0.9rem;
		border: 2px solid rgba(255, 255, 255, 0.4);
		border-top-color: #fff;
		border-radius: 50%;
		animation: spin 0.8s linear infinite;
	}
	@keyframes spin {
		to {
			transform: rotate(360deg);
		}
	}
	.error {
		margin: 0.5rem 0 0;
		padding: 0.5rem 0.6rem;
		background: #fdecea;
		border: 1px solid #f5b5ae;
		border-radius: 6px;
		color: #8a1c10;
		font-size: 0.9rem;
	}
	.warning {
		margin: 0.75rem 0 0.5rem;
		padding: 0.5rem 0.6rem;
		background: #fff8e1;
		border: 1px solid #f0c36d;
		border-radius: 6px;
		color: #6d4c00;
		font-size: 0.9rem;
	}
	.note {
		margin: 0.75rem 0 0.5rem;
		font-size: 0.85rem;
		color: #555;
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
		color: #222;
	}
	.legend li {
		display: flex;
		align-items: center;
		gap: 0.35rem;
	}
	.swatch {
		display: inline-block;
		width: 1.2rem;
		height: 0.3rem;
		border-radius: 2px;
	}
	.swatch.dashed {
		background: transparent;
		height: 0;
		border-top: 3px dashed;
		border-radius: 0;
	}
	.tiles {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 0.4rem;
		margin: 0.5rem 0 0.75rem;
	}
	.tile {
		display: flex;
		flex-direction: column;
		gap: 0.2rem;
		padding: 0.5rem 0.4rem;
		background: #f3f6fa;
		border: 1px solid #d6dfeb;
		border-radius: 6px;
	}
	.tile strong {
		font-size: 1.15rem;
		color: #1d4e89;
	}
	.tile span {
		font-size: 0.75rem;
		color: #555;
	}
	.tile span.before {
		color: #1d4e89;
		font-weight: 600;
	}
	.previous-block {
		margin-top: 1rem;
		padding: 0.5rem 0.6rem;
		background: #f3f6fa;
		border: 1px solid #d6dfeb;
		border-radius: 6px;
	}
	.previous-block h3 {
		margin: 0 0 0.2rem;
	}
	.previous-block .note {
		margin: 0.2rem 0;
	}
	.block-line {
		margin: 0;
		font-size: 0.9rem;
		font-weight: 600;
	}
	.unserved li {
		border-bottom: 1px solid #eee;
		font-size: 0.9rem;
	}
	.unserved button {
		display: flex;
		flex-direction: column;
		width: 100%;
		padding: 0.35rem 0;
		font: inherit;
		text-align: left;
		background: none;
		border: 0;
		cursor: pointer;
	}
	.name {
		min-width: 0;
		display: flex;
		align-items: center;
		gap: 0.4rem;
	}
	.name strong {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.unserved span {
		color: #555;
		font-size: 0.85rem;
	}
</style>
