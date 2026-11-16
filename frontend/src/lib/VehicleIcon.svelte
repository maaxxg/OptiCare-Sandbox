<script lang="ts">
	import { vehicleIconSvg, type VehicleIconType } from './vehicleIcon';

	let { type, size = 16 }: { type: VehicleIconType; size?: number } = $props();
</script>

<span class="vehicle-icon" style:width="{size}px" style:height="{size}px">{@html vehicleIconSvg(type, size)}</span>

<style>
	.vehicle-icon {
		display: inline-flex;
		flex: none;
		color: inherit;
	}
</style>
