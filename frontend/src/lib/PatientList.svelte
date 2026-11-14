<script lang="ts">
	import { patients, ui, MOBILITY, MOBILITY_ORDER, removePatient } from './patients.svelte';
	import { plan, vehicleColor } from './plan.svelte';
	import { formatTime } from './texts';

	const servedById = $derived(
		new Map((plan.status === 'done' ? (plan.result?.served ?? []) : []).map((s) => [s.patient_id, s]))
	);
</script>

<section>
	<h2>Pacijenti ({patients.length})</h2>

	<ul class="legend">
		{#each MOBILITY_ORDER as m (m)}
			<li><span class="dot" style:background={MOBILITY[m].color}></span>{MOBILITY[m].label}</li>
		{/each}
	</ul>

	{#if patients.length === 0}
		<p class="empty">Kliknite na kartu unutar označenog područja da biste dodali pacijenta.</p>
	{:else}
		<ul class="list">
			{#each patients as p (p.id)}
				<li>
					<button type="button" class="row" onclick={() => (ui.selectedId = p.id)}>
						<span class="dot" style:background={MOBILITY[p.mobility].color}></span>
						<span class="name">{p.label}</span>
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
	h2 {
		font-size: 1rem;
		margin: 1.25rem 0 0.5rem;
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
	.dot {
		flex: none;
		width: 0.8rem;
		height: 0.8rem;
		border-radius: 50%;
	}
	.empty {
		color: #555;
		font-size: 0.9rem;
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
		flex: none;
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
		padding-left: 1.3rem;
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
