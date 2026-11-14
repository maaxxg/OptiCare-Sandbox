import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

export default defineConfig({
	server: {
		// shared data lives in ../data (repo root)
		fs: { allow: ['..'] },
		// the backend runs on :8000; /api/solve -> /solve
		proxy: {
			'/api': { target: 'http://localhost:8000', rewrite: (path) => path.replace(/^\/api/, '') }
		}
	},
	plugins: [
		sveltekit({
			compilerOptions: {
				// Force runes mode for the project, except for libraries. Can be removed in svelte 6.
				runes: ({ filename }) =>
					filename.split(/[/\\]/).includes('node_modules') ? undefined : true
			},

			adapter: adapter()
		})
	]
});
