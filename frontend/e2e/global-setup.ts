import { execFileSync } from 'node:child_process'

/**
 * Resets the backend's rate-limit state before the e2e run.
 *
 * Registration is deliberately throttled (`register_ip: 10/hour` — a real
 * security control that stays in production; see `backend/config/settings/base.py`).
 * The suite legitimately registers ~10 users in one pass, and the mobile project
 * doubles the register-heavy flows, so the shared per-IP budget is right at its
 * limit. Any registrations from an earlier run in the same hour then tip a fresh
 * run over the edge, and later register→done-state assertions fail non-
 * deterministically ("Check your email" heading never appears because the POST
 * was throttled).
 *
 * The fix is test isolation, not weakening the throttle: clear the Redis-backed
 * throttle cache once before the suite so every run starts with a full budget.
 * This runs on the host (like the rest of the e2e) and reaches the backend the
 * same way the developer does — through the running Compose stack.
 */
export default function globalSetup(): void {
  try {
    execFileSync(
      'docker',
      [
        'compose',
        'exec',
        '-T',
        'backend',
        'python',
        'manage.py',
        'shell',
        '-c',
        'from django.core.cache import cache; cache.clear()',
      ],
      { stdio: 'pipe', timeout: 60_000 },
    )
  } catch (error) {
    // Non-fatal: if the stack isn't reachable this way (e.g. a non-Compose
    // environment), fall through. The run may hit the throttle, but that is a
    // clearer failure than a silently skipped setup.
    console.warn(
      '[global-setup] could not clear the backend rate-limit cache; ' +
        'register-heavy specs may hit the register_ip throttle if the ' +
        "hour's budget was already spent.\n" +
        String(error),
    )
  }
}
