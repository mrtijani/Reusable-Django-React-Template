import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    // Docker bind mounts on Windows do not deliver inotify events reliably.
    // Polling costs CPU but is the difference between HMR working and not.
    watch: { usePolling: true, interval: 300 },
  },
  appType: 'spa',
})
