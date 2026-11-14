<script lang="ts">
	import PatientList from './PatientList.svelte';
	import { patients } from './patients.svelte';
	import { plan, fleet, totalVehicles, vehicleColor, setFleetCount, runPlan } from './plan.svelte';
	import { MAX_VEHICLES, VEHICLE_CATALOGUE, VEHICLE_LABEL } from './api';
	import { ERROR_TEXT, REASON_TEXT, REASON_FALLBACK } from './texts';

	const total = $derived(totalVehicles());
	const unserved = $derived(
		(plan.result?.unserved ?? []).map((u) => ({
			label: patients.find((p) => p.id === u.patient_id)?.label ?? '',
			text: REASON_TEXT[u.reason] ?? REASON_FALLBACK
		}))
	);
	const usedVehicles = $derived(
		[...new Set((plan.result?.routes ?? []).map((r) => r.vehicle))].sort((a, b) => a - b)
	);
</script>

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
		{#if plan.result.travel_time_source === 'straight_line'}
			<p class="note">Udaljenosti i vrijeme vožnje procijenjeni su zračnom linijom, ne stvarnim cestama.</p>
		{/if}
		{#if usedVehicles.length > 0}
			<ul class="legend">
				{#each usedVehicles as v (v)}
					{@const vType = plan.vehicles?.[v - 1]?.type}
					{@const vLabel = vType ? VEHICLE_LABEL[vType] : undefined}
					<li>
						<span class="swatch" style:background={vehicleColor(v)}></span>
						Vozilo {v}{#if vLabel} — {vLabel}{/if}
					</li>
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
