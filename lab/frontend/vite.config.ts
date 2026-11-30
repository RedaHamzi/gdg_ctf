import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The lab is served under /lab by Caddy. The API base is /lab/api so the
// browser stays same-origin; Vite forwards it to the lab Flask process.
export default defineConfig({
  base: '/lab/',
  plugins: [react()],
  server: {
    port: 5174,
    strictPort: true,
    proxy: {
      '/lab/api': {
        target: 'http://127.0.0.1:5001',
        changeOrigin: false,
      },
      // Uploaded avatars are served by Flask, not by Vite's SPA fallback.
      '/lab/uploads': {
        target: 'http://127.0.0.1:5001',
        changeOrigin: false,
      },
    },
  },
  preview: {
    port: 4174,
    strictPort: true,
  },
})
