import { defineConfig } from 'astro/config'

export default defineConfig({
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
