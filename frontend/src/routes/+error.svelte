<script lang="ts">
	import { errorPageText } from '#lib/texts.ts';
</script>

<main>
	<h1>{errorPageText.heading}</h1>
	<p>{errorPageText.body}</p>
</main>

<style>
	main {
		max-width: 28rem;
		margin: 4rem auto;
		padding: 0 1rem;
		font-family: system-ui, sans-serif;
	}
</style>
