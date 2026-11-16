<script lang="ts">
	import type { Route } from './api';
	import { DEPARTMENTS, VEHICLE_LABEL } from './api';
	import VehicleIcon from './VehicleIcon.svelte';
	import { routeIconType } from './vehicleIcon';
	import { pickupOrder } from './routeGeometry';
	import { patients } from './patients.svelte';
	import { vehicleColor } from './plan.svelte';
	import {
		TIMELINE_HEADING,
		TIMELINE_BETWEEN_TRIPS,
		timelineText as T,
		formatTime
	} from './texts';

	let {
		routes,
		vehicles,
		openHour,
		closeHour,
		nowMinute = null
	}: {
		routes: Route[];
		vehicles: { type: string }[] | undefined;
		openHour: number;
		closeHour: number;
		nowMinute?: number | null;
	} = $props();

	const axisStart = $derived((openHour - 1) * 60);
	const axisEnd = $derived(closeHour * 60);
	const pct = (t: number) => ((t - axisStart) / (axisEnd - axisStart)) * 100;
	const tickStep = $derived(closeHour - (openHour - 1) > 10 ? 3 : 2);
	const ticks = $derived(
		Array.from(
			{ length: Math.floor((closeHour - (openHour - 1)) / tickStep) + 1 },
			(_, i) => openHour - 1 + i * tickStep
		)
	);

	const labelOf = (id: number | null) => patients.find((p) => p.id === id)?.label ?? '';
	const durationOf = (id: number | null) => {
		const dep = DEPARTMENTS.find((d) => d.key === patients.find((p) => p.id === id)?.department);
		return dep ? { name: dep.label, min: dep.durationMin } : undefined;
	};

	const rows = $derived(
		[...routes]
			.sort((a, b) => a.vehicle - b.vehicle)
			.map((r) => {
				const driver = r.driver_patient_id ?? null;
				const vType = vehicles?.[r.vehicle - 1]?.type;
				const title =
					driver != null
						? T.driverRow(labelOf(driver))
						: T.vehicleRow(r.vehicle, vType ? VEHICLE_LABEL[vType] : undefined);

				const order = pickupOrder(r);
				const markers: { t: number; kind: 'pickup' | 'arrival'; tip: string }[] = [];
				const lines: string[] = [];
				const segments: { from: number; to: number }[] = [];
				const gaps: { from: number; to: number }[] = [];
				let segFrom = r.stops[0].time;
				let prev: string | null = null;
				let lastDrop = 0;
				for (const s of r.stops) {
					const t = formatTime(s.time);
					const label = labelOf(s.patient_id);
					if (s.kind === 'start') {
						lines.push(driver != null ? T.departHome(t, labelOf(driver)) : T.departHospital(t));
					} else if (s.kind === 'pickup') {
						if (driver == null || s.patient_id !== driver) {
							lines.push(T.pickup(order.get(s.patient_id!) ?? 0, t, label));
							markers.push({ t: s.time, kind: 'pickup', tip: T.pickupTip(label, t) });
						}
						if (prev === 'dropoff') {
							segments.push({ from: segFrom, to: lastDrop });
							gaps.push({ from: lastDrop, to: s.time });
							segFrom = s.time;
						}
					} else if (s.kind === 'dropoff') {
						const d = durationOf(s.patient_id);
						lines.push(
							d
								? T.arrival(t, label, d.name, t, formatTime(s.time + d.min))
								: `${t} dolazak u bolnicu — ${label}`
						);
						if (prev !== 'dropoff') {
							markers.push({ t: s.time, kind: 'arrival', tip: T.arrivalTip(t) });
						}
						lastDrop = s.time;
					} else if (s.kind === 'end' && driver == null) {
						lines.push(T.back(t));
					}
					prev = s.kind;
				}
				segments.push({ from: segFrom, to: r.stops[r.stops.length - 1].time });
				return { r, driver, title, icon: routeIconType(r, vehicles), markers, lines, segments, gaps, color: vehicleColor(r.vehicle) };
			})
	);
</script>

{#if rows.length > 0}
	<div class="timeline">
		<h3>{TIMELINE_HEADING}</h3>
		<div class="axis" aria-hidden="true">
			{#each ticks as h (h)}
				<span style:left="{pct(h * 60)}%">{h}:00</span>
			{/each}
		</div>
		{#each rows as row (row.r.vehicle)}
			<details>
				<summary
					><span class="sum"
						><span style:color={row.color}><VehicleIcon type={row.icon} size={16} /></span
						><span class="swatch" class:dashed={row.driver != null} style:--c={row.color}></span
						>{row.title}</span
					></summary
				>
				<ul class="stops">
					{#each row.lines as line, i (i)}
						<li>{line}</li>
					{/each}
				</ul>
			</details>
			<div class="track">
				<div
					class="hours"
					style:left="{pct(openHour * 60)}%"
					style:width="{pct(closeHour * 60) - pct(openHour * 60)}%"
				></div>
				{#each row.segments as g, i (i)}
					<div
						class="bar"
						class:dashed={row.driver != null}
						style:left="{pct(g.from)}%"
						style:width="{Math.max(0.5, pct(g.to) - pct(g.from))}%"
						style:background={row.driver != null ? 'transparent' : row.color}
						style:border-color={row.color}
					></div>
				{/each}
				{#each row.gaps as g, i (i)}
					<div
						class="gap"
						title={TIMELINE_BETWEEN_TRIPS}
						style:left="{pct(g.from)}%"
						style:width="{pct(g.to) - pct(g.from)}%"
						style:background={row.color}
					></div>
				{/each}
				{#if nowMinute != null}
					<div class="now" style:left="{Math.min(100, Math.max(0, pct(nowMinute)))}%"></div>
				{/if}
				{#each row.markers as m, i (i)}
					<span
						class={m.kind}
						title={m.tip}
						style:left="{pct(m.t)}%"
						style:--c={row.color}
					></span>
				{/each}
			</div>
		{/each}
	</div>
{/if}

<style>
	.timeline {
		margin-top: 0.75rem;
	}
	h3 {
		font-size: 0.95rem;
		margin: 0 0 0.3rem;
	}
	.axis {
		position: relative;
		height: 1rem;
		font-size: 0.7rem;
		color: #555;
	}
	.axis span {
		position: absolute;
		transform: translateX(-50%);
	}
	details {
		margin-top: 0.4rem;
		font-size: 0.85rem;
	}
	summary {
		display: list-item;
		cursor: pointer;
		font-weight: 600;
		color: #222;
	}
	.sum {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		vertical-align: middle;
	}
	.swatch {
		width: 1rem;
		height: 0.3rem;
		border-radius: 2px;
		background: var(--c);
	}
	.swatch.dashed {
		height: 0;
		background: none;
		border-top: 3px dashed var(--c);
		border-radius: 0;
	}
	.stops {
		margin: 0.25rem 0 0.25rem 1rem;
		padding: 0;
		font-size: 0.8rem;
		color: #333;
	}
	.track {
		position: relative;
		height: 1.1rem;
		margin-top: 0.15rem;
	}
	.hours {
		position: absolute;
		top: 0;
		bottom: 0;
		background: #eef2f7;
	}
	.bar,
	.gap {
		position: absolute;
		top: 0.4rem;
		height: 0.3rem;
		border-radius: 2px;
	}
	.bar.dashed {
		height: 0;
		border-top: 3px dashed;
		border-radius: 0;
	}
	.gap {
		opacity: 0.3;
	}
	.now {
		position: absolute;
		top: 0;
		bottom: 0;
		width: 2px;
		margin-left: -1px;
		background: #d62828;
		pointer-events: none;
	}
	.pickup,
	.arrival {
		position: absolute;
		transform: translateX(-50%);
	}
	.pickup {
		top: 0.2rem;
		width: 0.6rem;
		height: 0.6rem;
		border-radius: 50%;
		background: #fff;
		border: 2px solid var(--c);
		box-sizing: border-box;
	}
	.arrival {
		top: 0;
		width: 3px;
		height: 1.1rem;
		background: var(--c);
	}
</style>
