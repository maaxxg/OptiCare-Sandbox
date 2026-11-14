<script lang="ts">
	import { onMount, mount, unmount } from 'svelte';
	import type * as Leaflet from 'leaflet';
	import 'leaflet/dist/leaflet.css';
	import { granica, bolnica } from './data';
	import { isInside } from './geo';
	import { patients, ui, addPatient, MOBILITY } from './patients.svelte';
	import { plan, vehicleColor } from './plan.svelte';
	import { PATIENT_CAP_TEXT } from './texts';
	import PatientCard from './PatientCard.svelte';

	let container: HTMLDivElement;
	let L: typeof Leaflet | undefined;
	let map: Leaflet.Map | undefined;
	let ready = $state(false);
	let message = $state('');
	let messageTimer: ReturnType<typeof setTimeout> | undefined;
	const markers = new Map<number, Leaflet.CircleMarker>();
	let routeLayer: Leaflet.LayerGroup | undefined;

	function showMessage(text: string) {
		message = text;
		clearTimeout(messageTimer);
		messageTimer = setTimeout(() => (message = ''), 4000);
	}

	function createMarker(id: number, lat: number, lon: number) {
		const marker = L!
			.circleMarker([lat, lon], {
				radius: 8,
				color: '#fff',
				weight: 2,
				fillOpacity: 1,
				pane: 'markers',
				bubblingMouseEvents: false
			})
			.addTo(map!);
		const el = document.createElement('div');
		let card: ReturnType<typeof mount> | undefined;
		marker.bindPopup(el, { closeButton: true, minWidth: 190, maxWidth: 260 });
		marker.on('popupopen', (e) => {
			const close = e.popup.getElement()?.querySelector('.leaflet-popup-close-button');
			close?.setAttribute('aria-label', 'Zatvori');
			close?.setAttribute('title', 'Zatvori');
			card = mount(PatientCard, { target: el, props: { id } });
			// Leaflet sized the popup before the card existed; measure again.
			e.popup.update();
		});
		marker.on('popupclose', () => {
			if (card) unmount(card);
			card = undefined;
			if (ui.selectedId === id) ui.selectedId = null;
		});
		markers.set(id, marker);
	}

	// Keep markers in sync with the patient state.
	$effect(() => {
		if (!ready) return;
		const ids = new Set<number>();
		for (const p of patients) {
			ids.add(p.id);
			if (!markers.has(p.id)) createMarker(p.id, p.lat, p.lon);
			markers.get(p.id)!.setStyle({ fillColor: MOBILITY[p.mobility].color });
		}
		for (const [id, marker] of markers) {
			if (!ids.has(id)) {
				marker.remove();
				markers.delete(id);
			}
		}
		const sel = ui.selectedId;
		if (sel !== null) {
			const m = markers.get(sel);
			if (m && !m.isPopupOpen()) m.openPopup();
		}
	});

	// Draw one polyline per route; cleared whenever the plan is not `done`.
	$effect(() => {
		if (!ready || !L || !routeLayer) return;
		routeLayer.clearLayers();
		if (plan.status !== 'done' || !plan.result) return;
		for (const r of plan.result.routes) {
			L.polyline(
				r.stops.map((s) => [s.lat, s.lon] as [number, number]),
				{
					color: vehicleColor(r.vehicle),
					weight: 4,
					opacity: 0.85,
					interactive: false,
					pane: 'routes'
				}
			).addTo(routeLayer);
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

			L.control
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
			map.createPane('markers').style.zIndex = '450';
			routeLayer = L.layerGroup().addTo(map);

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

			// Leaflet closes an open card on preclick; that click must not also add a patient.
			let popupJustClosed = false;
			map.on('popupclose', () => {
				popupJustClosed = true;
				setTimeout(() => (popupJustClosed = false), 0);
			});
			map.on('click', (e: Leaflet.LeafletMouseEvent) => {
				if (popupJustClosed) return;
				const { lat, lng } = e.latlng;
				if (isInside(lat, lng, granica.geometry)) {
					const added = addPatient(lat, lng);
					if (added) ui.selectedId = added.id;
					else showMessage(PATIENT_CAP_TEXT);
				} else {
					showMessage('Pacijenta možete dodati samo unutar označenog područja.');
				}
			});
			ready = true;
		})();

		return () => {
			cancelled = true;
			clearTimeout(messageTimer);
			markers.clear();
			routeLayer = undefined;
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
	}
	.map {
		width: 100%;
		height: 100%;
	}
</style>
