<script lang="ts">
	import { DEPARTMENTS, type DepartmentKey } from './api';
	import {
		patients,
		MOBILITY,
		MOBILITY_ORDER,
		TIME_WINDOWS,
		setMobility,
		setDepartment,
		setTimeWindow,
		setLivesAlone,
		setOwnCar,
		setTakesOthers,
		setOfferedSeats,
		removePatient
	} from './patients.svelte';

	let { id }: { id: number } = $props();
	const patient = $derived(patients.find((p) => p.id === id));

	function formatDuration(min: number): string {
		return min >= 60 && min % 60 === 0 ? `${min / 60} h` : `${min} min`;
	}
</script>

{#if patient}
	<div class="card">
		<strong>{patient.label} · {patient.place}</strong>
		<fieldset>
			<legend>Pokretljivost</legend>
			{#each MOBILITY_ORDER as m (m)}
				<label>
					<input
						type="radio"
						name="mobility-{id}"
						checked={patient.mobility === m}
						onchange={() => setMobility(id, m)}
					/>
					<span class="dot" style:background={MOBILITY[m].color}></span>
					{MOBILITY[m].label}
				</label>
			{/each}
		</fieldset>
		<label class="field">
			<span>Zavod</span>
			<select
				value={patient.department}
				onchange={(e) => setDepartment(id, e.currentTarget.value as DepartmentKey)}
			>
				{#each DEPARTMENTS as d (d.key)}
					<option value={d.key}>{d.label} ({formatDuration(d.durationMin)})</option>
				{/each}
			</select>
		</label>
		<fieldset>
			<legend>Dolazak</legend>
			{#each TIME_WINDOWS as tw (tw.key)}
				<label>
					<input
						type="radio"
						name="window-{id}"
						checked={patient.timeWindow === tw.key}
						onchange={() => setTimeWindow(id, tw.key)}
					/>
					{tw.label}
				</label>
			{/each}
		</fieldset>
		<label class="alone">
			<input
				type="checkbox"
				checked={patient.livesAlone}
				onchange={(e) => setLivesAlone(id, e.currentTarget.checked)}
			/>
			Živi sam/sama
		</label>
		<label class="alone">
			<input
				type="checkbox"
				checked={patient.ownCar}
				onchange={(e) => setOwnCar(id, e.currentTarget.checked)}
			/>
			Ima vlastiti prijevoz
		</label>
		{#if patient.ownCar && (patient.mobility === 'walks' || patient.mobility === 'cane')}
			<label class="alone indent">
				<input
					type="checkbox"
					checked={patient.takesOthers}
					onchange={(e) => setTakesOthers(id, e.currentTarget.checked)}
				/>
				Može povesti druge pacijente
			</label>
			{#if patient.takesOthers}
				<div class="seats-row indent">
					<span>Slobodnih mjesta</span>
					<div class="stepper">
						<button
							type="button"
							aria-label="Smanji broj slobodnih mjesta"
							disabled={patient.offeredSeats <= 1}
							onclick={() => setOfferedSeats(id, patient.offeredSeats - 1)}>−</button
						>
						<output>{patient.offeredSeats}</output>
						<button
							type="button"
							aria-label="Povećaj broj slobodnih mjesta"
							disabled={patient.offeredSeats >= 4}
							onclick={() => setOfferedSeats(id, patient.offeredSeats + 1)}>+</button
						>
					</div>
				</div>
			{/if}
		{/if}
		<button type="button" onclick={() => removePatient(id)}>Ukloni</button>
	</div>
{/if}

<style>
	.card {
		box-sizing: border-box;
		width: 100%;
		font-family: system-ui, sans-serif;
	}
	strong {
		display: block;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	button {
		box-sizing: border-box;
	}
	fieldset {
		border: 0;
		padding: 0;
		margin: 0.45rem 0;
	}
	legend,
	.field span {
		padding: 0;
		font-size: 0.8rem;
		color: #555;
	}
	.field {
		display: flex;
		flex-direction: column;
		align-items: stretch;
		gap: 0.15rem;
		margin: 0.45rem 0;
	}
	select {
		width: 100%;
		font-size: 0.85rem;
		padding: 0.2rem 0.25rem;
	}
	label {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		padding: 0.12rem 0;
		cursor: pointer;
	}
	.alone {
		margin: 0.35rem 0 0.5rem;
	}
	.indent {
		margin-left: 1rem;
	}
	.seats-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.4rem;
		margin: 0.25rem 0 0.5rem 1rem;
		font-size: 0.85rem;
	}
	.stepper {
		display: flex;
		align-items: center;
		gap: 0.35rem;
	}
	.stepper button {
		width: 1.6rem;
		height: 1.6rem;
		padding: 0;
		cursor: pointer;
	}
	.stepper output {
		min-width: 1rem;
		text-align: center;
		font-weight: 600;
	}
	.dot {
		width: 0.8rem;
		height: 0.8rem;
		border-radius: 50%;
	}
</style>
