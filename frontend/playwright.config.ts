import { defineConfig, devices } from '@playwright/test'

// Runs against the already-running Compose stack rather than starting its own
// server — the point of this test is to prove the real wiring works.
const BASE_URL = process.env.PLAYWRIGHT_BASE_URL ?? 'http://localhost:5173'

export default defineConfig({
  testDir: './e2e',
  // Clears the backend rate-limit cache once before the suite so a fresh run
  // starts with the full register throttle budget (see global-setup.ts).
  globalSetup: './e2e/global-setup.ts',
  timeout: 30_000,
  expect: { timeout: 10_000 },
  reporter: 'list',
  use: {
    baseURL: BASE_URL,
  },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
    {
      name: 'mobile',
      // 375x667 — the narrowest viewport still in meaningful use. If it works
      // here it works on everything wider. Layered on Desktop Chrome (not
      // devices['iPhone SE']) because that preset selects the WebKit engine,
      // and only Chromium is installed in this environment (see the
      // `chromium` project above) — the point of this project is the
      // viewport, not the rendering engine.
      //
      // Deliberately NOT setting isMobile/hasTouch: Chromium's mobile
      // emulation applies its own ideal-viewport/auto-zoom calculation when
      // `isMobile` is combined with a non-mobile ("Desktop Chrome") user
      // agent, which desynchronises window.innerWidth from
      // document.documentElement.clientWidth (observed ~425 vs 375 here) —
      // fixed-position elements (e.g. Modal's backdrop) then size themselves
      // against the wrong one and genuinely render wider than the viewport.
      // That is a Chromium emulation artifact, not a product bug: a plain
      // viewport override reproduces the narrow layout without it.
      use: {
        ...devices['Desktop Chrome'],
        viewport: { width: 375, height: 667 },
      },
    },
  ],
})
