import { defineConfig } from 'vite'

// The browser calls /api/search; Vite passes it to the Python API as /search.
export default defineConfig({
  build: { rolldownOptions: { input: ['index.html', 'usage.html'] } },
  server: {
    proxy: {
      '/api': { target: 'http://localhost:8000', rewrite: (path) => path.replace(/^\/api/, '') },
    },
  },
})
