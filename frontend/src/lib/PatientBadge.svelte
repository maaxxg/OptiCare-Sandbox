<script lang="ts">
	let { id, color, selected = false }: { id: number; color: string; selected?: boolean } = $props();
</script>

<span class="badge" class:selected style:background={color} aria-hidden="true">{id}</span>

<style>
	.badge {
		flex: none;
		box-sizing: border-box;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		min-width: 1.4rem;
		height: 1.4rem;
		padding: 0 0.2rem;
		border: 2px solid #fff;
		border-radius: 999px;
		box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.25);
		color: #111;
		font-size: 0.75rem;
		font-weight: 700;
		line-height: 1;
	}
	.selected {
		border-color: #1d4e89;
	}
</style>
