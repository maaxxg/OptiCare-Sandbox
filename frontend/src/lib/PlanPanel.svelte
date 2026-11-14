<script lang="ts">
	import PatientList from './PatientList.svelte';
	import { patients } from './patients.svelte';
	import {
		plan,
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
		MISSING_GEOMETRY_TEXT,
		REASON_TEXT,
		REASON_FALLBACK,
		TRAVEL_SOURCE_TEXT
	} from './texts';

	const openHours = Array.from(
		{ length: OPEN_HOUR_MAX - OPEN_HOUR_MIN + 1 },
		(_, i) => OPEN_HOUR_MIN + i
	);
	const closeHours = Array.from(
		{ length: CLOSE_HOUR_MAX - CLOSE_HOUR_MIN + 1 },
		(_, i) => CLOSE_HOUR_MIN + i
	);

	const total = $derived(totalVehicles());
	const unserved = $derived(
		(plan.result?.unserved ?? []).map((u) => ({
			label: patients.find((p) => p.id === u.patient_id)?.label ?? '',
			text: REASON_TEXT[u.reason] ?? REASON_FALLBACK
		}))
	);
	const usedRoutes = $derived(
		[...(plan.result?.routes ?? [])].sort((a, b) => a.vehicle - b.vehicle)
	);
	const hasMissingGeometry = $derived(
		plan.result?.travel_time_source === 'road' &&
			(plan.result.routes ?? []).some((r) => r.geometry == null)
	);
</script>

<section>
	<h2>Bolnica</h2>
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
</section>

<section>
	<h2>Vozila ({total} od {MAX_VEHICLES})</h2>
	<div class="vehicle-list">
		{#each VEHICLE_CATALOGUE as vt (vt.key)}
			{@const count = fleet[vt.key] ?? 0}
			<div class="vehicle-row">
				<span class="vehicle-label">{vt.label}</span>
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
		<p class="hint" role="status">Izračun traje nekoliko sekundi.</p>
	{/if}
	{#if plan.status === 'error' && plan.errorKey}
		<p class="error" role="alert">{ERROR_TEXT[plan.errorKey]}</p>
	{/if}
</section>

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
		{#if usedRoutes.length > 0}
			<ul class="legend">
				{#each usedRoutes as r (r.vehicle)}
					{#if r.driver_patient_id != null}
						{@const driverLabel =
							patients.find((p) => p.id === r.driver_patient_id)?.label ?? ''}
						<li>
							<span class="swatch dashed" style:border-color={vehicleColor(r.vehicle)}></span>
							{driverLabel} — vlastiti prijevoz
						</li>
					{:else}
						{@const vType = plan.vehicles?.[r.vehicle - 1]?.type}
						{@const vLabel = vType ? VEHICLE_LABEL[vType] : undefined}
						<li>
							<span class="swatch" style:background={vehicleColor(r.vehicle)}></span>
							Vozilo {r.vehicle}{#if vLabel} — {vLabel}{/if}
						</li>
					{/if}
				{/each}
			</ul>
		{/if}
		{#if unserved.length > 0}
			<h3>Nisu uključeni u plan</h3>
			<ul class="unserved">
				{#each unserved as u (u.label)}
					<li><strong>{u.label}</strong><span>{u.text}</span></li>
				{/each}
			</ul>
		{/if}
	</section>
{/if}

<style>
	h2 {
		font-size: 1rem;
		margin: 1.25rem 0 0.5rem;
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
		margin-top: 1rem;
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
	.unserved li {
		display: flex;
		flex-direction: column;
		padding: 0.35rem 0;
		border-bottom: 1px solid #eee;
		font-size: 0.9rem;
	}
	.unserved span {
		color: #555;
		font-size: 0.85rem;
	}
</style>
