<script lang="ts">
	import Map from '#lib/Map.svelte';
	import logo from '#lib/assets/OptiCare_Full.svg';
	import PlanPanel from '#lib/PlanPanel.svelte';
</script>

<div class="layout">
	<aside class="panel">
		<img class="logo" src={logo} alt="OptiCare" />
		<h1>AI planiranje prijevoza pacijenata</h1>
		<PlanPanel />
	</aside>
	<main class="map-area">
		<Map />
	</main>
</div>

<style>
	:global(html, body) {
		margin: 0;
		height: 100%;
		font-family: system-ui, sans-serif;
	}
	.layout {
		display: flex;
		height: 100vh;
	}
	.panel {
		flex: 0 0 340px;
		padding: 1rem 1.25rem;
		box-sizing: border-box;
		background: #fff;
		border-right: 1px solid #ddd;
		overflow-y: auto;
	}
	.logo {
		display: block;
		width: 100%;
		height: auto;
		margin-bottom: 0.5rem;
	}
	h1 {
		margin: 0;
		font-size: 1.1rem;
	}
	.map-area {
		flex: 1;
		min-width: 0;
	}
</style>
