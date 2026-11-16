<script lang="ts">
	import { onMount, untrack } from 'svelte';
	import type * as Leaflet from 'leaflet';
	import 'leaflet/dist/leaflet.css';
	import { granica, bolnica } from './data';
	import { haversineM, isInside } from './geo';
	import { patients, ui, addPatient, MOBILITY } from './patients.svelte';
	import { plan, vehicleColor } from './plan.svelte';
	import type { Route } from './api';
	import { PATIENT_CAP_TEXT, timelineText } from './texts';
	import { VEHICLE_LABEL } from './api';
	import { playback, getTracks } from './playback.svelte';
	import { positionAt, patientStateAt } from './playback';
	import { vehicleIconSvg, routeIconType } from './vehicleIcon';
	import {
		routeLatLngs,
		pickupOrder,
		stopVertexIndices,
		cumulativeM,
		sampleAt,
		type LatLng
	} from './routeGeometry';

	const ARROW_EVERY_M = 15_000;
	const ARROW_MIN_LEG_M = 300;

	const ORS_ATTRIBUTION =
		'© <a href="https://openrouteservice.org">openrouteservice.org</a> (HeiGIT)';

	let container: HTMLDivElement;
	let L: typeof Leaflet | undefined;
	let map: Leaflet.Map | undefined;
	let ready = $state(false);
	let message = $state('');
	let messageTimer: ReturnType<typeof setTimeout> | undefined;
	const markers = new Map<number, Leaflet.Marker>();
	let routeLayer: Leaflet.LayerGroup | undefined;
	let playLayer: Leaflet.LayerGroup | undefined;
	let playMarkers = new Map<number, Leaflet.Marker>();
	let attributionControl: Leaflet.Control.Attribution | undefined;
	let hasOrsAttribution = false;
	let resizeObserver: ResizeObserver | undefined;

	function showMessage(text: string) {
		message = text;
		clearTimeout(messageTimer);
		messageTimer = setTimeout(() => (message = ''), 4000);
	}

	let hintShown = false;
	function selectFromMap(id: number) {
		ui.fromMap = true;
		ui.selectedId = id;
		if (!hintShown && window.matchMedia('(max-width: 760px)').matches) {
			hintShown = true;
			showMessage('Podaci o pacijentu su ispod karte.');
		}
	}

	function badgeIcon(id: number, color: string) {
		return L!.divIcon({
			className: 'patient-badge-wrap',
			html: `<span class="patient-badge" style="background:${color};--c:${color}">${id}</span>`,
			iconSize: [28, 28],
			iconAnchor: [14, 14]
		});
	}

	const appliedColor = new Map<number, string>();

	function createMarker(id: number, lat: number, lon: number) {
		const label = patients.find((p) => p.id === id)?.label ?? '';
		const marker = L!
			.marker([lat, lon], {
				title: label,
				keyboard: true,
				pane: 'markers',
				bubblingMouseEvents: false
			})
			.on('click', () => selectFromMap(id))
			.addTo(map!);
		markers.set(id, marker);
	}

	// Keep markers in sync with the patient state; the icon is replaced only when the colour changes.
	$effect(() => {
		if (!ready) return;
		const ids = new Set<number>();
		for (const p of patients) {
			ids.add(p.id);
			if (!markers.has(p.id)) createMarker(p.id, p.lat, p.lon);
			const color = MOBILITY[p.mobility].color;
			if (appliedColor.get(p.id) !== color) {
				markers.get(p.id)!.setIcon(badgeIcon(p.id, color));
				appliedColor.set(p.id, color);
			}
		}
		for (const [id, marker] of markers) {
			if (!ids.has(id)) {
				marker.remove();
				markers.delete(id);
				appliedColor.delete(id);
			}
		}
	});

	// Selection toggles a class on the existing element, so keyboard focus stays on the marker.
	$effect(() => {
		const sel = ui.selectedId;
		void patients.map((p) => p.mobility);
		void ready;
		for (const [id, marker] of markers) {
			marker.getElement()?.querySelector('.patient-badge')?.classList.toggle('selected', id === sel);
		}
	});

	// Pan to the selected patient only when it is outside the current view.
	$effect(() => {
		const sel = ui.selectedId;
		if (!ready || !map || sel === null) return;
		const m = markers.get(sel);
		if (m && !map.getBounds().contains(m.getLatLng())) map.panTo(m.getLatLng());
	});

	const project = (p: LatLng) => L!.CRS.EPSG3857.project(L!.latLng(p[0], p[1]));

	// Chevrons along each leg between stops: about one per 15 km, at least one per leg.
	function addDirectionArrows(r: Route, pts: LatLng[], color: string) {
		const idx = stopVertexIndices(r, pts);
		const cum = cumulativeM(pts);
		for (let k = 1; k < idx.length; k++) {
			const from = cum[idx[k - 1]];
			const len = cum[idx[k]] - from;
			if (len < ARROW_MIN_LEG_M) continue;
			const n = Math.max(1, Math.round(len / ARROW_EVERY_M));
			for (let j = 0; j < n; j++) {
				const { point, bearing } = sampleAt(pts, cum, from + ((j + 0.5) * len) / n, project);
				L!.marker(point, {
					icon: L!.divIcon({
						className: 'route-arrow-wrap',
						html: `<svg class="route-arrow" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="transform:rotate(${bearing.toFixed(1)}deg)"><path d="M5 16l7-8 7 8" stroke="#fff" stroke-width="7"/><path d="M5 16l7-8 7 8" stroke="${color}" stroke-width="4"/></svg>`,
						iconSize: [14, 14],
						iconAnchor: [7, 7]
					}),
					interactive: false,
					keyboard: false,
					pane: 'arrows'
				}).addTo(routeLayer!);
			}
		}
	}

	// One icon per route, at the midpoint (by length) of its first trip, or the whole route for a patient-driver.
	function addVehicleBadge(r: Route, pts: LatLng[], color: string) {
		const idx = stopVertexIndices(r, pts);
		const firstDrop = r.stops.findIndex((s) => s.kind === 'dropoff');
		const endIdx = r.driver_patient_id != null || firstDrop < 0 ? pts.length - 1 : idx[firstDrop];
		const cum = cumulativeM(pts);
		const { point } = sampleAt(pts, cum, cum[endIdx] / 2, project);
		L!.marker(point, { ...vehicleBadgeOptions(r, color, ''), interactive: false, keyboard: false }).addTo(routeLayer!);
	}

	// Same badge for the static view and for the moving icon of the day playback.
	function vehicleBadgeOptions(r: Route, color: string, extraClass: string): Leaflet.MarkerOptions {
		const type = routeIconType(r, plan.vehicles);
		const title =
			r.driver_patient_id != null
				? timelineText.driverRow(patients.find((p) => p.id === r.driver_patient_id)?.label ?? '')
				: timelineText.vehicleRow(r.vehicle, VEHICLE_LABEL[plan.vehicles?.[r.vehicle - 1]?.type ?? '']);
		return {
			icon: L!.divIcon({
				className: `vehicle-badge-wrap ${extraClass}`.trim(),
				html: `<span class="vehicle-badge" style="color:${color};border-color:${color}">${vehicleIconSvg(type, 16)}</span>`,
				iconSize: [26, 26],
				iconAnchor: [13, 13]
			}),
			title,
			pane: 'vehicles'
		};
	}

	// Pickup order next to each patient's marker, numbered only from the response stop order.
	function addOrderBadges(r: Route, color: string) {
		const order = pickupOrder(r);
		for (const s of r.stops) {
			const n = s.kind === 'pickup' && s.patient_id != null ? order.get(s.patient_id) : undefined;
			if (n === undefined) continue;
			L!.marker([s.lat, s.lon], {
				icon: L!.divIcon({
					className: 'order-badge-wrap',
					html: `<span class="order-badge" style="background:${color}">${n}</span>`,
					iconSize: [16, 16],
					iconAnchor: [-3, 19]
				}),
				interactive: false,
				keyboard: false,
				pane: 'order'
			}).addTo(routeLayer!);
		}
	}

	// Draw one polyline per route; cleared whenever the plan is not `done`.
	$effect(() => {
		if (!ready || !L || !routeLayer) return;
		routeLayer.clearLayers();
		if (plan.status !== 'done' || !plan.result) return;
		for (const r of plan.result.routes) {
			const hasGeometry = !!(r.geometry && r.geometry.length >= 2);
			const latlngs = routeLatLngs(r);
			const isDriver = r.driver_patient_id != null;
			const isSelfOnly = isDriver && r.stops.filter((s) => s.kind === 'pickup').length === 1;
			const dashArray = !hasGeometry
				? '6, 8'
				: isDriver
					? isSelfOnly
						? '4 6'
						: '8 6'
					: undefined;
			const color = vehicleColor(r.vehicle);
			L.polyline(latlngs, {
				color,
				weight: isSelfOnly ? 2.5 : 4,
				opacity: 0.85,
				dashArray,
				interactive: false,
				pane: 'routes'
			}).addTo(routeLayer);

			addDirectionArrows(r, latlngs, color);
			addVehicleBadge(r, latlngs, color);
			addOrderBadges(r, color);

			for (const s of r.stops) {
				if (s.kind === 'pickup' && s.road_point) {
					const distM = Math.round(haversineM(s.road_point, [s.lat, s.lon]));
					L.polyline([s.road_point, [s.lat, s.lon]], {
						color,
						weight: 3,
						opacity: 0.85,
						dashArray: '6, 8',
						interactive: false,
						pane: 'routes'
					}).addTo(routeLayer);
					L.circleMarker(s.road_point, {
						radius: 4,
						color: '#fff',
						weight: 1.5,
						fillColor: color,
						fillOpacity: 1,
						pane: 'markers'
					})
						.bindTooltip(`Najbliža cesta (~${distM} m do pacijenta)`)
						.addTo(routeLayer);
				}
			}
		}
	});

	// Playback: moving vehicle icons exist only while the playback is active; the static badges are hidden by CSS.
	$effect(() => {
		if (!ready || !L || !map || !playLayer) return;
		const on = playback.active && plan.status === 'done' && !!plan.result;
		map.getPane('vehicles')!.classList.toggle('playing', on);
		playLayer.clearLayers();
		playMarkers = new Map();
		if (!on) return;
		untrack(() => {
			for (const tr of getTracks()) {
				const color = vehicleColor(tr.route.vehicle);
				const marker = L!
					.marker(positionAt(tr, playback.t), {
						...vehicleBadgeOptions(tr.route, color, 'moving'),
						interactive: false,
						keyboard: false
					})
					.addTo(playLayer!);
				playMarkers.set(tr.route.vehicle, marker);
			}
		});
	});

	// Each frame only moves the existing icons and toggles classes on the existing patient badges.
	$effect(() => {
		if (!ready) return;
		if (!playback.active) {
			for (const marker of markers.values()) {
				marker.getElement()?.querySelector('.patient-badge')?.classList.remove('in-vehicle', 'arrived');
			}
			return;
		}
		const t = playback.t;
		const tracks = getTracks();
		for (const tr of tracks) playMarkers.get(tr.route.vehicle)?.setLatLng(positionAt(tr, t));
		const states = patientStateAt(t, tracks);
		for (const [id, marker] of markers) {
			const badge = marker.getElement()?.querySelector('.patient-badge');
			const state = states.get(id);
			badge?.classList.toggle('in-vehicle', state === 'in_vehicle');
			badge?.classList.toggle('arrived', state === 'arrived');
		}
	});

	// Show ORS attribution only when the active plan uses road travel times.
	$effect(() => {
		if (!ready || !attributionControl) return;
		const show = plan.status === 'done' && plan.result?.travel_time_source === 'road';
		if (show && !hasOrsAttribution) {
			attributionControl.addAttribution(ORS_ATTRIBUTION);
			hasOrsAttribution = true;
		} else if (!show && hasOrsAttribution) {
			attributionControl.removeAttribution(ORS_ATTRIBUTION);
			hasOrsAttribution = false;
		}
	});

	onMount(() => {
		let cancelled = false;

		(async () => {
			L = await import('leaflet');
			if (cancelled) return;

			map = L.map(container, {
				zoomControl: false,
				attributionControl: false
			});

			L.control.zoom({ zoomInTitle: 'Povećaj', zoomOutTitle: 'Smanji' }).addTo(map);

			attributionControl = L.control
				.attribution({ prefix: '<a href="https://leafletjs.com">Leaflet</a>' })
				.addTo(map);

			// CARTO requires a key; it is public by design (sent with every tile request).
			const cartoKey = import.meta.env.VITE_CARTO_KEY ?? '';
			L.tileLayer(`https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png?key=${cartoKey}`, {
				subdomains: 'abcd',
				maxZoom: 19,
				attribution:
					'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap suradnici</a>, © <a href="https://carto.com/attributions">CARTO</a>'
			}).addTo(map);

			map.createPane('routes').style.zIndex = '420';
			map.getPane('routes')!.style.pointerEvents = 'none';
			map.createPane('arrows').style.zIndex = '430';
			map.createPane('vehicles').style.zIndex = '440';
			map.createPane('markers').style.zIndex = '450';
			map.createPane('order').style.zIndex = '460';
			for (const name of ['arrows', 'vehicles', 'order']) map.getPane(name)!.style.pointerEvents = 'none';
			routeLayer = L.layerGroup().addTo(map);
			playLayer = L.layerGroup().addTo(map);

			const border = L.geoJSON(granica, {
				interactive: false,
				style: { color: '#1d4e89', weight: 3, fillColor: '#1d4e89', fillOpacity: 0.05 }
			}).addTo(map);
			map.fitBounds(border.getBounds(), { padding: [20, 20] });

			L.circleMarker([bolnica.lat, bolnica.lon], {
				radius: 9,
				color: '#fff',
				weight: 3,
				fillColor: '#d62828',
				fillOpacity: 1,
				pane: 'markers',
				bubblingMouseEvents: false
			})
				.bindTooltip(bolnica.name, { permanent: true, direction: 'right', offset: [10, 0] })
				// Leaflet only stops click bubbling for layers that listen for clicks.
				.on('click', () => {})
				.addTo(map);

			map.on('click', (e: Leaflet.LeafletMouseEvent) => {
				const { lat, lng } = e.latlng;
				if (isInside(lat, lng, granica.geometry)) {
					const added = addPatient(lat, lng);
					if (added) selectFromMap(added.id);
					else showMessage(PATIENT_CAP_TEXT);
				} else {
					showMessage('Pacijenta možete dodati samo unutar označenog područja.');
				}
			});
			resizeObserver = new ResizeObserver(() => map?.invalidateSize());
			resizeObserver.observe(container);
			ready = true;
		})();

		return () => {
			cancelled = true;
			resizeObserver?.disconnect();
			clearTimeout(messageTimer);
			markers.clear();
			routeLayer = undefined;
			playLayer = undefined;
			playMarkers = new Map();
			attributionControl = undefined;
			hasOrsAttribution = false;
			map?.remove();
			map = undefined;
			ready = false;
		};
	});
</script>

<div class="wrap">
	<div class="map" bind:this={container}></div>
	{#if message}
		<div class="message" role="status">{message}</div>
	{/if}
</div>

<style>
	.wrap {
		position: relative;
		width: 100%;
		height: 100%;
	}
	.message {
		position: absolute;
		top: 1rem;
		left: 50%;
		transform: translateX(-50%);
		z-index: 1000;
		padding: 0.6rem 1rem;
		background: #fff;
		border: 1px solid #ccc;
		border-radius: 6px;
		box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
		font-size: 0.9rem;
		max-width: calc(100% - 2rem);
		box-sizing: border-box;
	}
	.map {
		width: 100%;
		height: 100%;
	}
	:global(.route-arrow-wrap),
	:global(.vehicle-badge-wrap),
	:global(.order-badge-wrap) {
		background: none;
		border: 0;
	}
	:global(.vehicle-badge) {
		box-sizing: border-box;
		display: flex;
		align-items: center;
		justify-content: center;
		width: 26px;
		height: 26px;
		background: #fff;
		border: 2px solid;
		border-radius: 50%;
		box-shadow: 0 1px 3px rgba(0, 0, 0, 0.35);
	}
	:global(.order-badge) {
		box-sizing: border-box;
		display: flex;
		align-items: center;
		justify-content: center;
		width: 16px;
		height: 16px;
		border: 1px solid #fff;
		border-radius: 3px;
		color: #fff;
		font: 700 11px system-ui, sans-serif;
	}
	:global(.patient-badge-wrap) {
		background: none;
		border: 0;
		display: flex;
		align-items: center;
		justify-content: center;
	}
	:global(.patient-badge) {
		box-sizing: border-box;
		display: flex;
		align-items: center;
		justify-content: center;
		width: 22px;
		height: 22px;
		border: 2px solid #fff;
		border-radius: 50%;
		box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.3);
		color: #111;
		font: 700 11px system-ui, sans-serif;
	}
	:global(.leaflet-vehicles-pane.playing .vehicle-badge-wrap:not(.moving)) {
		display: none;
	}
	:global(.patient-badge.in-vehicle) {
		background: #fff !important;
		border-color: var(--c);
	}
	:global(.patient-badge.arrived) {
		opacity: 0.35;
		transform: scale(0.7);
	}
	:global(.patient-badge.selected) {
		width: 28px;
		height: 28px;
		border: 3px solid #1d4e89;
		font-size: 12px;
	}
</style>
