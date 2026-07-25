import { defineConfig } from 'vitest/config'

// Node 22+'s experimental global localStorage/sessionStorage getters shadow
// jsdom's own window.localStorage in the test workers, leaving it undefined.
// Set before any worker spawns so forked/threaded workers inherit it.
process.env.NODE_OPTIONS = `${process.env.NODE_OPTIONS ?? ''} --no-experimental-webstorage`.trim()

export default defineConfig({
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test-setup.ts'],
    // Playwright specs live in e2e/ and are run by a different runner.
    exclude: ['**/node_modules/**', 'e2e/**'],
    env: {
      // Lets token-drift.test.ts locate the canonical file both on the host (repo
      // root one level up) and inside the container (bind-mounted at /design).
      DESIGN_TOKENS_DIR: process.env.DESIGN_TOKENS_DIR ?? '',
    },
  },
})
