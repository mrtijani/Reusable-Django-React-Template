import { defineConfig } from 'vitest/config'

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
