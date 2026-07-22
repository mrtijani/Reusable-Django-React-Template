import { defineConfig } from 'vitest/config'

export default defineConfig({
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test-setup.ts'],
    // Playwright specs live in e2e/ and are run by a different runner.
    exclude: ['**/node_modules/**', 'e2e/**'],
  },
})
