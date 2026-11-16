/*
 * Vehicle icons: 24x24 viewBox, stroke-based, drawn in the style of Lucide (https://lucide.dev).
 * The `car` and `ambulance` shapes are adapted from Lucide icons.
 * Lucide is licensed under the ISC License:
 * Copyright (c) for portions of Lucide are held by Cole Bemis 2013-2022 as part of Feather (MIT).
 * All other copyright (c) for Lucide are held by Lucide Contributors 2022.
 * Permission to use, copy, modify, and/or distribute this software for any purpose with or without
 * fee is hereby granted, provided that the above copyright notice and this permission notice appear
 * in all copies. THE SOFTWARE IS PROVIDED "AS IS" WITHOUT WARRANTY OF ANY KIND.
 */

export type VehicleIconType = 'kombi' | 'kombi_wc' | 'sanitet' | 'car';

const VAN_BODY =
	'<path d="M2 17V7a1 1 0 0 1 1-1h11a1 1 0 0 1 .8.4L19 11l2.2.9a1 1 0 0 1 .8 1V17h-2"/>' +
	'<path d="M9 17h6"/><circle cx="7" cy="17" r="2"/><circle cx="17" cy="17" r="2"/>';

export const ICON_PATHS: Record<VehicleIconType, string> = {
	kombi: VAN_BODY + '<path d="M2 10.5h12"/>',
	kombi_wc:
		VAN_BODY +
		'<circle cx="7.5" cy="8.6" r="0.6"/><path d="M7.5 10v2.4h2.6"/><path d="M6.3 11.6a2.1 2.1 0 1 0 3.2 2.3"/>',
	sanitet:
		'<path d="M10 10H6"/><path d="M8 8v4"/><path d="M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2"/>' +
		'<path d="M19 18h2a1 1 0 0 0 1-1v-3.28a1 1 0 0 0-.684-.948l-1.923-.641a1 1 0 0 1-.578-.502l-1.539-3.076A1 1 0 0 0 16.382 8H14"/>' +
		'<path d="M9 18h6"/><circle cx="17" cy="18" r="2"/><circle cx="7" cy="18" r="2"/>',
	car:
		'<path d="M19 17h2c.6 0 1-.4 1-1v-3c0-.9-.7-1.7-1.5-1.9C18.7 10.6 16 10 16 10s-1.3-1.4-2.2-2.3c-.5-.4-1.1-.7-1.8-.7H5c-.6 0-1.1.4-1.4.9l-1.4 2.9A3.7 3.7 0 0 0 2 12v4c0 .6.4 1 1 1h2"/>' +
		'<circle cx="7" cy="17" r="2"/><path d="M9 17h6"/><circle cx="17" cy="17" r="2"/>'
};

/** Same SVG as VehicleIcon.svelte, as a string (for Leaflet divIcons). Colour comes from `currentColor`. */
export function vehicleIconSvg(type: VehicleIconType, size = 16): string {
	return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON_PATHS[type]}</svg>`;
}

/** Icon type for a route: patient-drivers use their own car, fleet vehicles use their catalogue type. */
export function routeIconType(
	route: { vehicle: number; driver_patient_id?: number | null },
	vehicles: { type: string }[] | undefined
): VehicleIconType {
	if (route.driver_patient_id != null) return 'car';
	const t = vehicles?.[route.vehicle - 1]?.type;
	return t === 'kombi_wc' || t === 'sanitet' ? t : 'kombi';
}
