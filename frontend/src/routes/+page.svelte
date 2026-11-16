<script lang="ts">
	import Map from '#lib/Map.svelte';
	import logo from '#lib/assets/OptiCare_Full.svg';
	import PlanPanel from '#lib/PlanPanel.svelte';
	import { introText } from '#lib/texts.ts';
</script>

<div class="layout">
	<aside class="panel">
		<img class="logo" src={logo} alt="OptiCare" />
		<h1>AI planiranje prijevoza pacijenata</h1>
		<p class="intro">{introText}</p>
		<PlanPanel />
	</aside>
	<main class="map-area">
		<Map />
	</main>
</div>

<style>
	:global(:focus-visible) {
		outline: 2px solid #1d4e89;
		outline-offset: 2px;
	}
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
		width: 200px;
		max-width: 100%;
		height: auto;
		margin-bottom: 0.5rem;
	}
	h1 {
		margin: 0;
		font-size: 1.1rem;
	}
	.intro {
		margin: 0.4rem 0 0;
		font-size: 0.9rem;
		color: #333;
	}
	.map-area {
		flex: 1;
		min-width: 0;
	}
	@media (max-width: 760px) {
		.layout {
			flex-direction: column;
			height: auto;
		}
		.map-area {
			order: -1;
			flex: none;
			height: 55vh;
			min-height: 300px;
		}
		.panel {
			flex: none;
			overflow-y: visible;
			border-right: 0;
		}
	}
</style>
