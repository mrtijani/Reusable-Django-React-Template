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
      // root two levels up) and inside the container (bind-mounted at /design).
      DESIGN_TOKENS_DIR: process.env.DESIGN_TOKENS_DIR ?? '',
      // Overrides the test's computed repo root inside the container, where
      // /app is only the frontend build context and cannot see the website
      // copy the test also compares against. See compose.yaml's `.:/repo:ro`
      // mount on the frontend service.
      REPO_ROOT_DIR: process.env.REPO_ROOT_DIR ?? '',
    },
  },
})
