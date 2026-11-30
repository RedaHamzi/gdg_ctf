import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Panel is served from the origin root. API calls are proxied to Flask so the
// browser sees a single same-origin app in development.
export default defineConfig({
  base: '/',
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: false,
      },
    },
  },
  preview: {
    port: 4173,
    strictPort: true,
  },
})
