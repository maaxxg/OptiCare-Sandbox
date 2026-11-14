<script lang="ts">
	import { patients, MOBILITY, MOBILITY_ORDER, setMobility, removePatient } from './patients.svelte';

	let { id }: { id: number } = $props();
	const patient = $derived(patients.find((p) => p.id === id));
</script>

{#if patient}
	<div class="card">
		<strong>{patient.label}</strong>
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
		margin: 0.5rem 0;
	}
	legend {
		padding: 0;
		font-size: 0.8rem;
		color: #555;
	}
	label {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		padding: 0.15rem 0;
		cursor: pointer;
	}
	.dot {
		width: 0.8rem;
		height: 0.8rem;
		border-radius: 50%;
	}
</style>
