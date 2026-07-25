import { defineConfig } from 'astro/config'

export default defineConfig({
  site: process.env.PUBLIC_SITE_URL ?? 'http://localhost:4321',
  server: {
    host: '0.0.0.0',
    port: 4321,
  },
  vite: {
    server: {
      // Docker bind mounts on Windows do not deliver inotify events reliably.
      watch: { usePolling: true, interval: 300 },
    },
  },
})
