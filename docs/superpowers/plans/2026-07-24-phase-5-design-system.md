# Phase 5 — Design System & UI Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a lightweight, token-driven design system with light/dark themes, apply it to
every screen built in Phases 1–4, and grow the Astro site into a standard SaaS marketing site —
such that editing one file, `design/tokens.css`, rebrands both applications.

**Architecture:** `design/tokens.css` is the single canonical source of CSS custom properties in
two layers: **primitive** tokens (raw palette, scales) and **semantic** tokens (`--surface-page`,
`--text-primary`, `--accent`). Components reference semantic tokens only, never primitives and
never literals — that one rule makes dark mode a remapping with zero component changes and makes
rebranding a one-file edit. Because `compose.yaml` gives each app its own Docker build context,
the canonical file is synced by script into committed, generated per-app copies, with a drift
gate. React primitives live in `frontend/src/design/` as CSS Modules; the Astro site gets a small
parallel set of `.astro` primitives sharing the same tokens.

**Tech Stack:** Plain CSS + CSS Modules (no CSS framework, no new runtime dependency), React 19 +
TypeScript 6, Vite 8, vitest 4 + Testing Library, Astro 7 with content collections + `@astrojs/rss`,
Playwright 1.61.

## Global Constraints

Copied verbatim from `CLAUDE.md`, `AGENTS.md`, and the spec. **Every task's requirements
implicitly include this section.**

- **Semantic tokens only.** Components reference semantic tokens (`--surface-raised`), never
  primitive tokens (`--color-gray-100`) and never literal colours/sizes. Only
  `design/tokens.css` may contain literal colour and scale values.
- **`design/tokens.css` is the only file edited by hand.** `frontend/src/styles/tokens.generated.css`
  and `website/src/styles/tokens.generated.css` are written by `scripts/sync-tokens.*` and
  committed; never hand-edit them.
- **Mobile-first and non-negotiable.** Base styles target small screens; `min-width` media
  queries add complexity upward. Touch targets ≥ 44px. No page may scroll horizontally at
  375px wide — this is gated.
- **Never remove or rename an existing `data-testid`.** The Playwright and vitest suites select
  on them. Restyling changes markup; the test hooks must survive. Add new ones freely.
- **Never weaken existing accessibility wiring.** `role="alert"`, `role="status"`, `htmlFor`/`id`
  pairing, `aria-describedby`, and `autoComplete` values already present must be preserved or
  moved into the primitive that now owns them.
- **This phase touches no backend code.** Its entire footprint is `design/`, `frontend/`,
  `website/`, `scripts/`, `compose.yaml` (mounts only), and docs. Any task that seems to need a
  Django change means the plan is wrong — stop and flag it.
- **No new runtime dependencies in `frontend/`.** The only permitted new dependency in the whole
  phase is `@astrojs/rss` in `website/`.
- **Version pins are deliberate** (`AGENTS.md` § Version pins): TypeScript stays `^6.0.2` in both
  apps; do not bump.
- **No environment-varying value is hardcoded.** Read from env, document in `.env.example`, and
  confirm it reaches the service that reads it.
- **Every change ships tests**, and `scripts/test.sh` must pass in full before a task is done.
- **Conventional Commits** (`feat:`, `fix:`, `test:`, `chore:`, `docs:`, `refactor:`), frequent
  commits, each leaving the suite green. Branch: `feat/phase-5-design-system`, cut from `main`
  **after Phase 4 is merged**. No direct commits to `main`.

## Prerequisite

**Phase 4 must be merged to `main` before Task 1 begins.** Tasks 17 and 22 restyle the
notification bell (`frontend/src/notifications/NotificationBell.tsx`) and preferences page
(`frontend/src/pages/notifications/PreferencesPage.tsx`), which Phase 4 creates. Starting early
means restyling those screens twice.

## File Structure

**New — the token source and its generated copies**

| File | Responsibility |
|---|---|
| `design/tokens.css` | The single canonical token file. Primitive layer, semantic layer, light + dark theme blocks. The one file a new project edits. |
| `design/README.md` | Points at `docs/design-system.md`; warns that the generated copies are not hand-editable. |
| `scripts/sync-tokens.sh` / `scripts/sync-tokens.ps1` | Write the two generated copies with a `GENERATED` header. |
| `frontend/src/styles/tokens.generated.css` | Committed copy, imported by the frontend. |
| `website/src/styles/tokens.generated.css` | Committed copy, imported by the website. |

**New — frontend global styles and theme**

| File | Responsibility |
|---|---|
| `frontend/src/styles/reset.css` | Minimal, opinion-free reset: box-sizing, margin zeroing, media defaults, `:focus-visible` baseline. |
| `frontend/src/styles/global.css` | Imports reset + tokens; sets body typography, surface colours, `.prose`-free base element styling. |
| `frontend/src/theme/ThemeProvider.tsx` | Owns `'light' | 'dark' | 'system'`, writes `data-theme` on `<html>`, persists to `localStorage`. |
| `frontend/src/theme/theme-init.ts` | The inlined pre-paint snippet, exported as a string so `index.html` and tests share one source. |
| `frontend/src/theme/ThemeToggle.tsx` | The user-facing control. |

**New — React primitives (`frontend/src/design/`)**

Each is a folder containing `X.tsx`, `X.module.css`, `X.test.tsx`:
`Button`, `Input`, `Textarea`, `Select`, `Checkbox`, `Radio`, `Field`, `Card`, `Alert`, `Badge`,
`Table`, `Spinner`, `Skeleton`, `EmptyState`, `Modal`, `DropdownMenu`, `Tabs`, `Toast`,
`Pagination`, `Tooltip`, `AppShell`. Plus:

| File | Responsibility |
|---|---|
| `frontend/src/design/index.ts` | Barrel export — the only import path pages use. |
| `frontend/src/design/useFocusTrap.ts` | Shared focus-trap hook used by `Modal` and the `AppShell` drawer. |
| `frontend/src/design/useRovingFocus.ts` | Shared arrow-key roving-tabindex hook used by `DropdownMenu` and `Tabs`. |
| `frontend/src/pages/design/DesignShowcase.tsx` | Dev-only `/design` kitchen sink. |

**New — website**

| File | Responsibility |
|---|---|
| `website/src/styles/global.css` | Imports the generated tokens; base element and `.prose` styling for Markdown. |
| `website/src/components/{Button,Card,Badge,Container,Section,SiteHeader,SiteFooter,ThemeToggle}.astro` | Marketing primitives and chrome. |
| `website/src/content.config.ts` | `blog` and `resources` collection schemas. |
| `website/src/content/blog/*.md`, `website/src/content/resources/*.md` | Placeholder entries. |
| `website/src/pages/{features,about,contact,faq,privacy,terms,404}.astro` | Standard SaaS pages. |
| `website/src/pages/blog/{index,[slug]}.astro`, `website/src/pages/resources/{index,[slug]}.astro` | Collection routes. |
| `website/src/pages/rss.xml.ts` | Feed. |

**New — gates**

| File | Responsibility |
|---|---|
| `frontend/src/design/tests/no-hardcoded-values.test.ts` | Gate 2 + its deliberate-violation companion. |
| `frontend/src/design/tests/no-primitive-drift.test.ts` | Gate 3 + its deliberate-violation companion. |
| `frontend/e2e/mobile-overflow.ts` | The shared `expectNoHorizontalOverflow` helper. |

**Modified**

`compose.yaml` (bind-mount `design/` read-only into both node services so a dev edit is visible
without a rebuild), `frontend/index.html`, `frontend/src/main.tsx`, `frontend/src/App.tsx`,
`frontend/playwright.config.ts`, `frontend/vitest.config.ts`, `website/src/layouts/Base.astro`,
`website/src/pages/{index,pricing,login,register}.astro`, `website/package.json`,
`website/astro.config.mjs`, `scripts/test.sh`, `scripts/test.ps1`, every file under
`frontend/src/pages/`, `frontend/src/notifications/`, `CLAUDE.md`, `AGENTS.md`,
`sprint_status.md`, `sprint_history.md`, `docs/design-system.md`.

---

## Task 1: The token file, the sync script, and the drift gate

The foundation everything else consumes. Nothing renders yet — this task's deliverable is that
the canonical file exists, syncs deterministically, and the build fails if the copies drift.

**Files:**
- Create: `design/tokens.css`
- Create: `design/README.md`
- Create: `scripts/sync-tokens.sh`
- Create: `scripts/sync-tokens.ps1`
- Create: `frontend/src/styles/tokens.generated.css` (generated, committed)
- Create: `website/src/styles/tokens.generated.css` (generated, committed)
- Create: `frontend/src/design/tests/token-drift.test.ts`
- Modify: `scripts/test.sh`, `scripts/test.ps1`
- Modify: `compose.yaml`

**Interfaces:**
- Consumes: nothing.
- Produces: the semantic token names every later task uses — `--surface-page`, `--surface-raised`,
  `--surface-sunken`, `--surface-overlay`, `--surface-hover`, `--text-primary`, `--text-muted`,
  `--text-inverse`, `--text-on-accent`, `--border-default`, `--border-strong`, `--accent`,
  `--accent-hover`, `--accent-subtle`, `--danger`, `--danger-subtle`, `--success`,
  `--success-subtle`, `--warning`, `--warning-subtle`, `--focus-ring`, `--shadow-sm`,
  `--shadow-md`, `--shadow-lg`; the scales `--space-0…16`, `--font-size-xs…3xl`,
  `--font-weight-{normal,medium,semibold}`, `--line-height-{tight,normal,relaxed}`,
  `--radius-{sm,md,lg,full}`, `--duration-{fast,normal}`, `--ease-out`; and the breakpoints
  `--bp-sm: 640px`, `--bp-md: 768px`, `--bp-lg: 1024px`.
- Produces: `scripts/sync-tokens.sh` / `.ps1`, runnable from the repo root with no arguments.

- [ ] **Step 1: Create the branch**

```bash
git checkout main
git pull
git checkout -b feat/phase-5-design-system
```

- [ ] **Step 2: Write `design/tokens.css`**

Note `--bp-*` are declared for documentation and JS consumption only. CSS `@media` cannot use
`var()`, so media queries hardcode the same three numbers; the drift gate's allowlist accounts
for that (Task 3).

```css
/*
 * design/tokens.css — the single canonical design token source.
 *
 * THIS IS THE FILE YOU EDIT TO REBRAND A PROJECT. Change the accent ramp, the
 * font stacks, the radius scale, and both applications follow. After editing,
 * run scripts/sync-tokens.sh (or .ps1) and commit the regenerated copies.
 *
 * Two layers, and the distinction matters:
 *
 *   PRIMITIVE tokens are raw material — palette ramps and scales. They carry no
 *   meaning. Components must NEVER reference them.
 *
 *   SEMANTIC tokens name a ROLE — "the page surface", "muted text". Components
 *   reference these and only these. That is what makes a theme a remapping of
 *   this file rather than an edit to every component, and it is enforced by
 *   frontend/src/design/tests/no-hardcoded-values.test.ts.
 */

:root {
  /* ---------------------------------------------------------------- *
   * PRIMITIVE — palette                                              *
   * ---------------------------------------------------------------- */
  --color-gray-0: #ffffff;
  --color-gray-50: #f8fafc;
  --color-gray-100: #f1f5f9;
  --color-gray-200: #e2e8f0;
  --color-gray-300: #cbd5e1;
  --color-gray-400: #94a3b8;
  --color-gray-500: #64748b;
  --color-gray-600: #475569;
  --color-gray-700: #334155;
  --color-gray-800: #1e293b;
  --color-gray-900: #0f172a;
  --color-gray-950: #020617;

  /* The one accent. Rebranding usually means replacing this ramp alone. */
  --color-accent-50: #eff6ff;
  --color-accent-100: #dbeafe;
  --color-accent-200: #bfdbfe;
  --color-accent-400: #60a5fa;
  --color-accent-500: #3b82f6;
  --color-accent-600: #2563eb;
  --color-accent-700: #1d4ed8;
  --color-accent-900: #1e3a8a;

  --color-red-50: #fef2f2;
  --color-red-500: #ef4444;
  --color-red-600: #dc2626;
  --color-red-700: #b91c1c;
  --color-red-950: #450a0a;

  --color-green-50: #f0fdf4;
  --color-green-600: #16a34a;
  --color-green-700: #15803d;
  --color-green-950: #052e16;

  --color-amber-50: #fffbeb;
  --color-amber-600: #d97706;
  --color-amber-700: #b45309;
  --color-amber-950: #451a03;

  /* ---------------------------------------------------------------- *
   * PRIMITIVE — typography, space, shape, motion                     *
   * ---------------------------------------------------------------- */
  --font-family-sans:
    system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, 'Noto Sans', sans-serif;
  --font-family-mono: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace;

  --font-size-xs: 0.75rem;
  --font-size-sm: 0.875rem;
  --font-size-md: 1rem;
  --font-size-lg: 1.125rem;
  --font-size-xl: 1.375rem;
  --font-size-2xl: 1.75rem;
  --font-size-3xl: 2.25rem;

  --font-weight-normal: 400;
  --font-weight-medium: 500;
  --font-weight-semibold: 600;

  --line-height-tight: 1.2;
  --line-height-normal: 1.5;
  --line-height-relaxed: 1.7;

  --space-0: 0;
  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-3: 0.75rem;
  --space-4: 1rem;
  --space-5: 1.25rem;
  --space-6: 1.5rem;
  --space-8: 2rem;
  --space-10: 2.5rem;
  --space-12: 3rem;
  --space-16: 4rem;

  --radius-sm: 0.25rem;
  --radius-md: 0.5rem;
  --radius-lg: 0.75rem;
  --radius-full: 9999px;

  --duration-fast: 120ms;
  --duration-normal: 200ms;
  --ease-out: cubic-bezier(0.16, 1, 0.3, 1);

  /* Minimum comfortable touch target. Referenced by every interactive
     primitive; do not shrink below 44px without re-reading the spec. */
  --tap-target-min: 2.75rem;

  /* Breakpoints. Documentation and JS consumption only — CSS @media cannot
     read var(), so media queries repeat these three numbers literally. */
  --bp-sm: 640px;
  --bp-md: 768px;
  --bp-lg: 1024px;

  --layout-content-max: 72rem;
  --layout-prose-max: 42rem;
  --layout-sidebar-width: 15rem;

  /* ---------------------------------------------------------------- *
   * SEMANTIC — light theme. Components reference ONLY these.         *
   * ---------------------------------------------------------------- */
  --surface-page: var(--color-gray-50);
  --surface-raised: var(--color-gray-0);
  --surface-sunken: var(--color-gray-100);
  --surface-overlay: var(--color-gray-0);
  --surface-hover: var(--color-gray-100);
  --surface-backdrop: rgb(2 6 23 / 45%);

  --text-primary: var(--color-gray-900);
  --text-muted: var(--color-gray-500);
  --text-inverse: var(--color-gray-0);
  --text-on-accent: var(--color-gray-0);

  --border-default: var(--color-gray-200);
  --border-strong: var(--color-gray-300);

  --accent: var(--color-accent-600);
  --accent-hover: var(--color-accent-700);
  --accent-subtle: var(--color-accent-50);
  --accent-text: var(--color-accent-700);

  --danger: var(--color-red-600);
  --danger-hover: var(--color-red-700);
  --danger-subtle: var(--color-red-50);
  --danger-text: var(--color-red-700);

  --success: var(--color-green-600);
  --success-subtle: var(--color-green-50);
  --success-text: var(--color-green-700);

  --warning: var(--color-amber-600);
  --warning-subtle: var(--color-amber-50);
  --warning-text: var(--color-amber-700);

  --focus-ring: var(--color-accent-500);

  --shadow-sm: 0 1px 2px rgb(2 6 23 / 6%);
  --shadow-md: 0 2px 8px rgb(2 6 23 / 8%);
  --shadow-lg: 0 12px 32px rgb(2 6 23 / 14%);

  color-scheme: light;
}

/*
 * SEMANTIC — dark theme.
 *
 * Only the semantic block is redeclared. No primitive changes, no component
 * changes. If adding a dark override requires touching a component, that
 * component is referencing something it should not be.
 */
@media (prefers-color-scheme: dark) {
  :root:not([data-theme='light']) {
    --surface-page: var(--color-gray-950);
    --surface-raised: var(--color-gray-900);
    --surface-sunken: var(--color-gray-800);
    --surface-overlay: var(--color-gray-800);
    --surface-hover: var(--color-gray-800);
    --surface-backdrop: rgb(2 6 23 / 70%);

    --text-primary: var(--color-gray-100);
    --text-muted: var(--color-gray-400);
    --text-inverse: var(--color-gray-900);
    --text-on-accent: var(--color-gray-0);

    --border-default: var(--color-gray-700);
    --border-strong: var(--color-gray-600);

    --accent: var(--color-accent-500);
    --accent-hover: var(--color-accent-400);
    --accent-subtle: var(--color-accent-900);
    --accent-text: var(--color-accent-200);

    --danger: var(--color-red-500);
    --danger-hover: var(--color-red-600);
    --danger-subtle: var(--color-red-950);
    --danger-text: var(--color-red-500);

    --success: var(--color-green-600);
    --success-subtle: var(--color-green-950);
    --success-text: var(--color-green-600);

    --warning: var(--color-amber-600);
    --warning-subtle: var(--color-amber-950);
    --warning-text: var(--color-amber-600);

    --focus-ring: var(--color-accent-400);

    --shadow-sm: 0 1px 2px rgb(0 0 0 / 40%);
    --shadow-md: 0 2px 8px rgb(0 0 0 / 50%);
    --shadow-lg: 0 12px 32px rgb(0 0 0 / 60%);

    color-scheme: dark;
  }
}

/* Explicit user choice wins over the media query, in both directions. */
:root[data-theme='dark'] {
  --surface-page: var(--color-gray-950);
  --surface-raised: var(--color-gray-900);
  --surface-sunken: var(--color-gray-800);
  --surface-overlay: var(--color-gray-800);
  --surface-hover: var(--color-gray-800);
  --surface-backdrop: rgb(2 6 23 / 70%);

  --text-primary: var(--color-gray-100);
  --text-muted: var(--color-gray-400);
  --text-inverse: var(--color-gray-900);
  --text-on-accent: var(--color-gray-0);

  --border-default: var(--color-gray-700);
  --border-strong: var(--color-gray-600);

  --accent: var(--color-accent-500);
  --accent-hover: var(--color-accent-400);
  --accent-subtle: var(--color-accent-900);
  --accent-text: var(--color-accent-200);

  --danger: var(--color-red-500);
  --danger-hover: var(--color-red-600);
  --danger-subtle: var(--color-red-950);
  --danger-text: var(--color-red-500);

  --success: var(--color-green-600);
  --success-subtle: var(--color-green-950);
  --success-text: var(--color-green-600);

  --warning: var(--color-amber-600);
  --warning-subtle: var(--color-amber-950);
  --warning-text: var(--color-amber-600);

  --focus-ring: var(--color-accent-400);

  --shadow-sm: 0 1px 2px rgb(0 0 0 / 40%);
  --shadow-md: 0 2px 8px rgb(0 0 0 / 50%);
  --shadow-lg: 0 12px 32px rgb(0 0 0 / 60%);

  color-scheme: dark;
}
```

- [ ] **Step 3: Write `design/README.md`**

```markdown
# Design tokens

`tokens.css` is the **single canonical source** of design tokens for both the React
application and the Astro website. It is the one file you edit to rebrand a project.

After editing it, run from the repository root:

```bash
bash scripts/sync-tokens.sh          # or: powershell -File scripts/sync-tokens.ps1
```

That writes `frontend/src/styles/tokens.generated.css` and
`website/src/styles/tokens.generated.css`. **Both generated files are committed** — the
per-app Docker build contexts (`compose.yaml`) cannot reach outside their own directory, so
each app needs its own in-context copy. Never edit a generated file by hand; the build gate
regenerates and fails on any drift.

Full documentation, including the rebranding walkthrough and measured contrast ratios, is in
[`docs/design-system.md`](../docs/design-system.md).
```

- [ ] **Step 4: Write `scripts/sync-tokens.sh`**

```bash
#!/usr/bin/env bash
# Copy design/tokens.css into each app's build context.
#
# The canonical file lives at the repository root, which is outside both Docker
# build contexts (compose.yaml sets context: ./frontend and context: ./website),
# so neither Dockerfile can COPY it. The generated copies are committed for that
# reason. scripts/test.sh regenerates and diffs them, so they cannot drift.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source_file="$root/design/tokens.css"

header='/* GENERATED FILE — DO NOT EDIT.
 * Source: design/tokens.css
 * Regenerate: bash scripts/sync-tokens.sh   (or: powershell -File scripts/sync-tokens.ps1)
 */
'

write_copy() {
  local target="$1"
  mkdir -p "$(dirname "$target")"
  printf '%s' "$header" > "$target"
  cat "$source_file" >> "$target"
  echo "wrote $target"
}

write_copy "$root/frontend/src/styles/tokens.generated.css"
write_copy "$root/website/src/styles/tokens.generated.css"
```

Make it executable:

```bash
chmod +x scripts/sync-tokens.sh
```

- [ ] **Step 5: Write `scripts/sync-tokens.ps1`**

The header string and line endings must match the bash script byte for byte, or the drift gate
will fail depending on which script was last run. `-NoNewline` plus explicit `"`n"` joins keep
both on LF.

```powershell
# Copy design/tokens.css into each app's build context. See scripts/sync-tokens.sh
# for why the copies exist and are committed.
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$sourceFile = Join-Path $root 'design/tokens.css'

$headerLines = @(
  '/* GENERATED FILE — DO NOT EDIT.',
  ' * Source: design/tokens.css',
  ' * Regenerate: bash scripts/sync-tokens.sh   (or: powershell -File scripts/sync-tokens.ps1)',
  ' */',
  ''
)
$header = ($headerLines -join "`n")

# Read as raw text and normalise to LF so the two scripts agree byte for byte.
$body = (Get-Content -Raw -Path $sourceFile) -replace "`r`n", "`n"

foreach ($relative in @('frontend/src/styles/tokens.generated.css', 'website/src/styles/tokens.generated.css')) {
  $target = Join-Path $root $relative
  $dir = Split-Path -Parent $target
  if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
  $content = $header + $body
  [System.IO.File]::WriteAllText($target, $content, (New-Object System.Text.UTF8Encoding($false)))
  Write-Host "wrote $target"
}
```

- [ ] **Step 6: Ensure the generated files keep LF endings under git**

Add to `.gitattributes` at the repository root (create it if absent):

```gitattributes
*.generated.css text eol=lf
design/tokens.css text eol=lf
scripts/sync-tokens.sh text eol=lf
```

- [ ] **Step 7: Run the sync script and inspect the output**

```bash
bash scripts/sync-tokens.sh
head -5 frontend/src/styles/tokens.generated.css
```

Expected: `wrote .../frontend/src/styles/tokens.generated.css` and
`wrote .../website/src/styles/tokens.generated.css`, and the head shows the
`GENERATED FILE — DO NOT EDIT.` banner.

- [ ] **Step 8: Verify both scripts produce identical bytes**

```bash
sha256sum frontend/src/styles/tokens.generated.css
powershell -File scripts/sync-tokens.ps1
sha256sum frontend/src/styles/tokens.generated.css
```

Expected: the two hashes match. If they differ, the PowerShell script is emitting CRLF or a BOM
— fix it before continuing, because the drift gate would then fail for whichever developer ran
the other script.

- [ ] **Step 9: Write the failing drift test**

Create `frontend/src/design/tests/token-drift.test.ts`. It re-implements the sync in TypeScript
rather than shelling out, so it runs identically inside the frontend container on both hosts.

```ts
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import { describe, expect, it } from 'vitest'

// vitest runs with the frontend/ directory as root; the repo root is two up.
const repoRoot = resolve(__dirname, '../../../..')

const HEADER = [
  '/* GENERATED FILE — DO NOT EDIT.',
  ' * Source: design/tokens.css',
  ' * Regenerate: bash scripts/sync-tokens.sh   (or: powershell -File scripts/sync-tokens.ps1)',
  ' */',
  '',
].join('\n')

function readLf(path: string): string {
  return readFileSync(path, 'utf8').replace(/\r\n/g, '\n')
}

describe('design token copies', () => {
  const canonical = readLf(resolve(repoRoot, 'design/tokens.css'))

  it.each([
    ['frontend', 'frontend/src/styles/tokens.generated.css'],
    ['website', 'website/src/styles/tokens.generated.css'],
  ])('%s copy matches design/tokens.css', (_app, relative) => {
    const actual = readLf(resolve(repoRoot, relative))
    expect(actual).toBe(HEADER + canonical)
  })

  it('the canonical file is the only one without the generated banner', () => {
    expect(canonical.startsWith('/* GENERATED FILE')).toBe(false)
  })
})
```

- [ ] **Step 10: Run the drift test — it must pass now, and fail when tampered with**

```bash
docker compose exec frontend pnpm vitest run src/design/tests/token-drift.test.ts
```

Expected: 3 passed.

Now prove the gate actually gates:

```bash
printf '\n/* tampered */\n' >> frontend/src/styles/tokens.generated.css
docker compose exec frontend pnpm vitest run src/design/tests/token-drift.test.ts
```

Expected: FAIL on `frontend copy matches design/tokens.css`. Restore it:

```bash
bash scripts/sync-tokens.sh
```

- [ ] **Step 11: Bind-mount `design/` into both node services**

So that editing `design/tokens.css` during development is visible to the running containers
without a rebuild, and so the drift test can read the canonical file from inside the frontend
container. In `compose.yaml`, add to the `frontend` service's `volumes:` list (alongside the
existing `./frontend:/app` mount) and to the `website` service's:

```yaml
      # The canonical token source lives outside this service's build context.
      # Mounted read-only so the drift test can compare against it and so a local
      # edit to design/tokens.css is picked up without a rebuild. The committed
      # generated copy is what the IMAGE build uses; this mount is dev-only.
      - ./design:/design:ro
```

Because vitest resolves `repoRoot` as two levels above `frontend/src`, and the container mounts
the app at `/app`, add a vitest alias so the test finds the mount. In `frontend/vitest.config.ts`,
inside `defineConfig({ test: { ... } })`, set:

```ts
    env: {
      // Lets token-drift.test.ts locate the canonical file both on the host (repo
      // root two levels up) and inside the container (bind-mounted at /design).
      DESIGN_TOKENS_DIR: process.env.DESIGN_TOKENS_DIR ?? '',
    },
```

and change the test's `repoRoot`/canonical resolution to prefer the env var:

```ts
const tokensDir = process.env.DESIGN_TOKENS_DIR || resolve(repoRoot, 'design')
const canonical = readLf(resolve(tokensDir, 'tokens.css'))
```

Set `DESIGN_TOKENS_DIR: /design` on the `frontend` service's `environment:` in `compose.yaml`,
and document it in `.env.example` under a new `# --- Design system ---` heading:

```dotenv
# --- Design system ---
# Where the frontend container finds the canonical token source (bind-mounted in
# compose.yaml). Only the token-drift test reads it; unset on the host, where the
# test falls back to the repository-relative path.
DESIGN_TOKENS_DIR=/design
```

- [ ] **Step 12: Confirm the variable actually reaches the container**

```bash
docker compose up -d --force-recreate frontend
docker compose exec -T frontend printenv | grep DESIGN_TOKENS_DIR
docker compose exec -T frontend ls /design
```

Expected: `DESIGN_TOKENS_DIR=/design`, and `tokens.css  README.md`. Documenting a variable is
not the same as delivering it — this step is the delivery check `AGENTS.md` requires.

- [ ] **Step 13: Wire the sync check into the gate scripts**

In `scripts/test.sh`, immediately before the frontend section, add:

```bash
echo "==> design tokens: sync check"
bash scripts/sync-tokens.sh > /dev/null
if ! git diff --quiet -- frontend/src/styles/tokens.generated.css website/src/styles/tokens.generated.css; then
  echo "ERROR: generated token copies are stale. Run scripts/sync-tokens.sh and commit the result." >&2
  git --no-pager diff --stat -- frontend/src/styles/tokens.generated.css website/src/styles/tokens.generated.css >&2
  exit 1
fi
```

In `scripts/test.ps1`, at the equivalent point:

```powershell
Write-Host '==> design tokens: sync check'
powershell -File scripts/sync-tokens.ps1 | Out-Null
git diff --quiet -- frontend/src/styles/tokens.generated.css website/src/styles/tokens.generated.css
if ($LASTEXITCODE -ne 0) {
  Write-Error 'Generated token copies are stale. Run scripts/sync-tokens.ps1 and commit the result.'
  git --no-pager diff --stat -- frontend/src/styles/tokens.generated.css website/src/styles/tokens.generated.css
  exit 1
}
```

- [ ] **Step 14: Run the full gate**

```bash
docker compose up -d
bash scripts/test.sh
```

Expected: `All checks passed.`

- [ ] **Step 15: Commit**

```bash
git add design .gitattributes scripts/sync-tokens.sh scripts/sync-tokens.ps1 \
  scripts/test.sh scripts/test.ps1 compose.yaml .env.example \
  frontend/src/styles/tokens.generated.css website/src/styles/tokens.generated.css \
  frontend/src/design/tests/token-drift.test.ts frontend/vitest.config.ts
git commit -m "feat: add the canonical design token source with a sync script and drift gate"
```

---

## Task 2: Global styles, the theme provider, and no-flash theme init

**Files:**
- Create: `frontend/src/styles/reset.css`
- Create: `frontend/src/styles/global.css`
- Create: `frontend/src/theme/theme-init.ts`
- Create: `frontend/src/theme/ThemeProvider.tsx`
- Create: `frontend/src/theme/ThemeProvider.test.tsx`
- Create: `frontend/src/theme/ThemeToggle.tsx`
- Create: `frontend/src/theme/ThemeToggle.test.tsx`
- Modify: `frontend/index.html`, `frontend/src/main.tsx`

**Interfaces:**
- Consumes: the semantic tokens from Task 1.
- Produces: `ThemeProvider` (a React component wrapping the app), `useTheme(): { theme: Theme;
  resolved: 'light' | 'dark'; setTheme(next: Theme): void }` where
  `type Theme = 'light' | 'dark' | 'system'`, `ThemeToggle` (a zero-prop component), and the
  exported constants `THEME_STORAGE_KEY = 'app-theme'` and `THEME_INIT_SCRIPT: string`.

- [ ] **Step 1: Write `frontend/src/styles/reset.css`**

```css
/* Minimal reset. Opinions belong in global.css and the primitives, not here. */
*,
*::before,
*::after {
  box-sizing: border-box;
}

* {
  margin: 0;
}

html {
  -webkit-text-size-adjust: 100%;
}

body {
  min-height: 100dvh;
  -webkit-font-smoothing: antialiased;
}

img,
picture,
video,
canvas,
svg {
  display: block;
  max-width: 100%;
}

input,
button,
textarea,
select {
  font: inherit;
  color: inherit;
}

p,
h1,
h2,
h3,
h4,
h5,
h6 {
  overflow-wrap: break-word;
}

/* Focus is never removed, only restyled. Every interactive primitive relies on
   this baseline and may tighten the offset, never disable the ring. */
:focus-visible {
  outline: 2px solid var(--focus-ring);
  outline-offset: 2px;
}

@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
```

- [ ] **Step 2: Write `frontend/src/styles/global.css`**

```css
@import './tokens.generated.css';
@import './reset.css';

body {
  background-color: var(--surface-page);
  color: var(--text-primary);
  font-family: var(--font-family-sans);
  font-size: var(--font-size-md);
  line-height: var(--line-height-normal);
}

h1 {
  font-size: var(--font-size-2xl);
  font-weight: var(--font-weight-semibold);
  line-height: var(--line-height-tight);
}

h2 {
  font-size: var(--font-size-xl);
  font-weight: var(--font-weight-semibold);
  line-height: var(--line-height-tight);
}

h3 {
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-semibold);
}

a {
  color: var(--accent-text);
  text-decoration-thickness: 1px;
  text-underline-offset: 2px;
}

a:hover {
  color: var(--accent-hover);
}

code,
pre {
  font-family: var(--font-family-mono);
  font-size: var(--font-size-sm);
}

/* Visually hidden but available to assistive technology. Used by primitives for
   labels that are obvious sighted but not programmatically. */
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
  border: 0;
}
```

- [ ] **Step 3: Write `frontend/src/theme/theme-init.ts`**

The snippet must run before first paint, so it is inlined into `index.html`. Exporting it as a
string keeps `index.html` and the test in sync from one source.

```ts
export const THEME_STORAGE_KEY = 'app-theme'

export type Theme = 'light' | 'dark' | 'system'

/**
 * Inlined into index.html and executed BEFORE the first paint, so the page never
 * flashes the wrong theme while the React bundle loads. Deliberately dependency-
 * free and defensive: a blocked or absent localStorage must not break the page.
 */
export const THEME_INIT_SCRIPT = `(function () {
  try {
    var stored = window.localStorage.getItem('${THEME_STORAGE_KEY}');
    if (stored === 'light' || stored === 'dark') {
      document.documentElement.setAttribute('data-theme', stored);
    }
  } catch (e) {
    /* localStorage unavailable (private mode, blocked cookies): fall back to
       the prefers-color-scheme media query already in tokens.css. */
  }
})();`

export function readStoredTheme(): Theme {
  try {
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY)
    return stored === 'light' || stored === 'dark' ? stored : 'system'
  } catch {
    return 'system'
  }
}

export function persistTheme(theme: Theme): void {
  try {
    if (theme === 'system') {
      window.localStorage.removeItem(THEME_STORAGE_KEY)
    } else {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme)
    }
  } catch {
    /* Non-fatal: the choice simply will not survive a reload. */
  }
}
```

- [ ] **Step 4: Write the failing ThemeProvider test**

```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'

import { ThemeProvider, useTheme } from './ThemeProvider'
import { THEME_STORAGE_KEY } from './theme-init'

function Probe() {
  const { theme, resolved, setTheme } = useTheme()
  return (
    <div>
      <span data-testid="theme">{theme}</span>
      <span data-testid="resolved">{resolved}</span>
      <button type="button" onClick={() => setTheme('dark')}>
        dark
      </button>
      <button type="button" onClick={() => setTheme('system')}>
        system
      </button>
    </div>
  )
}

describe('ThemeProvider', () => {
  beforeEach(() => {
    window.localStorage.clear()
    document.documentElement.removeAttribute('data-theme')
  })

  it('defaults to system when nothing is stored', () => {
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    )
    expect(screen.getByTestId('theme')).toHaveTextContent('system')
    expect(document.documentElement.hasAttribute('data-theme')).toBe(false)
  })

  it('writes data-theme on the html element and persists the choice', async () => {
    const user = userEvent.setup()
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    )
    await user.click(screen.getByRole('button', { name: 'dark' }))

    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark')
    expect(screen.getByTestId('resolved')).toHaveTextContent('dark')
  })

  it('returning to system clears both the attribute and storage', async () => {
    const user = userEvent.setup()
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    )
    await user.click(screen.getByRole('button', { name: 'dark' }))
    await user.click(screen.getByRole('button', { name: 'system' }))

    expect(document.documentElement.hasAttribute('data-theme')).toBe(false)
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBeNull()
  })

  it('hydrates from a previously stored choice', () => {
    window.localStorage.setItem(THEME_STORAGE_KEY, 'light')
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    )
    expect(screen.getByTestId('theme')).toHaveTextContent('light')
    expect(document.documentElement.getAttribute('data-theme')).toBe('light')
  })
})
```

- [ ] **Step 5: Run it to confirm it fails**

```bash
docker compose exec frontend pnpm vitest run src/theme/ThemeProvider.test.tsx
```

Expected: FAIL — `Failed to resolve import "./ThemeProvider"`.

- [ ] **Step 6: Write `frontend/src/theme/ThemeProvider.tsx`**

```tsx
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'

import { persistTheme, readStoredTheme, type Theme } from './theme-init'

interface ThemeContextValue {
  theme: Theme
  /** What the user actually sees, once 'system' is resolved against the OS. */
  resolved: 'light' | 'dark'
  setTheme: (next: Theme) => void
}

const ThemeContext = createContext<ThemeContextValue | null>(null)

function prefersDark(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-color-scheme: dark)').matches
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setThemeState] = useState<Theme>(() => readStoredTheme())
  const [systemDark, setSystemDark] = useState<boolean>(() => prefersDark())

  // The OS preference can change while the page is open; 'system' must follow it.
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return
    const query = window.matchMedia('(prefers-color-scheme: dark)')
    const onChange = (event: MediaQueryListEvent) => setSystemDark(event.matches)
    query.addEventListener('change', onChange)
    return () => query.removeEventListener('change', onChange)
  }, [])

  // The attribute is the single switch tokens.css reads. Absent means "follow
  // the media query", which is exactly what 'system' should do.
  useEffect(() => {
    const root = document.documentElement
    if (theme === 'system') {
      root.removeAttribute('data-theme')
    } else {
      root.setAttribute('data-theme', theme)
    }
  }, [theme])

  const setTheme = useCallback((next: Theme) => {
    persistTheme(next)
    setThemeState(next)
  }, [])

  const value = useMemo<ThemeContextValue>(
    () => ({
      theme,
      resolved: theme === 'system' ? (systemDark ? 'dark' : 'light') : theme,
      setTheme,
    }),
    [theme, systemDark, setTheme],
  )

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}

export function useTheme(): ThemeContextValue {
  const value = useContext(ThemeContext)
  if (value === null) {
    throw new Error('useTheme must be used inside a ThemeProvider')
  }
  return value
}
```

- [ ] **Step 7: Run the test to verify it passes**

```bash
docker compose exec frontend pnpm vitest run src/theme/ThemeProvider.test.tsx
```

Expected: 4 passed.

- [ ] **Step 8: Write `frontend/src/theme/ThemeToggle.tsx` and its test**

`ThemeToggle.tsx`:

```tsx
import { useTheme } from './ThemeProvider'
import styles from './ThemeToggle.module.css'

const NEXT: Record<'light' | 'dark', 'light' | 'dark'> = { light: 'dark', dark: 'light' }

/**
 * A two-state toggle rather than a three-way picker: 'system' is the default a
 * user never has to choose, and the first click simply means "not this one".
 */
export function ThemeToggle() {
  const { resolved, setTheme } = useTheme()
  const next = NEXT[resolved]

  return (
    <button
      type="button"
      className={styles.toggle}
      data-testid="theme-toggle"
      aria-label={`Switch to ${next} theme`}
      onClick={() => setTheme(next)}
    >
      <span aria-hidden="true">{resolved === 'dark' ? '☀' : '☾'}</span>
    </button>
  )
}
```

`ThemeToggle.module.css`:

```css
.toggle {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: var(--tap-target-min);
  min-height: var(--tap-target-min);
  padding: var(--space-2);
  color: var(--text-muted);
  background: none;
  border: 1px solid transparent;
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: background-color var(--duration-fast) var(--ease-out);
}

.toggle:hover {
  color: var(--text-primary);
  background-color: var(--surface-hover);
}
```

`ThemeToggle.test.tsx`:

```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'

import { ThemeProvider } from './ThemeProvider'
import { ThemeToggle } from './ThemeToggle'

describe('ThemeToggle', () => {
  beforeEach(() => {
    window.localStorage.clear()
    document.documentElement.removeAttribute('data-theme')
  })

  it('announces the theme it will switch to, not the current one', () => {
    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>,
    )
    expect(screen.getByRole('button', { name: 'Switch to dark theme' })).toBeInTheDocument()
  })

  it('toggles the document theme and relabels itself', async () => {
    const user = userEvent.setup()
    render(
      <ThemeProvider>
        <ThemeToggle />
      </ThemeProvider>,
    )
    await user.click(screen.getByTestId('theme-toggle'))

    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')
    expect(screen.getByRole('button', { name: 'Switch to light theme' })).toBeInTheDocument()
  })
})
```

- [ ] **Step 9: Run the toggle test**

```bash
docker compose exec frontend pnpm vitest run src/theme/ThemeToggle.test.tsx
```

Expected: 2 passed.

- [ ] **Step 10: Inline the pre-paint script and import the global stylesheet**

`frontend/index.html` — add the script as the last element in `<head>`. It is written literally
here rather than imported, because it must run before any module loads; `theme-init.ts` keeps
the canonical copy and Step 11 asserts they agree.

```html
    <title>Application</title>
    <script>
      (function () {
        try {
          var stored = window.localStorage.getItem('app-theme');
          if (stored === 'light' || stored === 'dark') {
            document.documentElement.setAttribute('data-theme', stored);
          }
        } catch (e) {
          /* localStorage unavailable (private mode, blocked cookies): fall back to
             the prefers-color-scheme media query already in tokens.css. */
        }
      })();
    </script>
  </head>
```

`frontend/src/main.tsx` — import the stylesheet and wrap the app:

```tsx
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import App from './App'
import './styles/global.css'
import { ThemeProvider } from './theme/ThemeProvider'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ThemeProvider>
      <App />
    </ThemeProvider>
  </StrictMode>,
)
```

- [ ] **Step 11: Add the test that index.html and theme-init.ts cannot drift**

Append to `frontend/src/theme/ThemeProvider.test.tsx`:

```tsx
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

it('index.html inlines the same logic as THEME_INIT_SCRIPT', async () => {
  const { THEME_INIT_SCRIPT } = await import('./theme-init')
  const html = readFileSync(resolve(__dirname, '../../index.html'), 'utf8')

  // Compare with whitespace collapsed: index.html is indented for readability.
  const normalise = (s: string) => s.replace(/\s+/g, ' ').trim()
  expect(normalise(html)).toContain(normalise(THEME_INIT_SCRIPT))
})
```

- [ ] **Step 12: Run the full frontend suite**

```bash
docker compose exec frontend pnpm test
docker compose exec frontend pnpm typecheck
```

Expected: all pass. If the drift assertion fails, reconcile `index.html` against
`THEME_INIT_SCRIPT` — the exported string is the source of truth.

- [ ] **Step 13: Commit**

```bash
git add frontend/src/styles frontend/src/theme frontend/index.html frontend/src/main.tsx
git commit -m "feat: add global styles and a no-flash light/dark theme provider"
```

---

## Task 3: The no-hardcoded-design-values gate

Gate 2 of four. Written before the primitives exist so that every primitive is authored under
it, rather than retrofitted. Ships with a deliberate-violation companion, matching the pattern
`backend/tests/test_architecture.py` established: a green suite must be evidence the check ran.

**Files:**
- Create: `frontend/src/design/tests/no-hardcoded-values.test.ts`
- Modify: `scripts/test.sh`, `scripts/test.ps1` (nothing new to add — it runs under `pnpm test`;
  confirm only)

**Interfaces:**
- Consumes: `design/tokens.css` from Task 1.
- Produces: `scanForHardcodedValues(files: string[]): Violation[]` where
  `interface Violation { file: string; line: number; text: string; rule: string }` — exported so
  the companion test can plant a violation without touching the filesystem.

- [ ] **Step 1: Write the failing test**

```ts
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import fg from 'fast-glob'
import { describe, expect, it } from 'vitest'

import { scanForHardcodedValues, type Violation } from './no-hardcoded-values'

const frontendRoot = resolve(__dirname, '../..')
const websiteRoot = resolve(__dirname, '../../../../website/src')

/*
 * Only design/tokens.css and its generated copies may contain literal colours
 * and scale values. Everywhere else must go through a semantic token, because
 * that is the entire mechanism by which editing one file rebrands the product.
 */
const EXEMPT = [
  '**/tokens.generated.css',
  '**/*.test.ts',
  '**/*.test.tsx',
  '**/node_modules/**',
  '**/dist/**',
]

describe('no hardcoded design values', () => {
  it('finds none in the frontend', async () => {
    const files = await fg(['**/*.css', '**/*.tsx', '**/*.ts'], {
      cwd: frontendRoot,
      absolute: true,
      ignore: EXEMPT,
    })
    expect(scanForHardcodedValues(files)).toEqual<Violation[]>([])
  })

  it('finds none in the website', async () => {
    const files = await fg(['**/*.css', '**/*.astro'], {
      cwd: websiteRoot,
      absolute: true,
      ignore: EXEMPT,
    })
    expect(scanForHardcodedValues(files)).toEqual<Violation[]>([])
  })

  // The companion. Without this, a scanner that silently matched nothing would
  // pass forever and we would never know the gate had stopped working.
  it('DELIBERATE VIOLATION: the scanner actually catches each rule', () => {
    const planted = resolve(__dirname, 'fixtures/violation.css')
    const violations = scanForHardcodedValues([planted])
    const rules = violations.map((v) => v.rule).sort()

    expect(rules).toEqual(['hex-colour', 'named-scale-literal', 'rgb-colour'])
  })

  it('DELIBERATE VIOLATION: a clean fixture produces nothing', () => {
    const clean = resolve(__dirname, 'fixtures/clean.css')
    expect(scanForHardcodedValues([clean])).toEqual([])
  })
})
```

- [ ] **Step 2: Write the two fixtures**

`frontend/src/design/tests/fixtures/violation.css` — every rule, one line each:

```css
.a {
  color: #ff0000;
}
.b {
  background: rgb(255 0 0);
}
.c {
  font-size: 14px;
}
```

`frontend/src/design/tests/fixtures/clean.css`:

```css
.a {
  color: var(--text-primary);
  background: var(--surface-raised);
  font-size: var(--font-size-sm);
  /* Structural pixel values are fine — they are not design decisions. */
  border-width: 1px;
  padding: var(--space-2);
}
```

- [ ] **Step 3: Run it to confirm it fails**

```bash
docker compose exec frontend pnpm vitest run src/design/tests/no-hardcoded-values.test.ts
```

Expected: FAIL — `Failed to resolve import "./no-hardcoded-values"`.

- [ ] **Step 4: Add the `fast-glob` dev dependency**

```bash
docker compose exec frontend pnpm add -D fast-glob
```

Then rebuild so the container's `node_modules` volume is not stale:

```bash
docker compose build frontend && docker compose up -d frontend --force-recreate -V
```

- [ ] **Step 5: Write `frontend/src/design/tests/no-hardcoded-values.ts`**

```ts
import { readFileSync } from 'node:fs'

export interface Violation {
  file: string
  line: number
  text: string
  rule: string
}

/*
 * Three rules, each targeting a value that IS a design decision:
 *
 *   hex-colour / rgb-colour — any literal colour.
 *   named-scale-literal     — a px/rem value on a property that has a scale
 *                             token (font-size, padding, margin, gap, radius).
 *
 * Deliberately NOT flagged: structural pixel values (border-width: 1px,
 * outline-offset, transform translations, media-query widths). Those are not
 * design tokens and flagging them would produce noise the team learns to ignore
 * — which is how a gate dies.
 */
const HEX = /#[0-9a-fA-F]{3,8}\b/
const RGB = /\b(?:rgba?|hsla?)\s*\(/
const SCALE = /\b(font-size|padding|padding-\w+|margin|margin-\w+|gap|row-gap|column-gap|border-radius)\s*:\s*[^;]*?\d+(?:\.\d+)?(px|rem|em)/

/** Lines carrying this marker are exempt; the reason must follow it. */
const ALLOW = /design-token-exempt:/

/** Media queries must repeat breakpoint numbers — CSS @media cannot read var(). */
const MEDIA = /^\s*@(media|container)\b/

export function scanForHardcodedValues(files: string[]): Violation[] {
  const violations: Violation[] = []

  for (const file of files) {
    const lines = readFileSync(file, 'utf8').split('\n')
    lines.forEach((text, index) => {
      if (ALLOW.test(text) || MEDIA.test(text)) return

      const line = index + 1
      if (HEX.test(text)) violations.push({ file, line, text: text.trim(), rule: 'hex-colour' })
      if (RGB.test(text)) violations.push({ file, line, text: text.trim(), rule: 'rgb-colour' })
      if (SCALE.test(text)) {
        violations.push({ file, line, text: text.trim(), rule: 'named-scale-literal' })
      }
    })
  }

  return violations
}
```

- [ ] **Step 6: Run the test to verify it passes**

```bash
docker compose exec frontend pnpm vitest run src/design/tests/no-hardcoded-values.test.ts
```

Expected: 4 passed. If the first two fail, the scanner has found real violations in existing
code — fix them by moving the value into `design/tokens.css`, never by widening the allowlist.
Silencing a check is a regression, not a fix.

- [ ] **Step 7: Verify the gate would catch a real regression**

```bash
printf '.tmp { color: #123456; }\n' >> frontend/src/styles/global.css
docker compose exec frontend pnpm vitest run src/design/tests/no-hardcoded-values.test.ts
```

Expected: FAIL on `finds none in the frontend`, naming `global.css` and the line number. Revert:

```bash
git checkout frontend/src/styles/global.css
```

- [ ] **Step 8: Run the full gate and commit**

```bash
bash scripts/test.sh
git add frontend/src/design/tests frontend/package.json frontend/pnpm-lock.yaml
git commit -m "test: fail the build on hardcoded design values, with a deliberate-violation companion"
```

---

## Task 4: Button

The first primitive, and the pattern every later one follows: a `.tsx` that forwards refs and
spreads native props, a `.module.css` referencing semantic tokens only, and a `.test.tsx` that
covers variants, disabled state, and the native behaviour a hand-rolled button would lose.

**Files:**
- Create: `frontend/src/design/Button/Button.tsx`
- Create: `frontend/src/design/Button/Button.module.css`
- Create: `frontend/src/design/Button/Button.test.tsx`
- Create: `frontend/src/design/index.ts`

**Interfaces:**
- Consumes: semantic tokens (Task 1).
- Produces:
  `Button` with props `{ variant?: 'primary' | 'secondary' | 'ghost' | 'danger'; size?: 'sm' | 'md'; fullWidth?: boolean; loading?: boolean } & ButtonHTMLAttributes<HTMLButtonElement>`,
  ref-forwarded to `HTMLButtonElement`. Defaults: `variant='secondary'`, `size='md'`.
  Also produces the barrel `frontend/src/design/index.ts`, which every later task appends to.

- [ ] **Step 1: Write the failing test**

```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Button } from './Button'

describe('Button', () => {
  it('renders as a native button with type=button by default', () => {
    render(<Button>Save</Button>)
    expect(screen.getByRole('button', { name: 'Save' })).toHaveAttribute('type', 'button')
  })

  it('does not override an explicit type', () => {
    render(<Button type="submit">Save</Button>)
    expect(screen.getByRole('button', { name: 'Save' })).toHaveAttribute('type', 'submit')
  })

  it('calls onClick when clicked', async () => {
    const onClick = vi.fn()
    const user = userEvent.setup()
    render(<Button onClick={onClick}>Save</Button>)
    await user.click(screen.getByRole('button'))
    expect(onClick).toHaveBeenCalledOnce()
  })

  it('does not call onClick when disabled', async () => {
    const onClick = vi.fn()
    const user = userEvent.setup()
    render(
      <Button disabled onClick={onClick}>
        Save
      </Button>,
    )
    await user.click(screen.getByRole('button'))
    expect(onClick).not.toHaveBeenCalled()
  })

  it('while loading is disabled, keeps its label, and announces busy', () => {
    render(<Button loading>Save</Button>)
    const button = screen.getByRole('button', { name: /Save/ })
    expect(button).toBeDisabled()
    expect(button).toHaveAttribute('aria-busy', 'true')
  })

  it('forwards a ref to the underlying element', () => {
    let captured: HTMLButtonElement | null = null
    render(
      <Button
        ref={(node) => {
          captured = node
        }}
      >
        Save
      </Button>,
    )
    expect(captured).toBeInstanceOf(HTMLButtonElement)
  })
})
```

- [ ] **Step 2: Run it to confirm it fails**

Run: `docker compose exec frontend pnpm vitest run src/design/Button`
Expected: FAIL — `Failed to resolve import "./Button"`.

- [ ] **Step 3: Write `Button.module.css`**

```css
.button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
  min-height: var(--tap-target-min);
  padding: var(--space-2) var(--space-4);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-medium);
  line-height: var(--line-height-tight);
  white-space: nowrap;
  cursor: pointer;
  border: 1px solid transparent;
  border-radius: var(--radius-md);
  transition:
    background-color var(--duration-fast) var(--ease-out),
    border-color var(--duration-fast) var(--ease-out);
}

.button:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.sm {
  padding: var(--space-1) var(--space-3);
  font-size: var(--font-size-xs);
}

.fullWidth {
  width: 100%;
}

.primary {
  color: var(--text-on-accent);
  background-color: var(--accent);
}

.primary:hover:not(:disabled) {
  background-color: var(--accent-hover);
}

.secondary {
  color: var(--text-primary);
  background-color: var(--surface-raised);
  border-color: var(--border-strong);
}

.secondary:hover:not(:disabled) {
  background-color: var(--surface-hover);
}

.ghost {
  color: var(--text-muted);
  background-color: transparent;
}

.ghost:hover:not(:disabled) {
  color: var(--text-primary);
  background-color: var(--surface-hover);
}

.danger {
  color: var(--text-on-accent);
  background-color: var(--danger);
}

.danger:hover:not(:disabled) {
  background-color: var(--danger-hover);
}

.spinner {
  width: var(--font-size-sm);
  height: var(--font-size-sm);
  border: 2px solid currentcolor;
  border-top-color: transparent;
  border-radius: var(--radius-full);
  animation: spin 700ms linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
```

- [ ] **Step 4: Write `Button.tsx`**

```tsx
import { forwardRef } from 'react'
import type { ButtonHTMLAttributes } from 'react'

import styles from './Button.module.css'

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger'

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant
  size?: 'sm' | 'md'
  fullWidth?: boolean
  /** Disables the button and announces busy WITHOUT replacing the label — a
   *  button whose text vanishes mid-action loses its accessible name. */
  loading?: boolean
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = 'secondary', size = 'md', fullWidth = false, loading = false, className, children, ...rest },
  ref,
) {
  const classes = [
    styles.button,
    styles[variant],
    size === 'sm' ? styles.sm : null,
    fullWidth ? styles.fullWidth : null,
    className,
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <button
      ref={ref}
      // Defaulting to "button" is deliberate: the HTML default is "submit",
      // which silently submits the nearest form on any stray button.
      type={rest.type ?? 'button'}
      className={classes}
      aria-busy={loading || undefined}
      {...rest}
      disabled={rest.disabled === true || loading}
    >
      {loading && <span className={styles.spinner} aria-hidden="true" />}
      {children}
    </button>
  )
})
```

- [ ] **Step 5: Create the barrel `frontend/src/design/index.ts`**

```ts
export { Button } from './Button/Button'
export type { ButtonProps, ButtonVariant } from './Button/Button'
```

- [ ] **Step 6: Run the tests**

Run: `docker compose exec frontend pnpm vitest run src/design/Button`
Expected: 6 passed.

- [ ] **Step 7: Run the hardcoded-values gate against the new CSS**

Run: `docker compose exec frontend pnpm vitest run src/design/tests/no-hardcoded-values.test.ts`
Expected: 4 passed. A failure means `Button.module.css` used a literal — replace it with a token
rather than adding an exemption. Silencing the check is a regression, not a fix.

- [ ] **Step 8: Commit**

```bash
git add frontend/src/design/Button frontend/src/design/index.ts
git commit -m "feat: add the Button primitive"
```

---

## Task 5: Field and the form controls

`Field` is the important one here. It owns label association, hint text, error text, and the
`aria-describedby` / `aria-invalid` wiring, so no control reimplements it and no page forgets it.

**Files:**
- Create: `frontend/src/design/Field/Field.tsx`, `Field.module.css`, `Field.test.tsx`
- Create: `frontend/src/design/Input/Input.tsx`, `Textarea.tsx`, `Select.tsx`, `Checkbox.tsx`, `Radio.tsx`
- Create: `frontend/src/design/Input/controls.module.css`, `controls.test.tsx`
- Modify: `frontend/src/design/index.ts`

**Interfaces:**
- Consumes: semantic tokens.
- Produces:
  - `Field` — `{ id: string; label: ReactNode; hint?: ReactNode; error?: ReactNode; required?: boolean; children: (props: FieldControlProps) => ReactNode }`
    with `interface FieldControlProps { id: string; 'aria-describedby': string | undefined; 'aria-invalid': true | undefined; required: boolean | undefined }`.
  - `Input`, `Textarea`, `Select` — ref-forwarded, spreading native props; they accept a
    `FieldControlProps` spread.
  - `Checkbox`, `Radio` — `interface ChoiceProps extends InputHTMLAttributes<HTMLInputElement> { label: ReactNode }`;
    these own their own label because the control sits inline with its text.

- [ ] **Step 1: Write the failing Field test**

```tsx
import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { Input } from '../Input/Input'
import { Field } from './Field'

describe('Field', () => {
  it('associates the label with the control', () => {
    render(
      <Field id="email" label="Email">
        {(props) => <Input {...props} type="email" />}
      </Field>,
    )
    expect(screen.getByLabelText('Email')).toHaveAttribute('id', 'email')
  })

  it('describes the control with the hint', () => {
    render(
      <Field id="email" label="Email" hint="We never share it.">
        {(props) => <Input {...props} />}
      </Field>,
    )
    expect(screen.getByLabelText('Email')).toHaveAccessibleDescription('We never share it.')
  })

  it('marks the control invalid and describes it with the error', () => {
    render(
      <Field id="email" label="Email" error="That address is not valid.">
        {(props) => <Input {...props} />}
      </Field>,
    )
    const input = screen.getByLabelText('Email')
    expect(input).toHaveAttribute('aria-invalid', 'true')
    expect(input).toHaveAccessibleDescription('That address is not valid.')
  })

  it('renders the error with role=alert so it is announced', () => {
    render(
      <Field id="email" label="Email" error="Required.">
        {(props) => <Input {...props} />}
      </Field>,
    )
    expect(screen.getByRole('alert')).toHaveTextContent('Required.')
  })

  it('describes with both hint and error when both are present', () => {
    render(
      <Field id="email" label="Email" hint="Work address." error="Required.">
        {(props) => <Input {...props} />}
      </Field>,
    )
    expect(screen.getByLabelText('Email')).toHaveAccessibleDescription('Work address. Required.')
  })

  it('is not marked invalid when there is no error', () => {
    render(
      <Field id="email" label="Email">
        {(props) => <Input {...props} />}
      </Field>,
    )
    expect(screen.getByLabelText('Email')).not.toHaveAttribute('aria-invalid')
  })
})
```

- [ ] **Step 2: Run it to confirm it fails**

Run: `docker compose exec frontend pnpm vitest run src/design/Field`
Expected: FAIL — `Failed to resolve import "./Field"`.

- [ ] **Step 3: Write `Field.module.css`**

```css
.field {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}

.label {
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-medium);
  color: var(--text-primary);
}

.required {
  margin-left: var(--space-1);
  color: var(--danger);
}

.hint {
  font-size: var(--font-size-xs);
  color: var(--text-muted);
}

.error {
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-medium);
  color: var(--danger-text);
}
```

- [ ] **Step 4: Write `Field.tsx`**

```tsx
import type { ReactNode } from 'react'

import styles from './Field.module.css'

export interface FieldControlProps {
  id: string
  'aria-describedby': string | undefined
  'aria-invalid': true | undefined
  required: boolean | undefined
}

export interface FieldProps {
  id: string
  label: ReactNode
  hint?: ReactNode
  error?: ReactNode
  required?: boolean
  /** A render prop rather than cloneElement: the control receives its wiring as
   *  real, type-checked props instead of props injected behind its back. */
  children: (props: FieldControlProps) => ReactNode
}

export function Field({ id, label, hint, error, required, children }: FieldProps) {
  const hintId = hint == null ? null : `${id}-hint`
  const errorId = error == null ? null : `${id}-error`
  const describedBy = [hintId, errorId].filter(Boolean).join(' ')

  return (
    <div className={styles.field}>
      <label className={styles.label} htmlFor={id}>
        {label}
        {required === true && (
          <span className={styles.required} aria-hidden="true">
            *
          </span>
        )}
      </label>

      {children({
        id,
        'aria-describedby': describedBy === '' ? undefined : describedBy,
        'aria-invalid': error == null ? undefined : true,
        required,
      })}

      {hint != null && (
        <span className={styles.hint} id={hintId ?? undefined}>
          {hint}
        </span>
      )}
      {error != null && (
        <span className={styles.error} id={errorId ?? undefined} role="alert">
          {error}
        </span>
      )}
    </div>
  )
}
```

- [ ] **Step 5: Write `controls.module.css`**

```css
.control {
  width: 100%;
  min-height: var(--tap-target-min);
  padding: var(--space-2) var(--space-3);
  color: var(--text-primary);
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-md);
  transition: border-color var(--duration-fast) var(--ease-out);
}

.control::placeholder {
  color: var(--text-muted);
}

.control:hover:not(:disabled) {
  border-color: var(--text-muted);
}

.control[aria-invalid='true'] {
  border-color: var(--danger);
}

.control:disabled {
  cursor: not-allowed;
  background-color: var(--surface-sunken);
  opacity: 0.7;
}

.textarea {
  min-height: var(--space-16);
  resize: vertical;
}

.select {
  cursor: pointer;
}

.choice {
  display: flex;
  gap: var(--space-2);
  align-items: center;
  min-height: var(--tap-target-min);
  font-size: var(--font-size-sm);
  cursor: pointer;
}

.choiceInput {
  width: var(--space-4);
  height: var(--space-4);
  accent-color: var(--accent);
  cursor: pointer;
}
```

- [ ] **Step 6: Write the five control components**

`Input.tsx`:

```tsx
import { forwardRef } from 'react'
import type { InputHTMLAttributes } from 'react'

import styles from './controls.module.css'

export type InputProps = InputHTMLAttributes<HTMLInputElement>

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input({ className, ...rest }, ref) {
  return <input ref={ref} className={[styles.control, className].filter(Boolean).join(' ')} {...rest} />
})
```

`Textarea.tsx`:

```tsx
import { forwardRef } from 'react'
import type { TextareaHTMLAttributes } from 'react'

import styles from './controls.module.css'

export type TextareaProps = TextareaHTMLAttributes<HTMLTextAreaElement>

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(function Textarea(
  { className, ...rest },
  ref,
) {
  return (
    <textarea
      ref={ref}
      className={[styles.control, styles.textarea, className].filter(Boolean).join(' ')}
      {...rest}
    />
  )
})
```

`Select.tsx`:

```tsx
import { forwardRef } from 'react'
import type { SelectHTMLAttributes } from 'react'

import styles from './controls.module.css'

export type SelectProps = SelectHTMLAttributes<HTMLSelectElement>

export const Select = forwardRef<HTMLSelectElement, SelectProps>(function Select({ className, ...rest }, ref) {
  return (
    <select ref={ref} className={[styles.control, styles.select, className].filter(Boolean).join(' ')} {...rest} />
  )
})
```

`Checkbox.tsx`:

```tsx
import { forwardRef } from 'react'
import type { InputHTMLAttributes, ReactNode } from 'react'

import styles from './controls.module.css'

export interface ChoiceProps extends InputHTMLAttributes<HTMLInputElement> {
  label: ReactNode
}

/** Owns its own label: the control sits inline with its text, so wrapping is
 *  both the correct association and the correct click target. */
export const Checkbox = forwardRef<HTMLInputElement, ChoiceProps>(function Checkbox(
  { label, className, ...rest },
  ref,
) {
  return (
    <label className={[styles.choice, className].filter(Boolean).join(' ')}>
      <input ref={ref} type="checkbox" className={styles.choiceInput} {...rest} />
      <span>{label}</span>
    </label>
  )
})
```

`Radio.tsx`:

```tsx
import { forwardRef } from 'react'

import type { ChoiceProps } from './Checkbox'
import styles from './controls.module.css'

export const Radio = forwardRef<HTMLInputElement, ChoiceProps>(function Radio({ label, className, ...rest }, ref) {
  return (
    <label className={[styles.choice, className].filter(Boolean).join(' ')}>
      <input ref={ref} type="radio" className={styles.choiceInput} {...rest} />
      <span>{label}</span>
    </label>
  )
})
```

- [ ] **Step 7: Write `controls.test.tsx`**

```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Checkbox } from './Checkbox'
import { Input } from './Input'
import { Radio } from './Radio'
import { Select } from './Select'
import { Textarea } from './Textarea'

describe('form controls', () => {
  it('Input forwards typing to onChange', async () => {
    const onChange = vi.fn()
    const user = userEvent.setup()
    render(<Input aria-label="Name" value="" onChange={onChange} />)
    await user.type(screen.getByLabelText('Name'), 'a')
    expect(onChange).toHaveBeenCalled()
  })

  it('Textarea renders a textarea element', () => {
    render(<Textarea aria-label="Notes" />)
    expect(screen.getByLabelText('Notes').tagName).toBe('TEXTAREA')
  })

  it('Select reports the chosen value', async () => {
    const user = userEvent.setup()
    render(
      <Select aria-label="Plan" defaultValue="basic">
        <option value="basic">Basic</option>
        <option value="pro">Pro</option>
      </Select>,
    )
    await user.selectOptions(screen.getByLabelText('Plan'), 'pro')
    expect(screen.getByLabelText('Plan')).toHaveValue('pro')
  })

  it('Checkbox is labelled by its own text and toggles on click', async () => {
    const user = userEvent.setup()
    render(<Checkbox label="Email me" />)
    const box = screen.getByRole('checkbox', { name: 'Email me' })
    expect(box).not.toBeChecked()
    await user.click(box)
    expect(box).toBeChecked()
  })

  it('Radio groups by name', async () => {
    const user = userEvent.setup()
    render(
      <>
        <Radio name="interval" value="monthly" label="Monthly" />
        <Radio name="interval" value="annual" label="Annual" />
      </>,
    )
    await user.click(screen.getByRole('radio', { name: 'Annual' }))
    expect(screen.getByRole('radio', { name: 'Annual' })).toBeChecked()
    expect(screen.getByRole('radio', { name: 'Monthly' })).not.toBeChecked()
  })

  it('a disabled control cannot be typed into', async () => {
    const user = userEvent.setup()
    render(<Input aria-label="Name" disabled />)
    await user.type(screen.getByLabelText('Name'), 'abc')
    expect(screen.getByLabelText('Name')).toHaveValue('')
  })
})
```

- [ ] **Step 8: Extend the barrel**

Append to `frontend/src/design/index.ts`:

```ts
export { Field } from './Field/Field'
export type { FieldProps, FieldControlProps } from './Field/Field'
export { Input } from './Input/Input'
export type { InputProps } from './Input/Input'
export { Textarea } from './Input/Textarea'
export type { TextareaProps } from './Input/Textarea'
export { Select } from './Input/Select'
export type { SelectProps } from './Input/Select'
export { Checkbox } from './Input/Checkbox'
export type { ChoiceProps } from './Input/Checkbox'
export { Radio } from './Input/Radio'
```

- [ ] **Step 9: Run the tests**

Run: `docker compose exec frontend pnpm vitest run src/design/Field src/design/Input`
Expected: 6 + 6 = 12 passed.

- [ ] **Step 10: Commit**

```bash
git add frontend/src/design/Field frontend/src/design/Input frontend/src/design/index.ts
git commit -m "feat: add Field and the form control primitives"
```

---

## Task 6: Card, Alert, Badge, Spinner, Skeleton, EmptyState

Six presentational primitives with no interactive behaviour, grouped because none carries a test
cycle worth its own reviewer gate.

**Files:**
- Create: `frontend/src/design/Card/Card.tsx`, `Card.module.css`
- Create: `frontend/src/design/Alert/Alert.tsx`, `Alert.module.css`
- Create: `frontend/src/design/Badge/Badge.tsx`, `Badge.module.css`
- Create: `frontend/src/design/Feedback/Spinner.tsx`, `Skeleton.tsx`, `EmptyState.tsx`, `feedback.module.css`
- Create: `frontend/src/design/tests/presentational.test.tsx`
- Modify: `frontend/src/design/index.ts`

**Interfaces:**
- Consumes: `Button` (Task 4) — `Alert`'s retry and `EmptyState`'s action both render one.
- Produces:
  - `Card` — `{ title?: ReactNode; actions?: ReactNode; padded?: boolean } & HTMLAttributes<HTMLDivElement>`
  - `Alert` — `{ tone?: 'info' | 'success' | 'warning' | 'danger'; title?: ReactNode; children: ReactNode; onRetry?: () => void }`;
    `tone='danger'` renders `role="alert"`, every other tone `role="status"`
  - `Badge` — `{ tone?: 'neutral' | 'accent' | 'success' | 'warning' | 'danger'; children: ReactNode }`
  - `Spinner` — `{ label?: string }`, default `'Loading…'`
  - `Skeleton` — `{ lines?: number; width?: string }`, default `lines=3`
  - `EmptyState` — `{ title: ReactNode; description?: ReactNode; action?: { label: string; onClick: () => void } }`

- [ ] **Step 1: Write the failing test**

```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Alert } from '../Alert/Alert'
import { Badge } from '../Badge/Badge'
import { Card } from '../Card/Card'
import { EmptyState } from '../Feedback/EmptyState'
import { Skeleton } from '../Feedback/Skeleton'
import { Spinner } from '../Feedback/Spinner'

describe('presentational primitives', () => {
  it('Card renders its title as a heading and its children', () => {
    render(<Card title="Members">body</Card>)
    expect(screen.getByRole('heading', { name: 'Members' })).toBeInTheDocument()
    expect(screen.getByText('body')).toBeInTheDocument()
  })

  it('Card without a title renders no heading', () => {
    render(<Card>body</Card>)
    expect(screen.queryByRole('heading')).not.toBeInTheDocument()
  })

  it('Alert with tone=danger is an alert; other tones are status', () => {
    const { rerender } = render(<Alert tone="danger">Boom</Alert>)
    expect(screen.getByRole('alert')).toHaveTextContent('Boom')

    rerender(<Alert tone="success">Fine</Alert>)
    expect(screen.getByRole('status')).toHaveTextContent('Fine')
  })

  it('Alert renders a retry action when given one', async () => {
    const onRetry = vi.fn()
    const user = userEvent.setup()
    render(
      <Alert tone="danger" onRetry={onRetry}>
        Could not load.
      </Alert>,
    )
    await user.click(screen.getByRole('button', { name: 'Try again' }))
    expect(onRetry).toHaveBeenCalledOnce()
  })

  it('Badge renders its text', () => {
    render(<Badge tone="success">Active</Badge>)
    expect(screen.getByText('Active')).toBeInTheDocument()
  })

  it('Spinner exposes an accessible loading label', () => {
    render(<Spinner />)
    expect(screen.getByRole('status', { name: 'Loading…' })).toBeInTheDocument()
  })

  it('Skeleton is hidden from assistive technology and renders the asked-for lines', () => {
    const { container } = render(<Skeleton lines={4} />)
    expect(container.querySelectorAll('[data-skeleton-line]')).toHaveLength(4)
    expect(container.firstElementChild).toHaveAttribute('aria-hidden', 'true')
  })

  it('EmptyState renders a heading, description, and a working action', async () => {
    const onClick = vi.fn()
    const user = userEvent.setup()
    render(
      <EmptyState
        title="No members yet"
        description="Invite someone to get started."
        action={{ label: 'Invite a member', onClick }}
      />,
    )
    expect(screen.getByRole('heading', { name: 'No members yet' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Invite a member' }))
    expect(onClick).toHaveBeenCalledOnce()
  })
})
```

- [ ] **Step 2: Run it to confirm it fails**

Run: `docker compose exec frontend pnpm vitest run src/design/tests/presentational.test.tsx`
Expected: FAIL — unresolved imports.

- [ ] **Step 3: Write `Card.module.css` and `Card.tsx`**

```css
.card {
  background-color: var(--surface-raised);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
}

.padded {
  padding: var(--space-5);
}

.header {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
  align-items: center;
  justify-content: space-between;
  padding: var(--space-4) var(--space-5);
  border-bottom: 1px solid var(--border-default);
}

.title {
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-semibold);
}

.body {
  padding: var(--space-5);
}
```

```tsx
import type { HTMLAttributes, ReactNode } from 'react'

import styles from './Card.module.css'

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  title?: ReactNode
  /** Rendered at the right of the header — usually a Button. */
  actions?: ReactNode
  /** When there is no header, pad the body directly. Default true. */
  padded?: boolean
}

export function Card({ title, actions, padded = true, className, children, ...rest }: CardProps) {
  const hasHeader = title != null || actions != null
  const classes = [styles.card, !hasHeader && padded ? styles.padded : null, className].filter(Boolean).join(' ')

  return (
    <div className={classes} {...rest}>
      {hasHeader && (
        <div className={styles.header}>
          {title != null && <h2 className={styles.title}>{title}</h2>}
          {actions != null && <div>{actions}</div>}
        </div>
      )}
      {hasHeader ? <div className={styles.body}>{children}</div> : children}
    </div>
  )
}
```

- [ ] **Step 4: Write `Alert.module.css` and `Alert.tsx`**

```css
.alert {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-3) var(--space-4);
  font-size: var(--font-size-sm);
  border: 1px solid transparent;
  border-radius: var(--radius-md);
}

.title {
  font-weight: var(--font-weight-semibold);
}

.info {
  color: var(--accent-text);
  background-color: var(--accent-subtle);
  border-color: var(--accent);
}

.success {
  color: var(--success-text);
  background-color: var(--success-subtle);
  border-color: var(--success);
}

.warning {
  color: var(--warning-text);
  background-color: var(--warning-subtle);
  border-color: var(--warning);
}

.danger {
  color: var(--danger-text);
  background-color: var(--danger-subtle);
  border-color: var(--danger);
}

.actions {
  display: flex;
  gap: var(--space-2);
}
```

```tsx
import type { ReactNode } from 'react'

import { Button } from '../Button/Button'
import styles from './Alert.module.css'

export type AlertTone = 'info' | 'success' | 'warning' | 'danger'

export interface AlertProps {
  tone?: AlertTone
  title?: ReactNode
  children: ReactNode
  /** When supplied, renders the standard "Try again" affordance. An error that
   *  cannot be retried must not pretend it can. */
  onRetry?: () => void
}

export function Alert({ tone = 'info', title, children, onRetry }: AlertProps) {
  return (
    <div
      className={[styles.alert, styles[tone]].join(' ')}
      // A danger alert interrupts; everything else is polite. Using role=alert
      // for success makes screen readers shout about routine outcomes.
      role={tone === 'danger' ? 'alert' : 'status'}
    >
      {title != null && <span className={styles.title}>{title}</span>}
      <span>{children}</span>
      {onRetry !== undefined && (
        <span className={styles.actions}>
          <Button size="sm" onClick={onRetry}>
            Try again
          </Button>
        </span>
      )}
    </div>
  )
}
```

- [ ] **Step 5: Write `Badge.module.css` and `Badge.tsx`**

```css
.badge {
  display: inline-flex;
  align-items: center;
  padding: var(--space-1) var(--space-2);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-medium);
  line-height: var(--line-height-tight);
  border-radius: var(--radius-full);
}

.neutral {
  color: var(--text-muted);
  background-color: var(--surface-sunken);
}

.accent {
  color: var(--accent-text);
  background-color: var(--accent-subtle);
}

.success {
  color: var(--success-text);
  background-color: var(--success-subtle);
}

.warning {
  color: var(--warning-text);
  background-color: var(--warning-subtle);
}

.danger {
  color: var(--danger-text);
  background-color: var(--danger-subtle);
}
```

```tsx
import type { ReactNode } from 'react'

import styles from './Badge.module.css'

export type BadgeTone = 'neutral' | 'accent' | 'success' | 'warning' | 'danger'

export function Badge({ tone = 'neutral', children }: { tone?: BadgeTone; children: ReactNode }) {
  return <span className={[styles.badge, styles[tone]].join(' ')}>{children}</span>
}
```

- [ ] **Step 6: Write `feedback.module.css` and the three feedback components**

```css
.spinner {
  display: inline-block;
  width: var(--space-5);
  height: var(--space-5);
  border: 2px solid var(--border-strong);
  border-top-color: var(--accent);
  border-radius: var(--radius-full);
  animation: spin 700ms linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.skeleton {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.line {
  height: var(--space-4);
  background-color: var(--surface-sunken);
  border-radius: var(--radius-sm);
  animation: pulse 1.4s ease-in-out infinite;
}

@keyframes pulse {
  50% {
    opacity: 0.5;
  }
}

.empty {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  align-items: center;
  padding: var(--space-12) var(--space-4);
  text-align: center;
}

.emptyTitle {
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-semibold);
}

.emptyDescription {
  max-width: var(--layout-prose-max);
  font-size: var(--font-size-sm);
  color: var(--text-muted);
}
```

`Spinner.tsx`:

```tsx
import styles from './feedback.module.css'

export function Spinner({ label = 'Loading…' }: { label?: string }) {
  return <span className={styles.spinner} role="status" aria-label={label} />
}
```

`Skeleton.tsx`:

```tsx
import styles from './feedback.module.css'

/**
 * A shape-of-the-content placeholder, not a spinner. Hidden from assistive
 * technology entirely — a screen reader user gains nothing from four grey bars;
 * the surrounding region carries the busy state instead.
 */
export function Skeleton({ lines = 3, width = '100%' }: { lines?: number; width?: string }) {
  return (
    <div className={styles.skeleton} aria-hidden="true" style={{ width }}>
      {Array.from({ length: lines }, (_, index) => (
        <div key={index} className={styles.line} data-skeleton-line="" />
      ))}
    </div>
  )
}
```

`EmptyState.tsx`:

```tsx
import type { ReactNode } from 'react'

import { Button } from '../Button/Button'
import styles from './feedback.module.css'

export interface EmptyStateProps {
  title: ReactNode
  description?: ReactNode
  /** An empty state with no way out is a dead end; supply an action whenever
   *  the user can actually do something about it. */
  action?: { label: string; onClick: () => void }
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className={styles.empty}>
      <h2 className={styles.emptyTitle}>{title}</h2>
      {description != null && <p className={styles.emptyDescription}>{description}</p>}
      {action !== undefined && (
        <Button variant="primary" onClick={action.onClick}>
          {action.label}
        </Button>
      )}
    </div>
  )
}
```

- [ ] **Step 7: Extend the barrel**

```ts
export { Card } from './Card/Card'
export type { CardProps } from './Card/Card'
export { Alert } from './Alert/Alert'
export type { AlertProps, AlertTone } from './Alert/Alert'
export { Badge } from './Badge/Badge'
export type { BadgeTone } from './Badge/Badge'
export { Spinner } from './Feedback/Spinner'
export { Skeleton } from './Feedback/Skeleton'
export { EmptyState } from './Feedback/EmptyState'
export type { EmptyStateProps } from './Feedback/EmptyState'
```

- [ ] **Step 8: Run the tests**

Run: `docker compose exec frontend pnpm vitest run src/design/tests/presentational.test.tsx`
Expected: 8 passed.

- [ ] **Step 9: Commit**

```bash
git add frontend/src/design
git commit -m "feat: add Card, Alert, Badge, Spinner, Skeleton, and EmptyState primitives"
```

---

## Task 7: Table with a mobile card-stack mode, and Pagination

The Table is where "mobile-first" stops being a slogan. Below 640px each row re-renders as a
labelled card rather than scrolling horizontally — which is exactly the failure the overflow
gate in Task 23 would otherwise catch.

**Files:**
- Create: `frontend/src/design/Table/Table.tsx`, `Table.module.css`, `Table.test.tsx`
- Create: `frontend/src/design/Pagination/Pagination.tsx`, `Pagination.module.css`, `Pagination.test.tsx`
- Modify: `frontend/src/design/index.ts`

**Interfaces:**
- Consumes: `Button` (Task 4).
- Produces:
  - `Table<Row>` — `{ caption: string; columns: Column<Row>[]; rows: Row[]; rowKey: (row: Row) => string; empty?: ReactNode }`
    with `interface Column<Row> { key: string; header: string; cell: (row: Row) => ReactNode; align?: 'start' | 'end' }`
  - `Pagination` — `{ page: number; pageCount: number; onChange: (page: number) => void }`, 1-indexed

- [ ] **Step 1: Write the failing Table test**

```tsx
import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { Table } from './Table'

interface Member {
  id: string
  email: string
  role: string
}

const columns = [
  { key: 'email', header: 'Email', cell: (row: Member) => row.email },
  { key: 'role', header: 'Role', cell: (row: Member) => row.role },
]

const rows: Member[] = [
  { id: '1', email: 'ada@example.com', role: 'Owner' },
  { id: '2', email: 'grace@example.com', role: 'Member' },
]

describe('Table', () => {
  it('exposes its caption as the accessible name', () => {
    render(<Table caption="Members" columns={columns} rows={rows} rowKey={(r) => r.id} />)
    expect(screen.getByRole('table', { name: 'Members' })).toBeInTheDocument()
  })

  it('renders one header cell per column', () => {
    render(<Table caption="Members" columns={columns} rows={rows} rowKey={(r) => r.id} />)
    expect(screen.getAllByRole('columnheader')).toHaveLength(2)
  })

  it('renders one row per item with its cells', () => {
    render(<Table caption="Members" columns={columns} rows={rows} rowKey={(r) => r.id} />)
    const body = screen.getAllByRole('row').slice(1)
    expect(body).toHaveLength(2)
    expect(within(body[0]).getByText('ada@example.com')).toBeInTheDocument()
  })

  it('carries the column header on each cell so the mobile card stack stays labelled', () => {
    render(<Table caption="Members" columns={columns} rows={rows} rowKey={(r) => r.id} />)
    expect(screen.getByText('ada@example.com').closest('td')).toHaveAttribute('data-label', 'Email')
  })

  it('renders the empty slot instead of a table when there are no rows', () => {
    render(
      <Table caption="Members" columns={columns} rows={[]} rowKey={(r) => r.id} empty={<p>No members yet</p>} />,
    )
    expect(screen.getByText('No members yet')).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })
})
```

- [ ] **Step 2: Run it to confirm it fails**

Run: `docker compose exec frontend pnpm vitest run src/design/Table`
Expected: FAIL — `Failed to resolve import "./Table"`.

- [ ] **Step 3: Write `Table.module.css`**

The mobile card stack is the *base*; the desktop table is the `min-width` enhancement. That
ordering is what makes the small screen the one that cannot be forgotten.

```css
.wrapper {
  width: 100%;
}

.table {
  width: 100%;
  font-size: var(--font-size-sm);
  border-collapse: collapse;
}

.caption {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

.head {
  /* Below the sm breakpoint the header row is meaningless: each cell carries
     its own label via data-label. Restored in the media query below. */
  display: none;
}

.row {
  display: block;
  padding: var(--space-3);
  margin-bottom: var(--space-3);
  background-color: var(--surface-raised);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
}

.cell {
  display: flex;
  gap: var(--space-3);
  align-items: baseline;
  justify-content: space-between;
  padding: var(--space-1) 0;
  text-align: start;
}

.cell::before {
  content: attr(data-label);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-medium);
  color: var(--text-muted);
}

.headerCell {
  padding: var(--space-2) var(--space-3);
  font-size: var(--font-size-xs);
  font-weight: var(--font-weight-semibold);
  color: var(--text-muted);
  text-align: start;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  border-bottom: 1px solid var(--border-strong);
}

/* Literal repeats --bp-sm: CSS @media cannot read var(). */
@media (min-width: 640px) {
  .head {
    display: table-header-group;
  }

  .row {
    display: table-row;
    padding: 0;
    margin-bottom: 0;
    background-color: transparent;
    border: 0;
    border-bottom: 1px solid var(--border-default);
    border-radius: 0;
  }

  .cell {
    display: table-cell;
    padding: var(--space-3);
    vertical-align: middle;
  }

  .cell::before {
    content: none;
  }

  .end {
    text-align: end;
  }
}
```

- [ ] **Step 4: Write `Table.tsx`**

```tsx
import type { ReactNode } from 'react'

import styles from './Table.module.css'

export interface Column<Row> {
  key: string
  header: string
  cell: (row: Row) => ReactNode
  align?: 'start' | 'end'
}

export interface TableProps<Row> {
  /** Required: a table with no accessible name is unnavigable. Visually hidden
   *  by default — the surrounding Card usually shows the same words. */
  caption: string
  columns: Column<Row>[]
  rows: Row[]
  rowKey: (row: Row) => string
  /** Rendered INSTEAD of the table when rows is empty — usually an EmptyState. */
  empty?: ReactNode
}

export function Table<Row>({ caption, columns, rows, rowKey, empty }: TableProps<Row>) {
  if (rows.length === 0 && empty !== undefined) {
    return <>{empty}</>
  }

  return (
    <div className={styles.wrapper}>
      <table className={styles.table}>
        <caption className={styles.caption}>{caption}</caption>
        <thead className={styles.head}>
          <tr>
            {columns.map((column) => (
              <th
                key={column.key}
                scope="col"
                className={[styles.headerCell, column.align === 'end' ? styles.end : null]
                  .filter(Boolean)
                  .join(' ')}
              >
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={rowKey(row)} className={styles.row}>
              {columns.map((column) => (
                <td
                  key={column.key}
                  // data-label drives the mobile card stack's ::before label. It
                  // is the whole reason this table never needs to scroll.
                  data-label={column.header}
                  className={[styles.cell, column.align === 'end' ? styles.end : null].filter(Boolean).join(' ')}
                >
                  {column.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
```

- [ ] **Step 5: Write the failing Pagination test**

```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Pagination } from './Pagination'

describe('Pagination', () => {
  it('reports the current position', () => {
    render(<Pagination page={2} pageCount={5} onChange={vi.fn()} />)
    expect(screen.getByText('Page 2 of 5')).toBeInTheDocument()
  })

  it('moves forward and back', async () => {
    const onChange = vi.fn()
    const user = userEvent.setup()
    render(<Pagination page={2} pageCount={5} onChange={onChange} />)

    await user.click(screen.getByRole('button', { name: 'Next page' }))
    expect(onChange).toHaveBeenCalledWith(3)

    await user.click(screen.getByRole('button', { name: 'Previous page' }))
    expect(onChange).toHaveBeenCalledWith(1)
  })

  it('disables previous on the first page and next on the last', () => {
    const { rerender } = render(<Pagination page={1} pageCount={3} onChange={vi.fn()} />)
    expect(screen.getByRole('button', { name: 'Previous page' })).toBeDisabled()

    rerender(<Pagination page={3} pageCount={3} onChange={vi.fn()} />)
    expect(screen.getByRole('button', { name: 'Next page' })).toBeDisabled()
  })

  it('renders nothing when there is only one page', () => {
    const { container } = render(<Pagination page={1} pageCount={1} onChange={vi.fn()} />)
    expect(container).toBeEmptyDOMElement()
  })
})
```

- [ ] **Step 6: Write `Pagination.module.css` and `Pagination.tsx`**

```css
.pagination {
  display: flex;
  gap: var(--space-3);
  align-items: center;
  justify-content: center;
  padding: var(--space-3) 0;
}

.status {
  font-size: var(--font-size-sm);
  color: var(--text-muted);
}
```

```tsx
import { Button } from '../Button/Button'
import styles from './Pagination.module.css'

export interface PaginationProps {
  /** 1-indexed, matching what the status text shows. */
  page: number
  pageCount: number
  onChange: (page: number) => void
}

export function Pagination({ page, pageCount, onChange }: PaginationProps) {
  // One page is not pagination; rendering the controls anyway is noise.
  if (pageCount <= 1) return null

  return (
    <nav className={styles.pagination} aria-label="Pagination">
      <Button size="sm" disabled={page <= 1} aria-label="Previous page" onClick={() => onChange(page - 1)}>
        Previous
      </Button>
      <span className={styles.status} aria-live="polite">
        Page {page} of {pageCount}
      </span>
      <Button size="sm" disabled={page >= pageCount} aria-label="Next page" onClick={() => onChange(page + 1)}>
        Next
      </Button>
    </nav>
  )
}
```

- [ ] **Step 7: Extend the barrel**

```ts
export { Table } from './Table/Table'
export type { TableProps, Column } from './Table/Table'
export { Pagination } from './Pagination/Pagination'
export type { PaginationProps } from './Pagination/Pagination'
```

- [ ] **Step 8: Run the tests**

Run: `docker compose exec frontend pnpm vitest run src/design/Table src/design/Pagination`
Expected: 5 + 4 = 9 passed.

- [ ] **Step 9: Commit**

```bash
git add frontend/src/design
git commit -m "feat: add Table with a mobile card-stack mode, and Pagination"
```

---

## Task 8: The focus-trap hook and Modal

The first primitive with real behaviour. The focus trap is extracted rather than inlined because
the `AppShell` mobile drawer (Task 12) needs exactly the same thing, and two hand-rolled traps
drift apart.

**Files:**
- Create: `frontend/src/design/useFocusTrap.ts`
- Create: `frontend/src/design/Modal/Modal.tsx`, `Modal.module.css`, `Modal.test.tsx`
- Modify: `frontend/src/design/index.ts`

**Interfaces:**
- Consumes: `Button` (Task 4).
- Produces:
  - `useFocusTrap(active: boolean): RefObject<HTMLElement | null>` — attach the returned ref to
    the container. While `active`, Tab cycles within it, focus moves to the first focusable
    element on open, and the previously focused element is restored on close.
  - `Modal` — `{ open: boolean; onClose: () => void; title: string; children: ReactNode; footer?: ReactNode }`

- [ ] **Step 1: Write the failing Modal test**

```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Modal } from './Modal'

function Harness({ onClose = vi.fn() }: { onClose?: () => void }) {
  return (
    <div>
      <button type="button">outside</button>
      <Modal open onClose={onClose} title="Confirm">
        <p>Really?</p>
        <button type="button">first</button>
        <button type="button">second</button>
      </Modal>
    </div>
  )
}

describe('Modal', () => {
  it('renders nothing when closed', () => {
    render(
      <Modal open={false} onClose={vi.fn()} title="Confirm">
        body
      </Modal>,
    )
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('is a modal dialog labelled by its title', () => {
    render(<Harness />)
    const dialog = screen.getByRole('dialog', { name: 'Confirm' })
    expect(dialog).toHaveAttribute('aria-modal', 'true')
  })

  it('moves focus into the dialog on open', () => {
    render(<Harness />)
    expect(screen.getByRole('dialog')).toContainElement(document.activeElement as HTMLElement)
  })

  it('closes on Escape', async () => {
    const onClose = vi.fn()
    const user = userEvent.setup()
    render(<Harness onClose={onClose} />)
    await user.keyboard('{Escape}')
    expect(onClose).toHaveBeenCalledOnce()
  })

  it('closes when the close button is used', async () => {
    const onClose = vi.fn()
    const user = userEvent.setup()
    render(<Harness onClose={onClose} />)
    await user.click(screen.getByRole('button', { name: 'Close dialog' }))
    expect(onClose).toHaveBeenCalledOnce()
  })

  it('traps Tab inside the dialog', async () => {
    const user = userEvent.setup()
    render(<Harness />)

    // Tab enough times to have escaped an untrapped dialog several times over.
    for (let i = 0; i < 8; i += 1) {
      await user.tab()
      expect(screen.getByRole('dialog')).toContainElement(document.activeElement as HTMLElement)
    }
  })

  it('restores focus to the trigger when it closes', async () => {
    const user = userEvent.setup()

    function Toggling() {
      const [open, setOpen] = useState(false)
      return (
        <>
          <button type="button" onClick={() => setOpen(true)}>
            open
          </button>
          <Modal open={open} onClose={() => setOpen(false)} title="Confirm">
            body
          </Modal>
        </>
      )
    }

    render(<Toggling />)
    const trigger = screen.getByRole('button', { name: 'open' })
    await user.click(trigger)
    await user.keyboard('{Escape}')

    expect(document.activeElement).toBe(trigger)
  })
})
```

Add `import { useState } from 'react'` at the top of that file.

- [ ] **Step 2: Run it to confirm it fails**

Run: `docker compose exec frontend pnpm vitest run src/design/Modal`
Expected: FAIL — `Failed to resolve import "./Modal"`.

- [ ] **Step 3: Write `useFocusTrap.ts`**

```ts
import { useEffect, useRef } from 'react'
import type { RefObject } from 'react'

const FOCUSABLE = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',')

/**
 * Keeps Tab inside `container` while `active`, focuses the first focusable
 * element on activation, and restores focus to whatever was focused before.
 *
 * Restoring focus is the part people forget: a dialog that closes and dumps
 * focus onto <body> strands keyboard and screen-reader users at the top of the
 * document with no idea where they were.
 */
export function useFocusTrap(active: boolean): RefObject<HTMLElement | null> {
  const containerRef = useRef<HTMLElement | null>(null)
  const previouslyFocused = useRef<HTMLElement | null>(null)

  useEffect(() => {
    if (!active) return

    previouslyFocused.current = document.activeElement as HTMLElement | null

    const container = containerRef.current
    if (container === null) return

    const focusables = () => Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE))

    const first = focusables()[0]
    // Fall back to the container itself so focus is never left outside.
    if (first !== undefined) first.focus()
    else container.focus()

    function onKeyDown(event: KeyboardEvent) {
      if (event.key !== 'Tab') return
      const items = focusables()
      if (items.length === 0) {
        event.preventDefault()
        return
      }
      const firstItem = items[0]
      const lastItem = items[items.length - 1]

      if (event.shiftKey && document.activeElement === firstItem) {
        event.preventDefault()
        lastItem.focus()
      } else if (!event.shiftKey && document.activeElement === lastItem) {
        event.preventDefault()
        firstItem.focus()
      }
    }

    document.addEventListener('keydown', onKeyDown, true)
    return () => {
      document.removeEventListener('keydown', onKeyDown, true)
      previouslyFocused.current?.focus()
    }
  }, [active])

  return containerRef
}
```

- [ ] **Step 4: Write `Modal.module.css`**

```css
.backdrop {
  position: fixed;
  inset: 0;
  z-index: 50;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  padding: var(--space-4);
  background-color: var(--surface-backdrop);
}

.dialog {
  display: flex;
  flex-direction: column;
  width: 100%;
  max-width: var(--layout-prose-max);
  max-height: 90dvh;
  overflow: auto;
  background-color: var(--surface-overlay);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-lg);
}

.header {
  display: flex;
  gap: var(--space-3);
  align-items: center;
  justify-content: space-between;
  padding: var(--space-4) var(--space-5);
  border-bottom: 1px solid var(--border-default);
}

.title {
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-semibold);
}

.body {
  padding: var(--space-5);
}

.footer {
  display: flex;
  gap: var(--space-2);
  justify-content: flex-end;
  padding: var(--space-4) var(--space-5);
  border-top: 1px solid var(--border-default);
}

/* Literal repeats --bp-sm. On phones the sheet rises from the bottom, which is
   within thumb reach; from sm upward it is a centred dialog. */
@media (min-width: 640px) {
  .backdrop {
    align-items: center;
  }
}
```

- [ ] **Step 5: Write `Modal.tsx`**

```tsx
import { useEffect } from 'react'
import { createPortal } from 'react-dom'
import type { ReactNode } from 'react'

import { Button } from '../Button/Button'
import { useFocusTrap } from '../useFocusTrap'
import styles from './Modal.module.css'

export interface ModalProps {
  open: boolean
  onClose: () => void
  /** Required: the dialog's accessible name. */
  title: string
  children: ReactNode
  footer?: ReactNode
}

export function Modal({ open, onClose, title, children, footer }: ModalProps) {
  const containerRef = useFocusTrap(open)

  useEffect(() => {
    if (!open) return
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [open, onClose])

  // Prevent the page behind from scrolling under the sheet on touch devices.
  useEffect(() => {
    if (!open) return
    const previous = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = previous
    }
  }, [open])

  if (!open) return null

  return createPortal(
    <div
      className={styles.backdrop}
      // Clicking the backdrop closes; clicking the dialog must not bubble up
      // into that handler and close it immediately.
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <div
        ref={(node) => {
          containerRef.current = node
        }}
        className={styles.dialog}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        tabIndex={-1}
      >
        <div className={styles.header}>
          <h2 className={styles.title}>{title}</h2>
          <Button variant="ghost" size="sm" aria-label="Close dialog" onClick={onClose}>
            <span aria-hidden="true">×</span>
          </Button>
        </div>
        <div className={styles.body}>{children}</div>
        {footer != null && <div className={styles.footer}>{footer}</div>}
      </div>
    </div>,
    document.body,
  )
}
```

- [ ] **Step 6: Run the tests**

Run: `docker compose exec frontend pnpm vitest run src/design/Modal`
Expected: 7 passed.

- [ ] **Step 7: Extend the barrel and commit**

```ts
export { Modal } from './Modal/Modal'
export type { ModalProps } from './Modal/Modal'
export { useFocusTrap } from './useFocusTrap'
```

```bash
git add frontend/src/design
git commit -m "feat: add a focus-trap hook and the Modal primitive"
```

---

## Task 9: Roving focus, DropdownMenu, and Tooltip

**Files:**
- Create: `frontend/src/design/useRovingFocus.ts`
- Create: `frontend/src/design/DropdownMenu/DropdownMenu.tsx`, `DropdownMenu.module.css`, `DropdownMenu.test.tsx`
- Create: `frontend/src/design/Tooltip/Tooltip.tsx`, `Tooltip.module.css`, `Tooltip.test.tsx`
- Modify: `frontend/src/design/index.ts`

**Interfaces:**
- Consumes: `Button` (Task 4).
- Produces:
  - `useRovingFocus(itemCount: number, options?: { orientation?: 'vertical' | 'horizontal'; loop?: boolean })`
    returning `{ activeIndex: number; setActiveIndex: (index: number) => void; onKeyDown: (event: KeyboardEvent<HTMLElement>) => void }`
  - `DropdownMenu` — `{ label: ReactNode; items: MenuItem[] }` with
    `interface MenuItem { key: string; label: ReactNode; onSelect: () => void; disabled?: boolean }`
  - `Tooltip` — `{ content: string; children: ReactElement }`

- [ ] **Step 1: Write the failing DropdownMenu test**

```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { DropdownMenu } from './DropdownMenu'

function items(onSelect = vi.fn()) {
  return [
    { key: 'a', label: 'Profile', onSelect },
    { key: 'b', label: 'Settings', onSelect },
    { key: 'c', label: 'Sign out', onSelect },
  ]
}

describe('DropdownMenu', () => {
  it('starts closed and reports it', () => {
    render(<DropdownMenu label="Account" items={items()} />)
    expect(screen.getByRole('button', { name: 'Account' })).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByRole('menu')).not.toBeInTheDocument()
  })

  it('opens on click and focuses the first item', async () => {
    const user = userEvent.setup()
    render(<DropdownMenu label="Account" items={items()} />)
    await user.click(screen.getByRole('button', { name: 'Account' }))

    expect(screen.getByRole('menu')).toBeInTheDocument()
    expect(screen.getByRole('menuitem', { name: 'Profile' })).toHaveFocus()
  })

  it('moves through items with the arrow keys and wraps', async () => {
    const user = userEvent.setup()
    render(<DropdownMenu label="Account" items={items()} />)
    await user.click(screen.getByRole('button', { name: 'Account' }))

    await user.keyboard('{ArrowDown}')
    expect(screen.getByRole('menuitem', { name: 'Settings' })).toHaveFocus()

    await user.keyboard('{End}')
    expect(screen.getByRole('menuitem', { name: 'Sign out' })).toHaveFocus()

    await user.keyboard('{ArrowDown}')
    expect(screen.getByRole('menuitem', { name: 'Profile' })).toHaveFocus()

    await user.keyboard('{Home}')
    expect(screen.getByRole('menuitem', { name: 'Profile' })).toHaveFocus()
  })

  it('selects with Enter, closes, and returns focus to the trigger', async () => {
    const onSelect = vi.fn()
    const user = userEvent.setup()
    render(<DropdownMenu label="Account" items={items(onSelect)} />)
    const trigger = screen.getByRole('button', { name: 'Account' })

    await user.click(trigger)
    await user.keyboard('{Enter}')

    expect(onSelect).toHaveBeenCalledOnce()
    expect(screen.queryByRole('menu')).not.toBeInTheDocument()
    expect(trigger).toHaveFocus()
  })

  it('closes on Escape and returns focus to the trigger', async () => {
    const user = userEvent.setup()
    render(<DropdownMenu label="Account" items={items()} />)
    const trigger = screen.getByRole('button', { name: 'Account' })

    await user.click(trigger)
    await user.keyboard('{Escape}')

    expect(screen.queryByRole('menu')).not.toBeInTheDocument()
    expect(trigger).toHaveFocus()
  })

  it('does not select a disabled item', async () => {
    const onSelect = vi.fn()
    const user = userEvent.setup()
    render(
      <DropdownMenu label="Account" items={[{ key: 'a', label: 'Profile', onSelect, disabled: true }]} />,
    )
    await user.click(screen.getByRole('button', { name: 'Account' }))
    await user.click(screen.getByRole('menuitem', { name: 'Profile' }))
    expect(onSelect).not.toHaveBeenCalled()
  })
})
```

- [ ] **Step 2: Run it to confirm it fails**

Run: `docker compose exec frontend pnpm vitest run src/design/DropdownMenu`
Expected: FAIL — unresolved import.

- [ ] **Step 3: Write `useRovingFocus.ts`**

```ts
import { useCallback, useState } from 'react'
import type { KeyboardEvent } from 'react'

export interface RovingFocusOptions {
  orientation?: 'vertical' | 'horizontal'
  loop?: boolean
}

/**
 * The roving-tabindex pattern: exactly one item in the set is tabbable at a
 * time, and the arrow keys move which one. Shared by DropdownMenu and Tabs so
 * the two cannot drift into different keyboard behaviour.
 */
export function useRovingFocus(itemCount: number, options: RovingFocusOptions = {}) {
  const { orientation = 'vertical', loop = true } = options
  const [activeIndex, setActiveIndex] = useState(0)

  const next = orientation === 'vertical' ? 'ArrowDown' : 'ArrowRight'
  const previous = orientation === 'vertical' ? 'ArrowUp' : 'ArrowLeft'

  const onKeyDown = useCallback(
    (event: KeyboardEvent<HTMLElement>) => {
      if (itemCount === 0) return

      const move = (delta: number) => {
        event.preventDefault()
        setActiveIndex((current) => {
          const raw = current + delta
          if (loop) return (raw + itemCount) % itemCount
          return Math.min(Math.max(raw, 0), itemCount - 1)
        })
      }

      if (event.key === next) move(1)
      else if (event.key === previous) move(-1)
      else if (event.key === 'Home') {
        event.preventDefault()
        setActiveIndex(0)
      } else if (event.key === 'End') {
        event.preventDefault()
        setActiveIndex(itemCount - 1)
      }
    },
    [itemCount, next, previous, loop],
  )

  return { activeIndex, setActiveIndex, onKeyDown }
}
```

- [ ] **Step 4: Write `DropdownMenu.module.css`**

```css
.wrapper {
  position: relative;
  display: inline-block;
}

.menu {
  position: absolute;
  right: 0;
  z-index: 40;
  min-width: var(--space-16);
  padding: var(--space-1);
  margin-top: var(--space-1);
  list-style: none;
  background-color: var(--surface-overlay);
  border: 1px solid var(--border-default);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-md);
}

.item {
  display: block;
  width: 100%;
  min-height: var(--tap-target-min);
  padding: var(--space-2) var(--space-3);
  font-size: var(--font-size-sm);
  color: var(--text-primary);
  text-align: start;
  white-space: nowrap;
  cursor: pointer;
  background: none;
  border: 0;
  border-radius: var(--radius-sm);
}

.item:hover:not(:disabled) {
  background-color: var(--surface-hover);
}

.item:disabled {
  color: var(--text-muted);
  cursor: not-allowed;
}
```

- [ ] **Step 5: Write `DropdownMenu.tsx`**

```tsx
import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'

import { Button } from '../Button/Button'
import { useRovingFocus } from '../useRovingFocus'
import styles from './DropdownMenu.module.css'

export interface MenuItem {
  key: string
  label: ReactNode
  onSelect: () => void
  disabled?: boolean
}

export interface DropdownMenuProps {
  label: ReactNode
  items: MenuItem[]
}

export function DropdownMenu({ label, items }: DropdownMenuProps) {
  const [open, setOpen] = useState(false)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const wrapperRef = useRef<HTMLDivElement>(null)
  const itemRefs = useRef<Array<HTMLButtonElement | null>>([])
  const { activeIndex, setActiveIndex, onKeyDown } = useRovingFocus(items.length)

  // Focus follows the roving index while open. This is what makes the arrow
  // keys observable to assistive technology, not just visually.
  useEffect(() => {
    if (!open) return
    itemRefs.current[activeIndex]?.focus()
  }, [open, activeIndex])

  function close(returnFocus: boolean) {
    setOpen(false)
    setActiveIndex(0)
    if (returnFocus) triggerRef.current?.focus()
  }

  useEffect(() => {
    if (!open) return
    function onDocumentMouseDown(event: MouseEvent) {
      if (wrapperRef.current?.contains(event.target as Node) !== true) close(false)
    }
    document.addEventListener('mousedown', onDocumentMouseDown)
    return () => document.removeEventListener('mousedown', onDocumentMouseDown)
  }, [open])

  return (
    <div className={styles.wrapper} ref={wrapperRef}>
      <Button
        ref={triggerRef}
        variant="ghost"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((current) => !current)}
      >
        {label}
      </Button>

      {open && (
        <ul
          className={styles.menu}
          role="menu"
          onKeyDown={(event) => {
            if (event.key === 'Escape') {
              event.preventDefault()
              close(true)
              return
            }
            onKeyDown(event)
          }}
        >
          {items.map((item, index) => (
            <li key={item.key} role="none">
              <button
                type="button"
                role="menuitem"
                ref={(node) => {
                  itemRefs.current[index] = node
                }}
                className={styles.item}
                disabled={item.disabled}
                // Roving tabindex: only the active item is in the tab order.
                tabIndex={index === activeIndex ? 0 : -1}
                onClick={() => {
                  if (item.disabled === true) return
                  item.onSelect()
                  close(true)
                }}
              >
                {item.label}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
```

- [ ] **Step 6: Write the Tooltip test, CSS, and component**

`Tooltip.test.tsx`:

```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { Tooltip } from './Tooltip'

describe('Tooltip', () => {
  it('describes its child even before it is shown', () => {
    render(
      <Tooltip content="Copies the invite link">
        <button type="button">Copy</button>
      </Tooltip>,
    )
    expect(screen.getByRole('button', { name: 'Copy' })).toHaveAccessibleDescription('Copies the invite link')
  })

  it('reveals on keyboard focus, not only hover', async () => {
    const user = userEvent.setup()
    render(
      <Tooltip content="Copies the invite link">
        <button type="button">Copy</button>
      </Tooltip>,
    )
    await user.tab()
    expect(screen.getByRole('tooltip')).toBeVisible()
  })

  it('hides again on blur', async () => {
    const user = userEvent.setup()
    render(
      <>
        <Tooltip content="Copies the invite link">
          <button type="button">Copy</button>
        </Tooltip>
        <button type="button">Elsewhere</button>
      </>,
    )
    await user.tab()
    await user.tab()
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument()
  })
})
```

`Tooltip.module.css`:

```css
.wrapper {
  position: relative;
  display: inline-flex;
}

.bubble {
  position: absolute;
  bottom: 100%;
  left: 50%;
  z-index: 60;
  padding: var(--space-1) var(--space-2);
  margin-bottom: var(--space-1);
  font-size: var(--font-size-xs);
  color: var(--text-inverse);
  white-space: nowrap;
  background-color: var(--text-primary);
  border-radius: var(--radius-sm);
  transform: translateX(-50%);
}
```

`Tooltip.tsx`:

```tsx
import { cloneElement, useId, useState } from 'react'
import type { ReactElement } from 'react'

import styles from './Tooltip.module.css'

export interface TooltipProps {
  content: string
  children: ReactElement<{ 'aria-describedby'?: string }>
}

/**
 * Focus-triggered as well as hover-triggered — a hover-only tooltip is invisible
 * to keyboard and touch users. aria-describedby is set unconditionally so the
 * description exists whether or not the bubble is currently painted; a tooltip
 * must never be the only carrier of information.
 */
export function Tooltip({ content, children }: TooltipProps) {
  const id = useId()
  const [visible, setVisible] = useState(false)

  return (
    <span
      className={styles.wrapper}
      onMouseEnter={() => setVisible(true)}
      onMouseLeave={() => setVisible(false)}
      onFocusCapture={() => setVisible(true)}
      onBlurCapture={() => setVisible(false)}
    >
      {cloneElement(children, { 'aria-describedby': id })}
      {visible && (
        <span className={styles.bubble} role="tooltip" id={id}>
          {content}
        </span>
      )}
      {!visible && (
        <span className="sr-only" id={id}>
          {content}
        </span>
      )}
    </span>
  )
}
```

- [ ] **Step 7: Run the tests**

Run: `docker compose exec frontend pnpm vitest run src/design/DropdownMenu src/design/Tooltip`
Expected: 6 + 3 = 9 passed.

- [ ] **Step 8: Extend the barrel and commit**

```ts
export { DropdownMenu } from './DropdownMenu/DropdownMenu'
export type { DropdownMenuProps, MenuItem } from './DropdownMenu/DropdownMenu'
export { Tooltip } from './Tooltip/Tooltip'
export type { TooltipProps } from './Tooltip/Tooltip'
export { useRovingFocus } from './useRovingFocus'
```

```bash
git add frontend/src/design
git commit -m "feat: add roving focus, DropdownMenu, and Tooltip primitives"
```

---

## Task 10: Tabs

**Files:**
- Create: `frontend/src/design/Tabs/Tabs.tsx`, `Tabs.module.css`, `Tabs.test.tsx`
- Modify: `frontend/src/design/index.ts`

**Interfaces:**
- Consumes: `useRovingFocus` (Task 9).
- Produces: `Tabs` — `{ label: string; tabs: TabDefinition[]; activeKey: string; onChange: (key: string) => void }`
  with `interface TabDefinition { key: string; label: ReactNode; content: ReactNode }`. Controlled
  on purpose: the active tab is often URL state, and a component that hides it makes that
  impossible.

- [ ] **Step 1: Write the failing test**

```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Tabs } from './Tabs'

const tabs = [
  { key: 'overview', label: 'Overview', content: <p>Overview body</p> },
  { key: 'invoices', label: 'Invoices', content: <p>Invoices body</p> },
  { key: 'methods', label: 'Payment methods', content: <p>Methods body</p> },
]

describe('Tabs', () => {
  it('renders a labelled tablist with one tab per definition', () => {
    render(<Tabs label="Billing sections" tabs={tabs} activeKey="overview" onChange={vi.fn()} />)
    expect(screen.getByRole('tablist', { name: 'Billing sections' })).toBeInTheDocument()
    expect(screen.getAllByRole('tab')).toHaveLength(3)
  })

  it('shows only the active panel', () => {
    render(<Tabs label="Billing sections" tabs={tabs} activeKey="overview" onChange={vi.fn()} />)
    expect(screen.getByText('Overview body')).toBeInTheDocument()
    expect(screen.queryByText('Invoices body')).not.toBeInTheDocument()
  })

  it('marks the active tab selected and the others not', () => {
    render(<Tabs label="Billing sections" tabs={tabs} activeKey="invoices" onChange={vi.fn()} />)
    expect(screen.getByRole('tab', { name: 'Invoices' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('tab', { name: 'Overview' })).toHaveAttribute('aria-selected', 'false')
  })

  it('associates each panel with its tab', () => {
    render(<Tabs label="Billing sections" tabs={tabs} activeKey="overview" onChange={vi.fn()} />)
    const panel = screen.getByRole('tabpanel')
    const tab = screen.getByRole('tab', { name: 'Overview' })
    expect(panel).toHaveAttribute('aria-labelledby', tab.id)
  })

  it('moves between tabs with the arrow keys', async () => {
    const onChange = vi.fn()
    const user = userEvent.setup()
    render(<Tabs label="Billing sections" tabs={tabs} activeKey="overview" onChange={onChange} />)

    screen.getByRole('tab', { name: 'Overview' }).focus()
    await user.keyboard('{ArrowRight}')
    expect(onChange).toHaveBeenCalledWith('invoices')
  })

  it('only the selected tab is in the tab order', () => {
    render(<Tabs label="Billing sections" tabs={tabs} activeKey="invoices" onChange={vi.fn()} />)
    expect(screen.getByRole('tab', { name: 'Invoices' })).toHaveAttribute('tabindex', '0')
    expect(screen.getByRole('tab', { name: 'Overview' })).toHaveAttribute('tabindex', '-1')
  })
})
```

- [ ] **Step 2: Run it to confirm it fails**

Run: `docker compose exec frontend pnpm vitest run src/design/Tabs`
Expected: FAIL — unresolved import.

- [ ] **Step 3: Write `Tabs.module.css`**

```css
.tablist {
  display: flex;
  gap: var(--space-1);
  overflow-x: auto;
  border-bottom: 1px solid var(--border-default);
  /* Tab strips are the one place a horizontal scroll is correct on mobile: the
     alternative is wrapping labels that break the row metaphor. It scrolls
     inside its own box, so the PAGE still never scrolls sideways. */
  scrollbar-width: none;
}

.tab {
  min-height: var(--tap-target-min);
  padding: var(--space-2) var(--space-4);
  font-size: var(--font-size-sm);
  font-weight: var(--font-weight-medium);
  color: var(--text-muted);
  white-space: nowrap;
  cursor: pointer;
  background: none;
  border: 0;
  border-bottom: 2px solid transparent;
}

.tab:hover {
  color: var(--text-primary);
}

.selected {
  color: var(--accent-text);
  border-bottom-color: var(--accent);
}

.panel {
  padding-top: var(--space-5);
}
```

- [ ] **Step 4: Write `Tabs.tsx`**

```tsx
import { useEffect, useId, useRef } from 'react'
import type { ReactNode } from 'react'

import { useRovingFocus } from '../useRovingFocus'
import styles from './Tabs.module.css'

export interface TabDefinition {
  key: string
  label: ReactNode
  content: ReactNode
}

export interface TabsProps {
  /** The tablist's accessible name. */
  label: string
  tabs: TabDefinition[]
  activeKey: string
  onChange: (key: string) => void
}

export function Tabs({ label, tabs, activeKey, onChange }: TabsProps) {
  const baseId = useId()
  const activeIndexFromProps = Math.max(
    tabs.findIndex((tab) => tab.key === activeKey),
    0,
  )
  const { activeIndex, setActiveIndex, onKeyDown } = useRovingFocus(tabs.length, {
    orientation: 'horizontal',
  })
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([])
  const initialised = useRef(false)

  // Keep the roving index aligned with the controlled prop, so external changes
  // (a route change, say) do not leave the keyboard cursor somewhere else.
  useEffect(() => {
    setActiveIndex(activeIndexFromProps)
  }, [activeIndexFromProps, setActiveIndex])

  // Arrow keys select immediately (the "automatic activation" pattern), which is
  // correct for cheap, already-rendered panels. Skip the first run so mounting
  // does not fire onChange or steal focus.
  useEffect(() => {
    if (!initialised.current) {
      initialised.current = true
      return
    }
    const target = tabs[activeIndex]
    if (target !== undefined && target.key !== activeKey) {
      tabRefs.current[activeIndex]?.focus()
      onChange(target.key)
    }
  }, [activeIndex, tabs, activeKey, onChange])

  const active = tabs.find((tab) => tab.key === activeKey) ?? tabs[0]

  return (
    <div>
      <div className={styles.tablist} role="tablist" aria-label={label} onKeyDown={onKeyDown}>
        {tabs.map((tab, index) => {
          const selected = tab.key === active.key
          return (
            <button
              key={tab.key}
              type="button"
              role="tab"
              id={`${baseId}-tab-${tab.key}`}
              ref={(node) => {
                tabRefs.current[index] = node
              }}
              className={[styles.tab, selected ? styles.selected : null].filter(Boolean).join(' ')}
              aria-selected={selected}
              aria-controls={`${baseId}-panel-${tab.key}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => {
                setActiveIndex(index)
                onChange(tab.key)
              }}
            >
              {tab.label}
            </button>
          )
        })}
      </div>

      <div
        className={styles.panel}
        role="tabpanel"
        id={`${baseId}-panel-${active.key}`}
        aria-labelledby={`${baseId}-tab-${active.key}`}
        tabIndex={0}
      >
        {active.content}
      </div>
    </div>
  )
}
```

- [ ] **Step 5: Run the tests**

Run: `docker compose exec frontend pnpm vitest run src/design/Tabs`
Expected: 6 passed.

- [ ] **Step 6: Extend the barrel and commit**

```ts
export { Tabs } from './Tabs/Tabs'
export type { TabsProps, TabDefinition } from './Tabs/Tabs'
```

```bash
git add frontend/src/design
git commit -m "feat: add the Tabs primitive"
```

---

## Task 11: Toast

**Files:**
- Create: `frontend/src/design/Toast/ToastProvider.tsx`, `Toast.module.css`, `Toast.test.tsx`
- Modify: `frontend/src/design/index.ts`, `frontend/src/main.tsx`

**Interfaces:**
- Consumes: `Button` (Task 4).
- Produces:
  - `ToastProvider` — wraps the app, renders the live region.
  - `useToast(): { show: (toast: { message: string; tone?: 'info' | 'success' | 'danger'; durationMs?: number }) => void }`.
    Default `tone='info'`, `durationMs=5000`. `tone='danger'` never auto-dismisses — an error
    that vanishes before it is read is worse than no error.

- [ ] **Step 1: Write the failing test**

```tsx
import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ToastProvider, useToast } from './ToastProvider'

function Trigger({ tone }: { tone?: 'info' | 'success' | 'danger' }) {
  const { show } = useToast()
  return (
    <button type="button" onClick={() => show({ message: 'Saved', tone })}>
      fire
    </button>
  )
}

describe('ToastProvider', () => {
  beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
  afterEach(() => vi.useRealTimers())

  it('renders a polite live region even with no toasts', () => {
    render(
      <ToastProvider>
        <span />
      </ToastProvider>,
    )
    expect(screen.getByTestId('toast-region')).toHaveAttribute('aria-live', 'polite')
  })

  it('shows a toast when asked', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    render(
      <ToastProvider>
        <Trigger />
      </ToastProvider>,
    )
    await user.click(screen.getByRole('button', { name: 'fire' }))
    expect(screen.getByText('Saved')).toBeInTheDocument()
  })

  it('auto-dismisses an info toast', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    render(
      <ToastProvider>
        <Trigger />
      </ToastProvider>,
    )
    await user.click(screen.getByRole('button', { name: 'fire' }))
    act(() => {
      vi.advanceTimersByTime(5001)
    })
    expect(screen.queryByText('Saved')).not.toBeInTheDocument()
  })

  it('never auto-dismisses a danger toast', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    render(
      <ToastProvider>
        <Trigger tone="danger" />
      </ToastProvider>,
    )
    await user.click(screen.getByRole('button', { name: 'fire' }))
    act(() => {
      vi.advanceTimersByTime(60_000)
    })
    expect(screen.getByText('Saved')).toBeInTheDocument()
  })

  it('can be dismissed by hand', async () => {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    render(
      <ToastProvider>
        <Trigger tone="danger" />
      </ToastProvider>,
    )
    await user.click(screen.getByRole('button', { name: 'fire' }))
    await user.click(screen.getByRole('button', { name: 'Dismiss notification' }))
    expect(screen.queryByText('Saved')).not.toBeInTheDocument()
  })

  it('throws outside a provider, rather than silently doing nothing', () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {})
    expect(() => render(<Trigger />)).toThrow(/ToastProvider/)
    spy.mockRestore()
  })
})
```

- [ ] **Step 2: Run it to confirm it fails**

Run: `docker compose exec frontend pnpm vitest run src/design/Toast`
Expected: FAIL — unresolved import.

- [ ] **Step 3: Write `Toast.module.css`**

```css
.region {
  position: fixed;
  right: var(--space-4);
  bottom: var(--space-4);
  left: var(--space-4);
  z-index: 70;
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  pointer-events: none;
}

.toast {
  display: flex;
  gap: var(--space-3);
  align-items: center;
  justify-content: space-between;
  padding: var(--space-3) var(--space-4);
  font-size: var(--font-size-sm);
  pointer-events: auto;
  background-color: var(--surface-overlay);
  border: 1px solid var(--border-default);
  border-left-width: var(--space-1);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-md);
}

.info {
  border-left-color: var(--accent);
}

.success {
  border-left-color: var(--success);
}

.danger {
  border-left-color: var(--danger);
}

/* Literal repeats --bp-sm: pin to the corner once there is room. */
@media (min-width: 640px) {
  .region {
    left: auto;
    max-width: var(--layout-prose-max);
  }
}
```

- [ ] **Step 4: Write `ToastProvider.tsx`**

```tsx
import { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'

import { Button } from '../Button/Button'
import styles from './Toast.module.css'

export type ToastTone = 'info' | 'success' | 'danger'

export interface ToastInput {
  message: string
  tone?: ToastTone
  durationMs?: number
}

interface ToastRecord extends Required<Omit<ToastInput, 'durationMs'>> {
  id: number
}

interface ToastContextValue {
  show: (toast: ToastInput) => void
}

const ToastContext = createContext<ToastContextValue | null>(null)

const DEFAULT_DURATION_MS = 5000

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastRecord[]>([])
  const nextId = useRef(1)

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id))
  }, [])

  const show = useCallback(
    ({ message, tone = 'info', durationMs = DEFAULT_DURATION_MS }: ToastInput) => {
      const id = nextId.current
      nextId.current += 1
      setToasts((current) => [...current, { id, message, tone }])

      // A danger toast persists until dismissed: an error that disappears
      // before it can be read is worse than no error at all.
      if (tone !== 'danger') {
        window.setTimeout(() => dismiss(id), durationMs)
      }
    },
    [dismiss],
  )

  const value = useMemo<ToastContextValue>(() => ({ show }), [show])

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className={styles.region} data-testid="toast-region" role="status" aria-live="polite">
        {toasts.map((toast) => (
          <div key={toast.id} className={[styles.toast, styles[toast.tone]].join(' ')}>
            <span>{toast.message}</span>
            <Button variant="ghost" size="sm" aria-label="Dismiss notification" onClick={() => dismiss(toast.id)}>
              <span aria-hidden="true">×</span>
            </Button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

export function useToast(): ToastContextValue {
  const value = useContext(ToastContext)
  if (value === null) {
    throw new Error('useToast must be used inside a ToastProvider')
  }
  return value
}
```

- [ ] **Step 5: Mount the provider in `main.tsx`**

```tsx
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ThemeProvider>
      <ToastProvider>
        <App />
      </ToastProvider>
    </ThemeProvider>
  </StrictMode>,
)
```

with `import { ToastProvider } from './design/Toast/ToastProvider'`.

- [ ] **Step 6: Run the tests, then the whole frontend suite**

Run: `docker compose exec frontend pnpm vitest run src/design/Toast`
Expected: 6 passed.

Run: `docker compose exec frontend pnpm test && docker compose exec frontend pnpm typecheck`
Expected: all pass.

- [ ] **Step 7: Extend the barrel and commit**

```ts
export { ToastProvider, useToast } from './Toast/ToastProvider'
export type { ToastInput, ToastTone } from './Toast/ToastProvider'
```

```bash
git add frontend/src/design frontend/src/main.tsx
git commit -m "feat: add the Toast primitive with a polite live region"
```

---

## Task 12: AppShell with a responsive drawer

**Files:**
- Create: `frontend/src/design/AppShell/AppShell.tsx`, `AppShell.module.css`, `AppShell.test.tsx`
- Modify: `frontend/src/design/index.ts`

**Interfaces:**
- Consumes: `Button` (Task 4), `useFocusTrap` (Task 8).
- Produces: `AppShell` — `{ brand: ReactNode; nav: NavItem[]; headerActions?: ReactNode; children: ReactNode }`
  with `interface NavItem { key: string; label: string; to: string; current?: boolean }`. Routing
  is not the shell's business: it renders `<a href={to}>` and consumers pass React Router `Link`
  targets as plain paths, so the design system stays router-agnostic.

- [ ] **Step 1: Write the failing test**

```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { AppShell } from './AppShell'

const nav = [
  { key: 'home', label: 'Overview', to: '/', current: true },
  { key: 'orgs', label: 'Organizations', to: '/orgs' },
]

describe('AppShell', () => {
  it('renders its brand, navigation, and content', () => {
    render(
      <AppShell brand="Acme" nav={nav}>
        <p>content</p>
      </AppShell>,
    )
    expect(screen.getByText('Acme')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Organizations' })).toHaveAttribute('href', '/orgs')
    expect(screen.getByRole('main')).toHaveTextContent('content')
  })

  it('marks the current item for assistive technology', () => {
    render(
      <AppShell brand="Acme" nav={nav}>
        <p>content</p>
      </AppShell>,
    )
    expect(screen.getByRole('link', { name: 'Overview' })).toHaveAttribute('aria-current', 'page')
  })

  it('exposes a skip link as the first focusable element', async () => {
    const user = userEvent.setup()
    render(
      <AppShell brand="Acme" nav={nav}>
        <p>content</p>
      </AppShell>,
    )
    await user.tab()
    expect(screen.getByRole('link', { name: 'Skip to content' })).toHaveFocus()
  })

  it('opens and closes the mobile drawer, reporting its state', async () => {
    const user = userEvent.setup()
    render(
      <AppShell brand="Acme" nav={nav}>
        <p>content</p>
      </AppShell>,
    )
    const toggle = screen.getByRole('button', { name: 'Open navigation' })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')

    await user.click(toggle)
    expect(screen.getByRole('button', { name: 'Close navigation' })).toHaveAttribute('aria-expanded', 'true')

    await user.keyboard('{Escape}')
    expect(screen.getByRole('button', { name: 'Open navigation' })).toBeInTheDocument()
  })

  it('renders header actions', () => {
    render(
      <AppShell brand="Acme" nav={nav} headerActions={<button type="button">Bell</button>}>
        <p>content</p>
      </AppShell>,
    )
    expect(screen.getByRole('button', { name: 'Bell' })).toBeInTheDocument()
  })
})
```

- [ ] **Step 2: Run it to confirm it fails**

Run: `docker compose exec frontend pnpm vitest run src/design/AppShell`
Expected: FAIL — unresolved import.

- [ ] **Step 3: Write `AppShell.module.css`**

```css
.skipLink {
  position: absolute;
  left: var(--space-2);
  z-index: 80;
  padding: var(--space-2) var(--space-3);
  color: var(--text-primary);
  background-color: var(--surface-raised);
  border-radius: var(--radius-md);
  transform: translateY(-200%);
}

.skipLink:focus {
  transform: translateY(var(--space-2));
}

.header {
  position: sticky;
  top: 0;
  z-index: 30;
  display: flex;
  gap: var(--space-3);
  align-items: center;
  padding: var(--space-3) var(--space-4);
  background-color: var(--surface-raised);
  border-bottom: 1px solid var(--border-default);
}

.brand {
  font-weight: var(--font-weight-semibold);
}

.headerActions {
  display: flex;
  gap: var(--space-2);
  align-items: center;
  margin-left: auto;
}

.layout {
  display: flex;
  min-height: 100dvh;
}

.sidebar {
  position: fixed;
  inset: 0 auto 0 0;
  z-index: 40;
  width: var(--layout-sidebar-width);
  padding: var(--space-4);
  background-color: var(--surface-raised);
  border-right: 1px solid var(--border-default);
  /* Off-canvas by default: below the md breakpoint the sidebar IS a drawer. */
  transform: translateX(-100%);
  transition: transform var(--duration-normal) var(--ease-out);
}

.sidebarOpen {
  transform: translateX(0);
}

.scrim {
  position: fixed;
  inset: 0;
  z-index: 35;
  background-color: var(--surface-backdrop);
}

.nav {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}

.navLink {
  display: flex;
  align-items: center;
  min-height: var(--tap-target-min);
  padding: var(--space-2) var(--space-3);
  font-size: var(--font-size-sm);
  color: var(--text-muted);
  text-decoration: none;
  border-radius: var(--radius-md);
}

.navLink:hover {
  color: var(--text-primary);
  background-color: var(--surface-hover);
}

.navLinkCurrent {
  color: var(--accent-text);
  background-color: var(--accent-subtle);
}

.content {
  flex: 1;
  width: 100%;
  max-width: var(--layout-content-max);
  padding: var(--space-5) var(--space-4);
  margin: 0 auto;
}

/* Literal repeats --bp-md: from here the drawer becomes a permanent rail. */
@media (min-width: 768px) {
  .menuButton {
    display: none;
  }

  .sidebar {
    position: sticky;
    top: 0;
    height: 100dvh;
    transform: none;
  }

  .scrim {
    display: none;
  }

  .content {
    padding: var(--space-8) var(--space-6);
  }
}
```

- [ ] **Step 4: Write `AppShell.tsx`**

```tsx
import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'

import { Button } from '../Button/Button'
import { useFocusTrap } from '../useFocusTrap'
import styles from './AppShell.module.css'

export interface NavItem {
  key: string
  label: string
  to: string
  current?: boolean
}

export interface AppShellProps {
  brand: ReactNode
  nav: NavItem[]
  /** Notification bell, theme toggle, user menu — supplied by the app. */
  headerActions?: ReactNode
  children: ReactNode
}

const CONTENT_ID = 'app-content'

export function AppShell({ brand, nav, headerActions, children }: AppShellProps) {
  const [drawerOpen, setDrawerOpen] = useState(false)
  // The trap is active only while the drawer is a real overlay. Above md it is a
  // static rail and trapping focus there would be wrong.
  const drawerRef = useFocusTrap(drawerOpen)

  useEffect(() => {
    if (!drawerOpen) return
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') setDrawerOpen(false)
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [drawerOpen])

  return (
    <>
      <a className={styles.skipLink} href={`#${CONTENT_ID}`}>
        Skip to content
      </a>

      <header className={styles.header}>
        <Button
          className={styles.menuButton}
          variant="ghost"
          size="sm"
          aria-expanded={drawerOpen}
          aria-controls="app-nav"
          aria-label={drawerOpen ? 'Close navigation' : 'Open navigation'}
          onClick={() => setDrawerOpen((current) => !current)}
        >
          <span aria-hidden="true">☰</span>
        </Button>
        <span className={styles.brand}>{brand}</span>
        {headerActions != null && <div className={styles.headerActions}>{headerActions}</div>}
      </header>

      <div className={styles.layout}>
        {drawerOpen && <div className={styles.scrim} onClick={() => setDrawerOpen(false)} />}

        <aside
          id="app-nav"
          ref={(node) => {
            drawerRef.current = node
          }}
          className={[styles.sidebar, drawerOpen ? styles.sidebarOpen : null].filter(Boolean).join(' ')}
        >
          <nav className={styles.nav} aria-label="Primary">
            {nav.map((item) => (
              <a
                key={item.key}
                href={item.to}
                className={[styles.navLink, item.current === true ? styles.navLinkCurrent : null]
                  .filter(Boolean)
                  .join(' ')}
                aria-current={item.current === true ? 'page' : undefined}
                onClick={() => setDrawerOpen(false)}
              >
                {item.label}
              </a>
            ))}
          </nav>
        </aside>

        <main id={CONTENT_ID} className={styles.content}>
          {children}
        </main>
      </div>
    </>
  )
}
```

- [ ] **Step 5: Run the tests**

Run: `docker compose exec frontend pnpm vitest run src/design/AppShell`
Expected: 5 passed.

- [ ] **Step 6: Extend the barrel and commit**

```ts
export { AppShell } from './AppShell/AppShell'
export type { AppShellProps, NavItem } from './AppShell/AppShell'
```

```bash
git add frontend/src/design
git commit -m "feat: add AppShell with a focus-trapped responsive drawer"
```

---

## Task 13: The dev-only /design showcase

**Files:**
- Create: `frontend/src/pages/design/DesignShowcase.tsx`, `DesignShowcase.module.css`
- Create: `frontend/src/pages/design/DesignShowcase.test.tsx`
- Modify: `frontend/src/App.tsx`

**Interfaces:**
- Consumes: every primitive from Tasks 4–12, and `useTheme` (Task 2).
- Produces: the `/design` route, registered only when `import.meta.env.DEV` is true.

- [ ] **Step 1: Write the failing test**

```tsx
import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { ThemeProvider } from '../../theme/ThemeProvider'
import { ToastProvider } from '../../design/Toast/ToastProvider'
import { DesignShowcase } from './DesignShowcase'

describe('DesignShowcase', () => {
  it('renders a section per primitive group', () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <DesignShowcase />
        </ToastProvider>
      </ThemeProvider>,
    )
    for (const heading of ['Buttons', 'Form controls', 'Feedback', 'Data', 'Overlays']) {
      expect(screen.getByRole('heading', { name: heading })).toBeInTheDocument()
    }
  })

  it('renders every Button variant', () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <DesignShowcase />
        </ToastProvider>
      </ThemeProvider>,
    )
    for (const name of ['Primary', 'Secondary', 'Ghost', 'Danger']) {
      expect(screen.getByRole('button', { name })).toBeInTheDocument()
    }
  })
})
```

- [ ] **Step 2: Run it to confirm it fails**

Run: `docker compose exec frontend pnpm vitest run src/pages/design`
Expected: FAIL — unresolved import.

- [ ] **Step 3: Write `DesignShowcase.module.css`**

```css
.page {
  display: flex;
  flex-direction: column;
  gap: var(--space-10);
  max-width: var(--layout-content-max);
  padding: var(--space-8) var(--space-4);
  margin: 0 auto;
}

.section {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.row {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-3);
  align-items: center;
}

.grid {
  display: grid;
  gap: var(--space-4);
  grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr));
}
```

- [ ] **Step 4: Write `DesignShowcase.tsx`**

```tsx
import { useState } from 'react'

import {
  Alert,
  Badge,
  Button,
  Card,
  Checkbox,
  DropdownMenu,
  EmptyState,
  Field,
  Input,
  Modal,
  Pagination,
  Radio,
  Select,
  Skeleton,
  Spinner,
  Table,
  Tabs,
  Textarea,
  Tooltip,
  useToast,
} from '../../design'
import { ThemeToggle } from '../../theme/ThemeToggle'
import styles from './DesignShowcase.module.css'

interface DemoRow {
  id: string
  name: string
  role: string
}

const rows: DemoRow[] = [
  { id: '1', name: 'Ada Lovelace', role: 'Owner' },
  { id: '2', name: 'Grace Hopper', role: 'Admin' },
]

/**
 * The kitchen sink. Dev-only (see App.tsx): it exists so a human can look at
 * every primitive in every state and both themes at once — the check the
 * automated gates deliberately do not attempt.
 */
export function DesignShowcase() {
  const [modalOpen, setModalOpen] = useState(false)
  const [tab, setTab] = useState('overview')
  const [page, setPage] = useState(1)
  const { show } = useToast()

  return (
    <div className={styles.page}>
      <div className={styles.row}>
        <h1>Design system</h1>
        <ThemeToggle />
      </div>

      <section className={styles.section}>
        <h2>Buttons</h2>
        <div className={styles.row}>
          <Button variant="primary">Primary</Button>
          <Button variant="secondary">Secondary</Button>
          <Button variant="ghost">Ghost</Button>
          <Button variant="danger">Danger</Button>
        </div>
        <div className={styles.row}>
          <Button size="sm">Small</Button>
          <Button disabled>Disabled</Button>
          <Button loading>Loading</Button>
          <Tooltip content="Tooltips open on focus too">
            <Button>With tooltip</Button>
          </Tooltip>
        </div>
      </section>

      <section className={styles.section}>
        <h2>Form controls</h2>
        <div className={styles.grid}>
          <Field id="demo-email" label="Email" hint="We never share it." required>
            {(props) => <Input {...props} type="email" placeholder="you@example.com" />}
          </Field>
          <Field id="demo-error" label="Email" error="That address is not valid.">
            {(props) => <Input {...props} type="email" defaultValue="nope" />}
          </Field>
          <Field id="demo-select" label="Plan">
            {(props) => (
              <Select {...props}>
                <option value="basic">Basic</option>
                <option value="pro">Pro</option>
              </Select>
            )}
          </Field>
          <Field id="demo-notes" label="Notes">
            {(props) => <Textarea {...props} />}
          </Field>
          <div className={styles.row}>
            <Checkbox label="Email me" defaultChecked />
            <Radio name="demo-interval" label="Monthly" defaultChecked />
            <Radio name="demo-interval" label="Annual" />
          </div>
        </div>
      </section>

      <section className={styles.section}>
        <h2>Feedback</h2>
        <Alert tone="info">An informational message.</Alert>
        <Alert tone="success">Saved successfully.</Alert>
        <Alert tone="warning">Your card expires soon.</Alert>
        <Alert tone="danger" onRetry={() => show({ message: 'Retried', tone: 'success' })}>
          Could not load the page.
        </Alert>
        <div className={styles.row}>
          <Badge>Neutral</Badge>
          <Badge tone="accent">Accent</Badge>
          <Badge tone="success">Active</Badge>
          <Badge tone="warning">Past due</Badge>
          <Badge tone="danger">Expired</Badge>
          <Spinner />
        </div>
        <Skeleton lines={3} />
        <div className={styles.row}>
          <Button onClick={() => show({ message: 'Saved', tone: 'success' })}>Toast: success</Button>
          <Button onClick={() => show({ message: 'Something broke', tone: 'danger' })}>Toast: danger</Button>
        </div>
        <EmptyState
          title="No members yet"
          description="Invite someone to get started."
          action={{ label: 'Invite a member', onClick: () => show({ message: 'Invite sent' }) }}
        />
      </section>

      <section className={styles.section}>
        <h2>Data</h2>
        <Card title="Members" actions={<Button size="sm">Invite</Button>}>
          <Table
            caption="Members"
            columns={[
              { key: 'name', header: 'Name', cell: (row: DemoRow) => row.name },
              { key: 'role', header: 'Role', cell: (row: DemoRow) => <Badge>{row.role}</Badge> },
            ]}
            rows={rows}
            rowKey={(row) => row.id}
          />
          <Pagination page={page} pageCount={4} onChange={setPage} />
        </Card>
        <Tabs
          label="Demo sections"
          activeKey={tab}
          onChange={setTab}
          tabs={[
            { key: 'overview', label: 'Overview', content: <p>Overview panel</p> },
            { key: 'invoices', label: 'Invoices', content: <p>Invoices panel</p> },
          ]}
        />
      </section>

      <section className={styles.section}>
        <h2>Overlays</h2>
        <div className={styles.row}>
          <Button onClick={() => setModalOpen(true)}>Open modal</Button>
          <DropdownMenu
            label="Account"
            items={[
              { key: 'profile', label: 'Profile', onSelect: () => show({ message: 'Profile' }) },
              { key: 'signout', label: 'Sign out', onSelect: () => show({ message: 'Signed out' }) },
            ]}
          />
        </div>
        <Modal
          open={modalOpen}
          onClose={() => setModalOpen(false)}
          title="Confirm"
          footer={
            <>
              <Button onClick={() => setModalOpen(false)}>Cancel</Button>
              <Button variant="danger" onClick={() => setModalOpen(false)}>
                Delete
              </Button>
            </>
          }
        >
          <p>This cannot be undone.</p>
        </Modal>
      </section>
    </div>
  )
}
```

- [ ] **Step 5: Register the route, dev-only, in `App.tsx`**

Both the import and the route are guarded, so the showcase never enters a production bundle.

```tsx
import { lazy, Suspense } from 'react'

// Dev-only: guarded so neither the module nor the route reaches a production
// build. A generated product must not ship the template's kitchen sink.
const DesignShowcase = import.meta.env.DEV
  ? lazy(() => import('./pages/design/DesignShowcase').then((m) => ({ default: m.DesignShowcase })))
  : null
```

and inside `<Routes>`:

```tsx
        {DesignShowcase !== null && (
          <Route
            path="/design"
            element={
              <Suspense fallback={null}>
                <DesignShowcase />
              </Suspense>
            }
          />
        )}
```

- [ ] **Step 6: Run the tests and verify the production build excludes it**

```bash
docker compose exec frontend pnpm vitest run src/pages/design
docker compose exec frontend pnpm build
docker compose exec frontend sh -c "grep -rl 'DesignShowcase' dist || echo 'not in bundle'"
```

Expected: 2 passed; `pnpm build` succeeds; the grep prints `not in bundle`.

- [ ] **Step 7: Look at it**

Open `http://localhost:${FRONTEND_PORT}/design` and toggle the theme. This is a human check, not
an automated one: confirm nothing is illegible in either theme, focus rings are visible on every
interactive element, and the page does not scroll sideways when narrowed to 375px.

- [ ] **Step 8: Commit**

```bash
git add frontend/src/pages/design frontend/src/App.tsx
git commit -m "feat: add the dev-only /design showcase route"
```

---

## Task 14: The no-primitive-drift gate

Gate 3 of four. Written before the restyle tasks so that they are done under it.

**Files:**
- Create: `frontend/src/design/tests/no-primitive-drift.ts`
- Create: `frontend/src/design/tests/no-primitive-drift.test.ts`
- Create: `frontend/src/design/tests/fixtures/raw-control.tsx`, `fixtures/clean-page.tsx`

**Interfaces:**
- Consumes: nothing.
- Produces: `scanForRawControls(files: string[]): Violation[]`, reusing the `Violation` shape from
  Task 3 (`{ file, line, text, rule }`).

- [ ] **Step 1: Write the failing test**

```ts
import { resolve } from 'node:path'

import fg from 'fast-glob'
import { describe, expect, it } from 'vitest'

import type { Violation } from './no-hardcoded-values'
import { scanForRawControls } from './no-primitive-drift'

const pagesRoot = resolve(__dirname, '../../pages')

describe('no primitive drift', () => {
  it('pages render design-system primitives, not raw controls', async () => {
    const files = await fg(['**/*.tsx'], {
      cwd: pagesRoot,
      absolute: true,
      // The showcase demonstrates primitives; tests may render raw elements.
      ignore: ['**/*.test.tsx', '**/design/**'],
    })
    expect(scanForRawControls(files)).toEqual<Violation[]>([])
  })

  it('DELIBERATE VIOLATION: the scanner catches each raw control', () => {
    const planted = resolve(__dirname, 'fixtures/raw-control.tsx')
    const rules = scanForRawControls([planted])
      .map((v) => v.rule)
      .sort()
    expect(rules).toEqual(['raw-button', 'raw-input', 'raw-select', 'raw-table', 'raw-textarea'])
  })

  it('DELIBERATE VIOLATION: a page using primitives produces nothing', () => {
    const clean = resolve(__dirname, 'fixtures/clean-page.tsx')
    expect(scanForRawControls([clean])).toEqual([])
  })
})
```

- [ ] **Step 2: Write the fixtures**

`fixtures/raw-control.tsx`:

```tsx
export function Bad() {
  return (
    <form>
      <input type="text" />
      <textarea />
      <select>
        <option value="a">a</option>
      </select>
      <table>
        <tbody />
      </table>
      <button type="submit">Go</button>
    </form>
  )
}
```

`fixtures/clean-page.tsx`:

```tsx
import { Button, Field, Input } from '../../index'

export function Good() {
  return (
    <form>
      <Field id="x" label="X">
        {(props) => <Input {...props} />}
      </Field>
      <Button type="submit">Go</Button>
    </form>
  )
}
```

- [ ] **Step 3: Run it to confirm it fails**

Run: `docker compose exec frontend pnpm vitest run src/design/tests/no-primitive-drift.test.ts`
Expected: FAIL — unresolved import.

- [ ] **Step 4: Write `no-primitive-drift.ts`**

```ts
import { readFileSync } from 'node:fs'

import type { Violation } from './no-hardcoded-values'

/*
 * Pages orchestrate; primitives decide how a control looks and behaves. A raw
 * <input> in a page is how a design system dies — it works, it looks nearly
 * right, and it silently opts out of the label wiring, focus ring, touch target,
 * and dark theme that Field and Input provide for free.
 *
 * Only these five are checked, because these are the ones with primitives that
 * carry non-obvious behaviour. <div>, <span>, <a>, <form>, <label> stay free.
 */
const RULES: Array<{ rule: string; pattern: RegExp }> = [
  { rule: 'raw-button', pattern: /<button[\s>]/ },
  { rule: 'raw-input', pattern: /<input[\s>]/ },
  { rule: 'raw-textarea', pattern: /<textarea[\s>/]/ },
  { rule: 'raw-select', pattern: /<select[\s>]/ },
  { rule: 'raw-table', pattern: /<table[\s>]/ },
]

/** Lines carrying this marker are exempt; the reason must follow it. */
const ALLOW = /primitive-drift-exempt:/

export function scanForRawControls(files: string[]): Violation[] {
  const violations: Violation[] = []

  for (const file of files) {
    const lines = readFileSync(file, 'utf8').split('\n')
    lines.forEach((text, index) => {
      if (ALLOW.test(text)) return
      for (const { rule, pattern } of RULES) {
        if (pattern.test(text)) {
          violations.push({ file, line: index + 1, text: text.trim(), rule })
        }
      }
    })
  }

  return violations
}
```

- [ ] **Step 5: Run the test**

Run: `docker compose exec frontend pnpm vitest run src/design/tests/no-primitive-drift.test.ts`
Expected: the two DELIBERATE VIOLATION tests pass. The first test **will fail**, listing every
raw control in the existing, not-yet-restyled pages. That failure is the work list for Tasks
15–18 — record the output and move on.

- [ ] **Step 6: Temporarily quarantine the first assertion**

So the suite stays green between here and Task 18, mark the first test skipped with an explicit
note, and re-enable it in Task 18:

```ts
  // Re-enabled in Task 18, once every page is restyled onto the primitives.
  // Do NOT delete this: the whole point of the gate is that it comes back on.
  it.skip('pages render design-system primitives, not raw controls', async () => {
```

- [ ] **Step 7: Commit**

```bash
git add frontend/src/design/tests
git commit -m "test: add the primitive-drift gate, skipped until the pages are restyled"
```

---

## Restyle tasks (15–18): the conversion contract

Tasks 15–18 convert existing screens. Two of them (`LoginPage`, `RegisterPage`) are written out
in full below, because they are the templates for everything else. For the remaining screens the
plan gives an **exact conversion table** rather than an invented full-file listing: those files
will have changed by the time this plan runs (Phase 4 merges first), and a fabricated "after"
listing would be wrong in ways that are hard to notice. The table plus the end-state assertions
are the specification; the current file is the input.

**The conversion table — apply to every screen in Tasks 15–18:**

| Current markup | Replace with |
|---|---|
| `<main>` wrapper on an authenticated page | Nothing — `AppShell` supplies `<main>` (Task 18 wires it) |
| `<p><label htmlFor=…/><input …/></p>` | `<Field id label hint error required>{(props) => <Input {...props} …/>}</Field>` |
| the same with `<select>` / `<textarea>` | `Select` / `Textarea` inside the same `Field` |
| `<button type="submit" disabled={pending}>` | `<Button type="submit" variant="primary" loading={pending}>` |
| `<button type="button">` | `<Button variant="secondary">` or `variant="ghost"` for low-emphasis |
| `<p role="alert">{error}</p>` (form-level) | `<Alert tone="danger">{error}</Alert>` |
| `<p role="status">{message}</p>` | `<Alert tone="success">` or `tone="info"` as fits |
| `<ul>` of records | `<Table caption columns rows rowKey empty={<EmptyState …/>}>` |
| a bare status word (`Active`, `Past due`) | `<Badge tone=…>` |
| a page section with a heading | `<Card title=…>` |
| `status === 'loading'` rendering nothing or a bare spinner | `<Skeleton />` in the shape of the loaded content |
| `status === 'error'` rendering text | `<Alert tone="danger" onRetry={reload}>` |
| a list rendering nothing when empty | `<EmptyState title description action>` |

**Rules that apply to every conversion:**

1. **Every existing `data-testid` survives, character for character.** Move it onto the primitive
   that replaces the element. If a `data-testid` was on an element that no longer exists, put it
   on the nearest enclosing primitive.
2. **Every existing `autoComplete`, `required`, `type`, `name`, and `aria-*` value survives.**
   `Field` now owns `aria-describedby` and `aria-invalid` — remove the hand-rolled versions, keep
   everything else.
3. **The four states are explicit.** Any screen that fetches renders loading (`Skeleton`), empty
   (`EmptyState`), error (`Alert` + retry), and loaded — no screen may render blank in any of them.
4. **Run the screen's existing test file after converting.** If a test breaks on a selector, the
   conversion dropped a hook — restore it rather than editing the test. The only legitimate test
   edits are ones the *behaviour* required, and there should be none.

---

## Task 15: Restyle the authentication pages

**Files:**
- Modify: `frontend/src/pages/auth/LoginPage.tsx`, `RegisterPage.tsx`, `ForgotPasswordPage.tsx`,
  `ResetPasswordPage.tsx`, `VerifyEmailPage.tsx`
- Create: `frontend/src/pages/auth/AuthLayout.tsx`, `AuthLayout.module.css`

**Interfaces:**
- Consumes: `Alert`, `Button`, `Card`, `Field`, `Input` (Tasks 4–6).
- Produces: `AuthLayout` — `{ title: string; children: ReactNode; footer?: ReactNode }`, the
  centred single-column frame the five unauthenticated pages share.

- [ ] **Step 1: Write `AuthLayout.module.css` and `AuthLayout.tsx`**

```css
.page {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100dvh;
  padding: var(--space-4);
  background-color: var(--surface-page);
}

.panel {
  width: 100%;
  max-width: 26rem;
}

.title {
  margin-bottom: var(--space-5);
  font-size: var(--font-size-2xl);
  font-weight: var(--font-weight-semibold);
  text-align: center;
}

.form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.footer {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin-top: var(--space-5);
  font-size: var(--font-size-sm);
  text-align: center;
}
```

```tsx
import type { ReactNode } from 'react'

import { Card } from '../../design'
import styles from './AuthLayout.module.css'

/**
 * The frame the five unauthenticated screens share. Kept local to pages/auth
 * rather than promoted into design/: it encodes a product decision (one centred
 * column, brandless) rather than a reusable primitive.
 */
export function AuthLayout({
  title,
  children,
  footer,
}: {
  title: string
  children: ReactNode
  footer?: ReactNode
}) {
  return (
    <main className={styles.page}>
      <div className={styles.panel}>
        <h1 className={styles.title}>{title}</h1>
        <Card>{children}</Card>
        {footer != null && <div className={styles.footer}>{footer}</div>}
      </div>
    </main>
  )
}
```

- [ ] **Step 2: Convert `LoginPage.tsx` — the returned JSX in full**

Everything above `return (` is unchanged. Note `login-error` and `login-email`/`login-password`
ids survive; the form-level `aria-describedby` wiring is dropped because `Alert` now announces.

```tsx
  return (
    <AuthLayout
      title="Sign in"
      footer={
        <>
          <Link to="/forgot-password">Forgot your password?</Link>
          <Link to="/register">Create an account</Link>
        </>
      }
    >
      <form className={styles.form} onSubmit={handleSubmit} noValidate>
        {error !== null && (
          <Alert tone="danger" id="login-error">
            {error}
          </Alert>
        )}

        <Field id="login-email" label="Email" required>
          {(props) => (
            <Input
              {...props}
              name="email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          )}
        </Field>

        <Field id="login-password" label="Password" required>
          {(props) => (
            <Input
              {...props}
              name="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          )}
        </Field>

        <Button type="submit" variant="primary" fullWidth loading={pending}>
          {pending ? 'Signing in…' : 'Sign in'}
        </Button>

        {unverified && (
          <>
            <Button variant="secondary" fullWidth onClick={() => void handleResend()}>
              Resend the verification email
            </Button>
            {resent && (
              <Alert tone="info">If that address needs verifying, a new link is on its way.</Alert>
            )}
          </>
        )}
      </form>
    </AuthLayout>
  )
```

Imports at the top of the file become:

```tsx
import { Alert, Button, Field, Input } from '../../design'
import { AuthLayout } from './AuthLayout'
import styles from './AuthLayout.module.css'
```

`Alert` needs to accept an `id`, so widen its props in `frontend/src/design/Alert/Alert.tsx`:

```tsx
export interface AlertProps {
  id?: string
  tone?: AlertTone
  ...
}
```

and spread it onto the wrapper `<div id={id} …>`.

- [ ] **Step 3: Run the login test**

Run: `docker compose exec frontend pnpm vitest run src/pages/auth/LoginPage.test.tsx`
Expected: all pass, unchanged. A failure means a selector was dropped — restore the hook, do not
edit the test.

- [ ] **Step 4: Convert `RegisterPage.tsx` — the returned JSX in full**

The `done` early return first:

```tsx
  if (done) {
    return (
      <AuthLayout title="Check your email" footer={<Link to="/login">Back to sign in</Link>}>
        <Alert tone="success">
          We sent a verification link to {email}. The account stays inactive until the link is
          opened.
        </Alert>
      </AuthLayout>
    )
  }
```

then the form:

```tsx
  return (
    <AuthLayout title="Create an account" footer={<Link to="/login">Already have an account?</Link>}>
      <form className={styles.form} onSubmit={handleSubmit} noValidate>
        {error !== null && (
          <Alert tone="danger" id="register-error">
            {error}
          </Alert>
        )}

        <Field id="register-first-name" label="First name" required>
          {(props) => (
            <Input
              {...props}
              name="firstName"
              type="text"
              autoComplete="given-name"
              value={firstName}
              onChange={(event) => setFirstName(event.target.value)}
            />
          )}
        </Field>

        <Field id="register-last-name" label="Last name" required>
          {(props) => (
            <Input
              {...props}
              name="lastName"
              type="text"
              autoComplete="family-name"
              value={lastName}
              onChange={(event) => setLastName(event.target.value)}
            />
          )}
        </Field>

        <Field id="register-email" label="Email" required>
          {(props) => (
            <Input
              {...props}
              name="email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          )}
        </Field>

        <Field id="register-password" label="Password" required>
          {(props) => (
            <Input
              {...props}
              name="password"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          )}
        </Field>

        <Field
          id="register-organization-name"
          label="Organization name"
          required
          hint="You're naming your own organization and will become its Owner — you can rename it later in organization settings."
        >
          {(props) => (
            <Input
              {...props}
              name="organizationName"
              type="text"
              autoComplete="organization"
              value={organizationName}
              onChange={(event) => setOrganizationName(event.target.value)}
            />
          )}
        </Field>

        <Button type="submit" variant="primary" fullWidth loading={pending}>
          {pending ? 'Creating…' : 'Create account'}
        </Button>
      </form>
    </AuthLayout>
  )
```

The organization note moves from a standalone `<p id="register-org-note">` into the `Field`'s
`hint`, which is a strict improvement: it is now programmatically associated with the input it
explains rather than merely adjacent to it. If any test or e2e spec selects `#register-org-note`,
keep the id by passing `hint={<span id="register-org-note">…</span>}`.

- [ ] **Step 5: Convert the remaining three pages**

Apply the conversion table to `ForgotPasswordPage.tsx`, `ResetPasswordPage.tsx`, and
`VerifyEmailPage.tsx`. Each becomes an `AuthLayout` with a `Card` body; each form-level
`role="alert"` / `role="status"` paragraph becomes an `Alert` of the matching tone; each
label+input pair becomes a `Field`; each submit becomes `<Button type="submit" variant="primary"
fullWidth loading={pending}>`. `VerifyEmailPage`'s three outcomes (verifying, verified, failed)
map to `Skeleton`, `Alert tone="success"`, and `Alert tone="danger"` respectively.

- [ ] **Step 6: Run every auth test and the type check**

```bash
docker compose exec frontend pnpm vitest run src/pages/auth
docker compose exec frontend pnpm typecheck
docker compose exec frontend pnpm lint
```

Expected: all pass with no test file edited.

- [ ] **Step 7: Look at the pages in both themes at 375px**

Open `/login`, `/register`, `/forgot-password` at a 375px viewport in both themes. Confirm no
horizontal scroll, visible focus rings, and that the submit button is reachable without zooming.

- [ ] **Step 8: Commit**

```bash
git add frontend/src/pages/auth frontend/src/design/Alert
git commit -m "feat: restyle the authentication pages onto the design system"
```

---

## Task 16: Restyle the organization pages

**Files:**
- Modify: `frontend/src/pages/orgs/OrganizationSwitcher.tsx`, `MemberListPage.tsx`, `RoleEditorPage.tsx`
- Modify: their three `.test.tsx` files only if behaviour genuinely changed

**Interfaces:**
- Consumes: `Alert`, `Badge`, `Button`, `Card`, `EmptyState`, `Field`, `Modal`, `Select`,
  `Skeleton`, `Table` (Tasks 4–8).
- Produces: no new exports.

- [ ] **Step 1: Convert `OrganizationSwitcher.tsx` — the returned JSX in full**

```tsx
  return (
    <>
      <Card title="Active organization">
        <Field id="org-switcher" label="Active organization">
          {(props) => (
            <Select
              {...props}
              value={activeOrganization?.slug ?? ''}
              onChange={(event) => void selectOrganization(event.target.value)}
            >
              {activeOrganization === null && <option value="">Choose one…</option>}
              {memberships.map((membership) => (
                <option key={membership.slug} value={membership.slug}>
                  {membership.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </Card>

      <Card title="Your organizations">
        <Table
          caption="Your organizations"
          rows={memberships}
          rowKey={(membership) => membership.slug}
          empty={
            <EmptyState
              title="You are not a member of any organization yet"
              description="Ask an administrator to invite you, or create your own from the registration page."
            />
          }
          columns={[
            {
              key: 'name',
              header: 'Organization',
              cell: (membership) => (
                <span data-testid={`membership-${membership.slug}`}>{membership.name}</span>
              ),
            },
            { key: 'role', header: 'Role', cell: (membership) => <Badge>{membership.role}</Badge> },
            {
              key: 'actions',
              header: 'Manage',
              align: 'end',
              cell: (membership) => (
                <>
                  <Link to={`/orgs/${membership.slug}/members`}>Members</Link>
                  {' · '}
                  <Link to={`/orgs/${membership.slug}/roles`}>Roles</Link>
                </>
              ),
            },
          ]}
        />
      </Card>
    </>
  )
```

Two things to check deliberately: the `membership-<slug>` `data-testid` survives on the name
cell, and the "not a member of any organization" message — previously a `<p role="status">` — is
now an `EmptyState`. If the existing test asserts `role="status"` for it, that assertion is
testing the old presentation rather than behaviour; change it to assert the visible text, and
note the change in the commit message.

- [ ] **Step 2: Run the switcher test**

Run: `docker compose exec frontend pnpm vitest run src/pages/orgs/OrganizationSwitcher`
Expected: pass. (There is no dedicated test file for the switcher at time of writing; if none
exists, skip this step rather than inventing one — Task 21's e2e covers the flow.)

- [ ] **Step 3: Convert `MemberListPage.tsx`**

Read the current file, then apply the conversion table. The end state must satisfy all of:

- The member list is a `Table` with `caption="Members"` and an `empty` slot rendering an
  `EmptyState` titled "No members yet" with an action that opens the invite form.
- The invite form lives in a `Modal` titled "Invite a member" rather than inline, opened by a
  `Button variant="primary"` in the `Card`'s `actions` slot.
- Each member's role renders as a `Badge`; a pending invitation renders `<Badge tone="warning">Invited</Badge>`.
- Loading renders `<Skeleton lines={5} />`; a load failure renders `<Alert tone="danger" onRetry={…}>`
  wired to a real refetch, not a page reload.
- Every existing `data-testid` survives.

- [ ] **Step 4: Convert `RoleEditorPage.tsx`**

Same procedure. The end state must satisfy all of:

- The permission catalogue renders as `Checkbox` primitives grouped by permission namespace, each
  group inside a `Card` titled with the namespace.
- The role name input is a `Field` + `Input`.
- Save is `<Button type="submit" variant="primary" loading={pending}>`; delete is
  `<Button variant="danger">` behind a `Modal` confirmation titled "Delete this role?".
- A permission-denied response renders `<Alert tone="danger">` rather than a blank screen.
- Every existing `data-testid` survives.

- [ ] **Step 5: Run the org tests and the type check**

```bash
docker compose exec frontend pnpm vitest run src/pages/orgs
docker compose exec frontend pnpm typecheck
docker compose exec frontend pnpm lint
```

Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/pages/orgs
git commit -m "feat: restyle the organization, member, and role pages onto the design system"
```

---

## Task 17: Restyle the billing, home, and notification screens

**Files:**
- Modify: `frontend/src/pages/billing/BillingPage.tsx`, `CheckoutReturnPage.tsx`
- Modify: `frontend/src/pages/HomePage.tsx`
- Modify: `frontend/src/notifications/NotificationBell.tsx` (created by Phase 4)
- Modify: `frontend/src/pages/notifications/PreferencesPage.tsx` (created by Phase 4)

**Interfaces:**
- Consumes: every primitive, plus `useToast` (Task 11).
- Produces: no new exports.

- [ ] **Step 1: Convert `HomePage.tsx` — the returned JSX in full**

The `<main>` and the "Sign out" button both move out: `AppShell` (Task 18) owns the main region
and the user menu. `HomePage` becomes content only.

```tsx
  return (
    <>
      <h1>System status</h1>
      <p data-testid="signed-in-as">Signed in as {user?.email ?? 'nobody'}</p>

      <Card title="Overall" actions={<Badge tone={badgeTone}>{overall}</Badge>}>
        <span data-testid="overall-status" className="sr-only">
          {overall}
        </span>

        {status === 'loading' && <Skeleton lines={3} />}

        {status === 'error' && (
          <Alert tone="danger" onRetry={load}>
            Could not reach the health endpoint.
          </Alert>
        )}

        {status === 'loaded' && report !== null && (
          <Table
            caption="Component health"
            rows={(Object.keys(report.components) as Array<keyof HealthReport['components']>).map(
              (name) => ({ name, up: report.components[name] }),
            )}
            rowKey={(row) => row.name}
            columns={[
              { key: 'name', header: 'Component', cell: (row) => row.name },
              {
                key: 'state',
                header: 'State',
                align: 'end',
                cell: (row) => (
                  <span data-testid={`component-${row.name}`}>
                    <Badge tone={row.up ? 'success' : 'danger'}>{row.up ? 'up' : 'down'}</Badge>
                  </span>
                ),
              },
            ]}
          />
        )}
      </Card>
    </>
  )
```

Three supporting changes in the same file:

1. Extract the `useEffect` body into a `load` callback so `Alert`'s `onRetry` can call it:

```tsx
  const load = useCallback(() => {
    setStatus('loading')
    fetchHealth()
      .then((result) => {
        setReport(result)
        setStatus('loaded')
      })
      .catch(() => setStatus('error'))
  }, [])

  useEffect(() => {
    let cancelled = false
    setStatus('loading')
    fetchHealth()
      .then((result) => {
        if (cancelled) return
        setReport(result)
        setStatus('loaded')
      })
      .catch(() => {
        if (cancelled) return
        setStatus('error')
      })
    return () => {
      cancelled = true
    }
  }, [])
```

The mount effect keeps its own cancellation guard; `load` is the user-initiated retry and does
not need one, because a retry that resolves after unmount sets state on a dead component only if
the user navigated away mid-retry — guard it the same way if lint complains.

2. Derive the badge tone:

```tsx
  const badgeTone = status === 'error' ? 'danger' : report?.healthy === true ? 'success' : 'warning'
```

3. The `overall-status` testid moves onto an `sr-only` span so the e2e selector survives while
the visible presentation becomes the `Badge`. **Verify this against `frontend/e2e/health.spec.ts`
before committing** — if that spec asserts visibility rather than text content, put the testid on
the `Badge` wrapper instead.

- [ ] **Step 2: Run the home test and the health e2e**

```bash
docker compose exec frontend pnpm vitest run src/App.test.tsx
cd frontend && pnpm exec playwright test e2e/health.spec.ts
```

Expected: both pass.

- [ ] **Step 3: Convert `BillingPage.tsx`**

Read the current file and apply the conversion table. The end state must satisfy all of:

- The page is a `Tabs` with three panels: `Overview` (current plan, status, period end, the
  change/cancel actions), `Payments`, and `Invoices`.
- The subscription status renders as a `Badge`: `active` → `success`, `trialing` → `accent`,
  `past_due` → `warning`, `expired`/`canceled` → `danger`.
- Plan selection renders as a `Card` per plan with a `Button variant="primary"`; the currently
  active plan's button is disabled and labelled "Current plan".
- Cancel opens a `Modal` titled "Cancel your subscription?" with the at-period-end vs immediate
  choice as two `Radio` primitives, and a `Button variant="danger"` to confirm. A destructive
  irreversible action must not be a single unconfirmed click.
- Payments and invoices render as `Table`s with `empty` slots ("No payments yet" / "No invoices
  yet"), each with `align: 'end'` on the amount column.
- Loading renders `Skeleton`; failure renders `Alert tone="danger"` with a working retry.
- A successful change/cancel fires `useToast().show({ message, tone: 'success' })`.
- Every existing `data-testid` survives — `frontend/e2e/billing.spec.ts` depends on them.

- [ ] **Step 4: Convert `CheckoutReturnPage.tsx`**

Its three states become: verifying → `Skeleton` plus an `Alert tone="info"` saying the payment is
being confirmed; success → `Alert tone="success"` and a `Button variant="primary"` back to
billing; failure → `Alert tone="danger"` with a retry that re-calls verify. Keep every testid.

- [ ] **Step 5: Convert the Phase 4 notification screens**

`NotificationBell.tsx` — the trigger becomes `<Button variant="ghost">` with the unread count as
`<Badge tone="danger">`; the panel becomes a `DropdownMenu`-styled list, or, if the existing
implementation needs richer rows than `MenuItem` allows, a `Card` in a positioned container with
the same Escape-closes / click-outside-closes / focus-returns behaviour the `DropdownMenu` has.
The empty case renders `<EmptyState title="You're all caught up" />`.

`PreferencesPage.tsx` — the category × channel matrix becomes a `Table` whose cells hold
`Checkbox` primitives, wrapped in a `Card` titled "Notification preferences"; save becomes
`<Button variant="primary" loading={pending}>` and a successful save fires a success toast.

- [ ] **Step 6: Run the full frontend suite**

```bash
docker compose exec frontend pnpm test
docker compose exec frontend pnpm typecheck
docker compose exec frontend pnpm lint
```

Expected: all pass.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/pages frontend/src/notifications
git commit -m "feat: restyle the billing, home, and notification screens onto the design system"
```

---

## Task 18: Wire the AppShell and re-enable the primitive-drift gate

The task that turns a pile of restyled pages into an application.

**Files:**
- Modify: `frontend/src/App.tsx`
- Create: `frontend/src/layout/AuthenticatedLayout.tsx`, `AuthenticatedLayout.test.tsx`
- Modify: `frontend/src/design/tests/no-primitive-drift.test.ts`

**Interfaces:**
- Consumes: `AppShell` (Task 12), `DropdownMenu` (Task 9), `ThemeToggle` (Task 2),
  `useAuth`, `usePermission`, and Phase 4's `NotificationBell`.
- Produces: `AuthenticatedLayout` — zero props, renders `AppShell` around a React Router
  `<Outlet />`.

- [ ] **Step 1: Write the failing test**

```tsx
import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { ThemeProvider } from '../theme/ThemeProvider'
import { AuthenticatedLayout } from './AuthenticatedLayout'

vi.mock('../auth/AuthProvider', () => ({
  useAuth: () => ({
    user: { email: 'ada@example.com' },
    memberships: [{ slug: 'acme', name: 'Acme', role: 'Owner' }],
    activeOrganization: { slug: 'acme', name: 'Acme' },
    logout: vi.fn(),
  }),
}))

vi.mock('../auth/usePermission', () => ({ usePermission: () => true }))

function renderAt(path: string) {
  return render(
    <ThemeProvider>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route element={<AuthenticatedLayout />}>
            <Route path="/" element={<p>home content</p>} />
            <Route path="/orgs" element={<p>orgs content</p>} />
          </Route>
        </Routes>
      </MemoryRouter>
    </ThemeProvider>,
  )
}

describe('AuthenticatedLayout', () => {
  it('renders the routed child inside the shell', () => {
    renderAt('/')
    expect(screen.getByRole('main')).toHaveTextContent('home content')
  })

  it('marks the nav item matching the current route as current', () => {
    renderAt('/orgs')
    expect(screen.getByRole('link', { name: 'Organizations' })).toHaveAttribute('aria-current', 'page')
  })

  it('shows the signed-in user and a theme toggle in the header', () => {
    renderAt('/')
    expect(screen.getByTestId('theme-toggle')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /ada@example.com/ })).toBeInTheDocument()
  })

  it('hides billing navigation from a user without the permission', () => {
    vi.doMock('../auth/usePermission', () => ({ usePermission: () => false }))
    renderAt('/')
    // Route protection is the backend's job; this is a UX affordance only.
    expect(screen.queryByRole('link', { name: 'Billing' })).not.toBeInTheDocument()
  })
})
```

- [ ] **Step 2: Run it to confirm it fails**

Run: `docker compose exec frontend pnpm vitest run src/layout`
Expected: FAIL — unresolved import.

- [ ] **Step 3: Write `AuthenticatedLayout.tsx`**

```tsx
import { Outlet, useLocation, useNavigate } from 'react-router'

import { useAuth } from '../auth/AuthProvider'
import { usePermission } from '../auth/usePermission'
import { AppShell, DropdownMenu } from '../design'
import type { NavItem } from '../design'
import { NotificationBell } from '../notifications/NotificationBell'
import { ThemeToggle } from '../theme/ThemeToggle'

export function AuthenticatedLayout() {
  const { user, activeOrganization, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const canViewBilling = usePermission('billing.view')

  const slug = activeOrganization?.slug
  const items: NavItem[] = [
    { key: 'home', label: 'Overview', to: '/' },
    { key: 'orgs', label: 'Organizations', to: '/orgs' },
    ...(slug === undefined
      ? []
      : [
          { key: 'members', label: 'Members', to: `/orgs/${slug}/members` },
          { key: 'roles', label: 'Roles', to: `/orgs/${slug}/roles` },
          // Hiding this is a UX affordance. The backend enforces billing.view
          // regardless of what the navigation shows.
          ...(canViewBilling ? [{ key: 'billing', label: 'Billing', to: `/orgs/${slug}/billing` }] : []),
        ]),
  ]

  const nav = items.map((item) => ({ ...item, current: item.to === location.pathname }))

  return (
    <AppShell
      brand={activeOrganization?.name ?? 'Application'}
      nav={nav}
      headerActions={
        <>
          <NotificationBell />
          <ThemeToggle />
          <DropdownMenu
            label={user?.email ?? 'Account'}
            items={[
              { key: 'orgs', label: 'Switch organization', onSelect: () => void navigate('/orgs') },
              { key: 'prefs', label: 'Notification preferences', onSelect: () => void navigate('/notifications/preferences') },
              { key: 'signout', label: 'Sign out', onSelect: () => void logout() },
            ]}
          />
        </>
      }
    >
      <Outlet />
    </AppShell>
  )
}
```

- [ ] **Step 4: Restructure `App.tsx` to nest the protected routes under the layout**

The five auth routes stay outside the shell — they have no navigation to show. Every protected
route moves inside a single `ProtectedRoute` + `AuthenticatedLayout` pair, which also removes the
seven repeated `<ProtectedRoute>` wrappers.

```tsx
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/verify" element={<VerifyEmailPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />

        <Route
          element={
            <ProtectedRoute>
              <AuthenticatedLayout />
            </ProtectedRoute>
          }
        >
          <Route path="/" element={<HomePage />} />
          <Route path="/orgs" element={<OrganizationSwitcher />} />
          <Route path="/orgs/:slug/members" element={<MemberListPage />} />
          <Route path="/orgs/:slug/roles" element={<RoleEditorPage />} />
          <Route path="/orgs/:slug/billing" element={<BillingPage />} />
          <Route path="/orgs/:slug/billing/return" element={<CheckoutReturnPage />} />
          <Route path="/notifications/preferences" element={<PreferencesPage />} />
        </Route>

        {DesignShowcase !== null && (
          <Route
            path="/design"
            element={
              <Suspense fallback={null}>
                <DesignShowcase />
              </Suspense>
            }
          />
        )}
      </Routes>
```

`ProtectedRoute` currently takes `children`. Confirm it renders them as-is; if it requires a
single element it already does, and `<AuthenticatedLayout />` satisfies that.

- [ ] **Step 5: Re-enable the primitive-drift gate**

In `frontend/src/design/tests/no-primitive-drift.test.ts`, change `it.skip(` back to `it(` and
delete the "Re-enabled in Task 18" comment.

- [ ] **Step 6: Run it and fix every violation it reports**

Run: `docker compose exec frontend pnpm vitest run src/design/tests/no-primitive-drift.test.ts`
Expected: 3 passed. Each reported violation is a raw control a restyle task missed — convert it
to the primitive. Do **not** add `primitive-drift-exempt:` to make it pass; the marker exists for
genuine cases (a `<button>` inside a primitive's own implementation), not for skipped work.

- [ ] **Step 7: Run the full gate**

```bash
docker compose exec frontend pnpm test
docker compose exec frontend pnpm typecheck
docker compose exec frontend pnpm lint
cd frontend && pnpm test:e2e
```

Expected: all pass. The identity and billing e2e specs exercise the new shell for the first time;
if a spec fails on a selector, the restyle dropped a testid — restore it.

- [ ] **Step 8: Commit**

```bash
git add frontend/src/App.tsx frontend/src/layout frontend/src/design/tests
git commit -m "feat: wire the AppShell around protected routes and re-enable the primitive-drift gate"
```

---

## Task 19: Website global styles, primitives, and chrome

The Astro site shares the token file, not the components. Astro cannot import React without a
renderer integration, and a marketing button and an application button have genuinely different
jobs — duplication is bounded to five small components and the tokens keep them identical.

**Files:**
- Create: `website/src/styles/reset.css`, `global.css`
- Create: `website/src/components/Button.astro`, `Card.astro`, `Badge.astro`, `Container.astro`,
  `Section.astro`, `SiteHeader.astro`, `SiteFooter.astro`, `ThemeToggle.astro`
- Modify: `website/src/layouts/Base.astro`

**Interfaces:**
- Consumes: `website/src/styles/tokens.generated.css` (Task 1).
- Produces:
  - `Base.astro` — props `{ title: string; description?: string; ogImage?: string }`
  - `Button.astro` — props `{ href: string; variant?: 'primary' | 'secondary'; size?: 'sm' | 'md' }`
  - `Card.astro` — props `{ title?: string; href?: string }`
  - `Badge.astro` — props `{ tone?: 'neutral' | 'accent' | 'success' }`
  - `Container.astro` — props `{ width?: 'content' | 'prose' }`
  - `Section.astro` — props `{ title?: string; lead?: string; id?: string }`

- [ ] **Step 1: Write `website/src/styles/reset.css`**

Identical in intent to the frontend reset. Copy `frontend/src/styles/reset.css` verbatim — it
contains no app-specific rules, and the drift risk is acceptable because it never changes. Add
this comment at the top:

```css
/* Kept in step with frontend/src/styles/reset.css by hand. Unlike the tokens,
   this file carries no design decisions, so divergence is harmless and a sync
   script would be ceremony. */
```

- [ ] **Step 2: Write `website/src/styles/global.css`**

```css
@import './tokens.generated.css';
@import './reset.css';

body {
  background-color: var(--surface-page);
  color: var(--text-primary);
  font-family: var(--font-family-sans);
  font-size: var(--font-size-md);
  line-height: var(--line-height-normal);
}

h1 {
  font-size: var(--font-size-3xl);
  font-weight: var(--font-weight-semibold);
  line-height: var(--line-height-tight);
}

h2 {
  font-size: var(--font-size-2xl);
  font-weight: var(--font-weight-semibold);
  line-height: var(--line-height-tight);
}

h3 {
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-semibold);
}

a {
  color: var(--accent-text);
  text-underline-offset: 2px;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
  border: 0;
}

/* Markdown rendered from a content collection. Scoped so it never leaks into
   the marketing layouts, which set their own rhythm. */
.prose {
  max-width: var(--layout-prose-max);
  line-height: var(--line-height-relaxed);
}

.prose > * + * {
  margin-top: var(--space-4);
}

.prose h2 {
  margin-top: var(--space-10);
}

.prose h3 {
  margin-top: var(--space-8);
}

.prose ul,
.prose ol {
  padding-left: var(--space-6);
}

.prose li + li {
  margin-top: var(--space-2);
}

.prose blockquote {
  padding-left: var(--space-4);
  color: var(--text-muted);
  border-left: 3px solid var(--border-strong);
}

.prose pre {
  padding: var(--space-4);
  overflow-x: auto;
  background-color: var(--surface-sunken);
  border-radius: var(--radius-md);
}

.prose img {
  border-radius: var(--radius-md);
}
```

- [ ] **Step 3: Write the five marketing primitives**

`Container.astro`:

```astro
---
interface Props {
  width?: 'content' | 'prose'
}
const { width = 'content' } = Astro.props
---

<div class:list={['container', width]}>
  <slot />
</div>

<style>
  .container {
    width: 100%;
    padding-inline: var(--space-4);
    margin-inline: auto;
  }

  .content {
    max-width: var(--layout-content-max);
  }

  .prose {
    max-width: var(--layout-prose-max);
  }

  /* Literal repeats --bp-md. */
  @media (min-width: 768px) {
    .container {
      padding-inline: var(--space-6);
    }
  }
</style>
```

`Section.astro`:

```astro
---
import Container from './Container.astro'

interface Props {
  title?: string
  lead?: string
  id?: string
}
const { title, lead, id } = Astro.props
---

<section id={id} class="section">
  <Container>
    {title && <h2 class="title">{title}</h2>}
    {lead && <p class="lead">{lead}</p>}
    <slot />
  </Container>
</section>

<style>
  .section {
    padding-block: var(--space-12);
  }

  .title {
    text-align: center;
  }

  .lead {
    max-width: var(--layout-prose-max);
    margin-block: var(--space-3) var(--space-8);
    margin-inline: auto;
    color: var(--text-muted);
    text-align: center;
  }
</style>
```

`Button.astro`:

```astro
---
interface Props {
  href: string
  variant?: 'primary' | 'secondary'
  size?: 'sm' | 'md'
}
const { href, variant = 'primary', size = 'md' } = Astro.props
---

<a href={href} class:list={['button', variant, size]}>
  <slot />
</a>

<style>
  .button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-height: var(--tap-target-min);
    padding: var(--space-3) var(--space-5);
    font-size: var(--font-size-sm);
    font-weight: var(--font-weight-medium);
    text-decoration: none;
    border: 1px solid transparent;
    border-radius: var(--radius-md);
  }

  .sm {
    padding: var(--space-2) var(--space-3);
    font-size: var(--font-size-xs);
  }

  .primary {
    color: var(--text-on-accent);
    background-color: var(--accent);
  }

  .primary:hover {
    background-color: var(--accent-hover);
  }

  .secondary {
    color: var(--text-primary);
    background-color: var(--surface-raised);
    border-color: var(--border-strong);
  }

  .secondary:hover {
    background-color: var(--surface-hover);
  }
</style>
```

`Card.astro`:

```astro
---
interface Props {
  title?: string
  href?: string
}
const { title, href } = Astro.props
const Tag = href ? 'a' : 'div'
---

<Tag href={href} class="card">
  {title && <h3 class="title">{title}</h3>}
  <slot />
</Tag>

<style>
  .card {
    display: block;
    padding: var(--space-5);
    color: inherit;
    text-decoration: none;
    background-color: var(--surface-raised);
    border: 1px solid var(--border-default);
    border-radius: var(--radius-lg);
  }

  a.card:hover {
    border-color: var(--border-strong);
    box-shadow: var(--shadow-md);
  }

  .title {
    margin-bottom: var(--space-2);
  }
</style>
```

`Badge.astro`:

```astro
---
interface Props {
  tone?: 'neutral' | 'accent' | 'success'
}
const { tone = 'neutral' } = Astro.props
---

<span class:list={['badge', tone]}><slot /></span>

<style>
  .badge {
    display: inline-flex;
    padding: var(--space-1) var(--space-2);
    font-size: var(--font-size-xs);
    font-weight: var(--font-weight-medium);
    border-radius: var(--radius-full);
  }

  .neutral {
    color: var(--text-muted);
    background-color: var(--surface-sunken);
  }

  .accent {
    color: var(--accent-text);
    background-color: var(--accent-subtle);
  }

  .success {
    color: var(--success-text);
    background-color: var(--success-subtle);
  }
</style>
```

- [ ] **Step 4: Write `ThemeToggle.astro`**

No framework here — a few lines of inline script, matching the React toggle's storage key so the
two applications agree on the user's choice within one origin.

```astro
<button type="button" id="theme-toggle" aria-label="Switch theme">
  <span aria-hidden="true" data-theme-icon>☾</span>
</button>

<style>
  button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: var(--tap-target-min);
    min-height: var(--tap-target-min);
    color: var(--text-muted);
    cursor: pointer;
    background: none;
    border: 1px solid transparent;
    border-radius: var(--radius-md);
  }

  button:hover {
    color: var(--text-primary);
    background-color: var(--surface-hover);
  }
</style>

<script is:inline>
  ;(function () {
    var button = document.getElementById('theme-toggle')
    var icon = button && button.querySelector('[data-theme-icon]')
    if (!button || !icon) return

    function resolved() {
      var explicit = document.documentElement.getAttribute('data-theme')
      if (explicit === 'light' || explicit === 'dark') return explicit
      return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
    }

    function paint() {
      var current = resolved()
      icon.textContent = current === 'dark' ? '☀' : '☾'
      button.setAttribute('aria-label', 'Switch to ' + (current === 'dark' ? 'light' : 'dark') + ' theme')
    }

    button.addEventListener('click', function () {
      var next = resolved() === 'dark' ? 'light' : 'dark'
      document.documentElement.setAttribute('data-theme', next)
      try {
        // Same key as the React app's THEME_STORAGE_KEY, so a visitor who
        // chooses a theme on the site keeps it when they open the app.
        window.localStorage.setItem('app-theme', next)
      } catch (e) {
        /* storage blocked: the choice simply will not survive navigation */
      }
      paint()
    })

    paint()
  })()
</script>
```

- [ ] **Step 5: Write `SiteHeader.astro` and `SiteFooter.astro`**

`SiteHeader.astro`:

```astro
---
import Button from './Button.astro'
import Container from './Container.astro'
import ThemeToggle from './ThemeToggle.astro'

const appUrl = import.meta.env.PUBLIC_APP_URL ?? 'http://localhost:5173'

const links = [
  { href: '/features', label: 'Features' },
  { href: '/pricing', label: 'Pricing' },
  { href: '/blog', label: 'Blog' },
  { href: '/resources', label: 'Resources' },
]

const path = Astro.url.pathname
---

<header class="header">
  <Container>
    <div class="bar">
      <a href="/" class="brand">Project Template</a>

      <nav class="nav" aria-label="Primary">
        {
          links.map((link) => (
            <a
              href={link.href}
              aria-current={path === link.href || path.startsWith(link.href + '/') ? 'page' : undefined}
            >
              {link.label}
            </a>
          ))
        }
      </nav>

      <div class="actions">
        <ThemeToggle />
        <Button href="/login" variant="secondary" size="sm" data-testid="login-entry">Sign in</Button>
        <Button href="/register" size="sm" data-testid="register-entry">Get started</Button>
      </div>
    </div>
  </Container>
</header>

<style>
  .header {
    position: sticky;
    top: 0;
    z-index: 30;
    background-color: var(--surface-raised);
    border-bottom: 1px solid var(--border-default);
  }

  .bar {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-3);
    align-items: center;
    padding-block: var(--space-3);
  }

  .brand {
    font-weight: var(--font-weight-semibold);
    color: var(--text-primary);
    text-decoration: none;
  }

  .nav {
    display: flex;
    gap: var(--space-4);
    order: 3;
    width: 100%;
    overflow-x: auto;
    font-size: var(--font-size-sm);
  }

  .nav a {
    padding-block: var(--space-2);
    color: var(--text-muted);
    text-decoration: none;
    white-space: nowrap;
  }

  .nav a[aria-current='page'] {
    color: var(--accent-text);
  }

  .actions {
    display: flex;
    gap: var(--space-2);
    align-items: center;
    margin-left: auto;
  }

  /* Literal repeats --bp-md: the nav rejoins the bar once there is room. */
  @media (min-width: 768px) {
    .nav {
      order: 0;
      width: auto;
      margin-left: var(--space-6);
      overflow-x: visible;
    }
  }
</style>
```

The `login-entry` and `register-entry` testids move here from `index.astro`. **`Button.astro`
must forward arbitrary attributes for that to work** — add `const { href, variant = 'primary',
size = 'md', ...rest } = Astro.props` and spread `{...rest}` onto the `<a>`, widening `Props`
with `[key: string]: unknown`.

`SiteFooter.astro`:

```astro
---
import Container from './Container.astro'

const columns = [
  {
    heading: 'Product',
    links: [
      { href: '/features', label: 'Features' },
      { href: '/pricing', label: 'Pricing' },
    ],
  },
  {
    heading: 'Resources',
    links: [
      { href: '/blog', label: 'Blog' },
      { href: '/resources', label: 'Resources' },
      { href: '/faq', label: 'FAQ' },
      { href: '/rss.xml', label: 'RSS' },
    ],
  },
  {
    heading: 'Company',
    links: [
      { href: '/about', label: 'About' },
      { href: '/contact', label: 'Contact' },
    ],
  },
  {
    heading: 'Legal',
    links: [
      { href: '/privacy', label: 'Privacy' },
      { href: '/terms', label: 'Terms' },
    ],
  },
]

const year = new Date().getFullYear()
---

<footer class="footer">
  <Container>
    <div class="columns">
      {
        columns.map((column) => (
          <div>
            <h2 class="heading">{column.heading}</h2>
            <ul>
              {column.links.map((link) => (
                <li>
                  <a href={link.href}>{link.label}</a>
                </li>
              ))}
            </ul>
          </div>
        ))
      }
    </div>
    <p class="legal">© {year} Project Template. Replace this with the product's own details.</p>
  </Container>
</footer>

<style>
  .footer {
    padding-block: var(--space-12) var(--space-8);
    margin-top: var(--space-16);
    background-color: var(--surface-sunken);
    border-top: 1px solid var(--border-default);
  }

  .columns {
    display: grid;
    gap: var(--space-8);
    grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr));
  }

  .heading {
    margin-bottom: var(--space-3);
    font-size: var(--font-size-sm);
    font-weight: var(--font-weight-semibold);
  }

  ul {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    list-style: none;
  }

  a {
    font-size: var(--font-size-sm);
    color: var(--text-muted);
    text-decoration: none;
  }

  a:hover {
    color: var(--text-primary);
  }

  .legal {
    margin-top: var(--space-10);
    font-size: var(--font-size-xs);
    color: var(--text-muted);
  }
</style>
```

- [ ] **Step 6: Rewrite `Base.astro`**

```astro
---
import SiteFooter from '../components/SiteFooter.astro'
import SiteHeader from '../components/SiteHeader.astro'
import '../styles/global.css'

interface Props {
  title: string
  description?: string
  ogImage?: string
}

const {
  title,
  description = 'Replace this with the product’s own description.',
  ogImage,
} = Astro.props

const siteUrl = import.meta.env.PUBLIC_SITE_URL ?? 'http://localhost:4321'
const canonical = new URL(Astro.url.pathname, siteUrl).toString()
---

<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{title}</title>
    <meta name="description" content={description} />
    <link rel="canonical" href={canonical} />
    <link rel="alternate" type="application/rss+xml" title="Blog" href="/rss.xml" />

    <meta property="og:title" content={title} />
    <meta property="og:description" content={description} />
    <meta property="og:url" content={canonical} />
    <meta property="og:type" content="website" />
    {ogImage && <meta property="og:image" content={new URL(ogImage, siteUrl).toString()} />}
    <meta name="twitter:card" content="summary_large_image" />

    <!-- Runs before first paint so the page never flashes the wrong theme.
         Mirrors frontend/src/theme/theme-init.ts; same storage key. -->
    <script is:inline>
      ;(function () {
        try {
          var stored = window.localStorage.getItem('app-theme')
          if (stored === 'light' || stored === 'dark') {
            document.documentElement.setAttribute('data-theme', stored)
          }
        } catch (e) {
          /* storage blocked: fall back to prefers-color-scheme */
        }
      })()
    </script>
  </head>
  <body>
    <a href="#main" class="skip">Skip to content</a>
    <SiteHeader />
    <main id="main">
      <slot />
    </main>
    <SiteFooter />

    <style>
      .skip {
        position: absolute;
        left: var(--space-2);
        z-index: 80;
        padding: var(--space-2) var(--space-3);
        background-color: var(--surface-raised);
        border-radius: var(--radius-md);
        transform: translateY(-200%);
      }

      .skip:focus {
        transform: translateY(var(--space-2));
      }
    </style>
  </body>
</html>
```

- [ ] **Step 7: Check and build**

```bash
docker compose exec website pnpm check
docker compose exec website pnpm build
```

Expected: both pass. `astro check` will flag any page still passing props `Base` no longer
accepts.

- [ ] **Step 8: Commit**

```bash
git add website/src/styles website/src/components website/src/layouts
git commit -m "feat: add website global styles, marketing primitives, and site chrome"
```

---

## Task 20: Restyle the existing website pages

**Files:**
- Modify: `website/src/pages/index.astro`, `pricing.astro`, `login.astro`, `register.astro`

**Interfaces:**
- Consumes: every component from Task 19.
- Produces: no new exports.

- [ ] **Step 1: Rewrite `index.astro`**

The `app-link` testid survives. `login-entry` and `register-entry` now live in `SiteHeader`, so
they must **not** be duplicated here — a duplicated testid makes a Playwright strict-mode locator
throw. Verify with `grep -rn "login-entry\|register-entry" frontend/e2e website/src` before
committing.

```astro
---
import Base from '../layouts/Base.astro'
import Button from '../components/Button.astro'
import Card from '../components/Card.astro'
import Container from '../components/Container.astro'
import Section from '../components/Section.astro'

const appUrl = import.meta.env.PUBLIC_APP_URL ?? 'http://localhost:5173'

const highlights = [
  {
    title: 'Authentication and organizations',
    body: 'Registration, email verification, roles, and permissions enforced in the backend.',
  },
  {
    title: 'Billing that works',
    body: 'Plans, subscriptions, entitlements, prorated changes, and signed webhooks.',
  },
  {
    title: 'Notifications',
    body: 'One event fans out to in-app and email, gated by per-user preferences.',
  },
]
---

<Base
  title="Project Template"
  description="Replace this page with the product's own positioning. This placeholder ships with the template."
>
  <section class="hero">
    <Container width="prose">
      <h1>Build the product, not the plumbing.</h1>
      <p class="lead">
        Replace this copy with the product's own positioning. Everything below is a placeholder a
        new project is expected to rewrite.
      </p>
      <div class="actions">
        <Button href="/register">Get started</Button>
        <Button href={appUrl} variant="secondary" data-testid="app-link">Open the application</Button>
      </div>
    </Container>
  </section>

  <Section title="What comes in the box">
    <div class="grid">
      {highlights.map((item) => <Card title={item.title}>{item.body}</Card>)}
    </div>
  </Section>
</Base>

<style>
  .hero {
    padding-block: var(--space-16);
    text-align: center;
  }

  .lead {
    margin-block: var(--space-4) var(--space-8);
    font-size: var(--font-size-lg);
    color: var(--text-muted);
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-3);
    justify-content: center;
  }

  .grid {
    display: grid;
    gap: var(--space-4);
    grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr));
  }
</style>
```

- [ ] **Step 2: Restyle `pricing.astro`**

Keep the entire frontmatter — the build-time fetch, the `try`/`catch` degradation, and the
grouping logic are load-bearing and must not be touched. Only the template and styles change:

- Wrap in `Base` with `title="Pricing"` and a real description.
- Each plan group renders as a `Card` in a responsive grid
  (`grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr))`).
- The monthly/annual choice renders as two `<label><input type="radio">` controls styled from
  tokens (Astro has no `Radio` primitive and does not need one for a single use).
- Entitlements render as a `<ul>` inside each card.
- The recommended plan gets `<Badge tone="accent">Most popular</Badge>`.
- The empty case (backend unreachable at build time) renders a centred message, not a blank grid.
- Preserve every existing `data-testid` — `frontend/e2e/billing.spec.ts` reads this page.

- [ ] **Step 3: Restyle `login.astro` and `register.astro`**

These are redirect entry points into the React app. Each becomes a `Base` page with a `Container
width="prose"`, a short heading, and a `Button` to the app URL — plus the existing redirect
behaviour untouched.

- [ ] **Step 4: Check, build, and verify no duplicate testids**

```bash
docker compose exec website pnpm check
docker compose exec website pnpm build
grep -rn "data-testid" website/src | sort
```

Expected: check and build pass; each testid appears exactly once across the site.

- [ ] **Step 5: Commit**

```bash
git add website/src/pages
git commit -m "feat: restyle the existing website pages onto the design system"
```

---

## Task 21: Content collections — blog, resources, and RSS

**Files:**
- Create: `website/src/content.config.ts`
- Create: `website/src/content/blog/2026-01-15-placeholder-launch.md`, `2026-02-02-placeholder-engineering-notes.md`
- Create: `website/src/content/resources/placeholder-getting-started.md`, `placeholder-security-overview.md`
- Create: `website/src/pages/blog/index.astro`, `website/src/pages/blog/[slug].astro`
- Create: `website/src/pages/resources/index.astro`, `website/src/pages/resources/[slug].astro`
- Create: `website/src/pages/rss.xml.ts`
- Modify: `website/package.json`, `website/astro.config.mjs`

**Interfaces:**
- Consumes: `Base`, `Card`, `Container`, `Section`, `Badge` (Task 19).
- Produces: the `blog` and `resources` collections and their route pairs.

- [ ] **Step 1: Add `@astrojs/rss`**

```bash
docker compose exec website pnpm add @astrojs/rss
docker compose build website && docker compose up -d website --force-recreate -V
```

The recreate with `-V` is required for the same reason the backend needs it: a plain `up -d`
reuses the previous container's anonymous `node_modules` volume and the new package is missing.

- [ ] **Step 2: Write `website/src/content.config.ts`**

```ts
import { glob } from 'astro/loaders'
import { defineCollection, z } from 'astro:content'

/*
 * Schema-validated frontmatter. A malformed post fails `astro check` and the
 * build rather than rendering a half-empty card — which is the whole reason to
 * use a collection instead of a folder of files.
 */
const blog = defineCollection({
  loader: glob({ base: './src/content/blog', pattern: '**/*.md' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    pubDate: z.coerce.date(),
    author: z.string(),
    tags: z.array(z.string()).default([]),
    draft: z.boolean().default(false),
  }),
})

const resources = defineCollection({
  loader: glob({ base: './src/content/resources', pattern: '**/*.md' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    category: z.string(),
    order: z.number().default(0),
    draft: z.boolean().default(false),
  }),
})

export const collections = { blog, resources }
```

- [ ] **Step 3: Write the four placeholder entries**

`website/src/content/blog/2026-01-15-placeholder-launch.md`:

```markdown
---
title: 'PLACEHOLDER: Announcing the thing'
description: 'A placeholder post shipped with the template. Delete it and write your own.'
pubDate: 2026-01-15
author: 'Placeholder Author'
tags: ['announcement']
---

This post exists so the blog index, the detail route, the tag filter, and the RSS feed all have
something real to render. **Delete this file** and write your own posts.

## What to replace

Everything. The frontmatter schema is in `src/content.config.ts` — that is the contract your
posts must satisfy.

## Formatting

Standard Markdown. Headings, lists, `code`, and blockquotes are all styled from the design
tokens through the `.prose` class, so posts inherit the product's typography automatically.
```

`website/src/content/blog/2026-02-02-placeholder-engineering-notes.md`: same shape, with
`title: 'PLACEHOLDER: Notes from the build'`, `tags: ['engineering', 'behind-the-scenes']`, and
two or three paragraphs of filler that makes the same "delete me" point.

`website/src/content/resources/placeholder-getting-started.md`:

```markdown
---
title: 'PLACEHOLDER: Getting started'
description: 'A placeholder resource shipped with the template. Replace it with real guidance.'
category: 'Guides'
order: 1
---

Resources are longer-lived than blog posts: guides, comparisons, documentation-adjacent pages.
They are ordered within a category by the `order` field.

**Delete this file** and write your own.
```

`website/src/content/resources/placeholder-security-overview.md`: same shape,
`category: 'Guides'`, `order: 2`.

- [ ] **Step 4: Write `website/src/pages/blog/index.astro`**

```astro
---
import { getCollection } from 'astro:content'

import Badge from '../../components/Badge.astro'
import Card from '../../components/Card.astro'
import Section from '../../components/Section.astro'
import Base from '../../layouts/Base.astro'

// Drafts never reach a production build; they stay visible while developing.
const posts = (await getCollection('blog', ({ data }) => import.meta.env.DEV || !data.draft)).sort(
  (a, b) => b.data.pubDate.valueOf() - a.data.pubDate.valueOf(),
)

const tags = [...new Set(posts.flatMap((post) => post.data.tags))].sort()
---

<Base title="Blog" description="Product news, engineering notes, and announcements.">
  <Section title="Blog" lead="Product news, engineering notes, and announcements.">
    {tags.length > 0 && (
      <p class="tags">
        {tags.map((tag) => <Badge>{tag}</Badge>)}
      </p>
    )}

    {
      posts.length === 0 ? (
        <p class="empty">No posts yet.</p>
      ) : (
        <div class="grid">
          {posts.map((post) => (
            <Card href={`/blog/${post.id}/`} title={post.data.title}>
              <p class="meta">
                <time datetime={post.data.pubDate.toISOString()}>
                  {post.data.pubDate.toLocaleDateString('en', { dateStyle: 'medium' })}
                </time>
                {' · '}
                {post.data.author}
              </p>
              <p>{post.data.description}</p>
            </Card>
          ))}
        </div>
      )
    }
  </Section>
</Base>

<style>
  .grid {
    display: grid;
    gap: var(--space-4);
    grid-template-columns: repeat(auto-fit, minmax(18rem, 1fr));
  }

  .tags {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    justify-content: center;
    margin-bottom: var(--space-8);
  }

  .meta,
  .empty {
    font-size: var(--font-size-sm);
    color: var(--text-muted);
  }

  .meta {
    margin-bottom: var(--space-2);
  }

  .empty {
    text-align: center;
  }
</style>
```

- [ ] **Step 5: Write `website/src/pages/blog/[slug].astro`**

```astro
---
import { getCollection, render } from 'astro:content'
import type { GetStaticPaths } from 'astro'

import Badge from '../../components/Badge.astro'
import Container from '../../components/Container.astro'
import Base from '../../layouts/Base.astro'

export const getStaticPaths = (async () => {
  const posts = await getCollection('blog', ({ data }) => import.meta.env.DEV || !data.draft)
  return posts.map((post) => ({ params: { slug: post.id }, props: { post } }))
}) satisfies GetStaticPaths

const { post } = Astro.props
const { Content } = await render(post)
---

<Base title={post.data.title} description={post.data.description}>
  <article class="article">
    <Container width="prose">
      <h1>{post.data.title}</h1>
      <p class="meta">
        <time datetime={post.data.pubDate.toISOString()}>
          {post.data.pubDate.toLocaleDateString('en', { dateStyle: 'long' })}
        </time>
        {' · '}
        {post.data.author}
      </p>
      {post.data.tags.length > 0 && (
        <p class="tags">{post.data.tags.map((tag) => <Badge>{tag}</Badge>)}</p>
      )}
      <div class="prose">
        <Content />
      </div>
      <p class="back"><a href="/blog">← All posts</a></p>
    </Container>
  </article>
</Base>

<style>
  .article {
    padding-block: var(--space-12);
  }

  .meta {
    margin-top: var(--space-3);
    font-size: var(--font-size-sm);
    color: var(--text-muted);
  }

  .tags {
    display: flex;
    gap: var(--space-2);
    margin-block: var(--space-3) var(--space-8);
  }

  .back {
    margin-top: var(--space-10);
  }
</style>
```

- [ ] **Step 6: Write the two resources routes**

`resources/index.astro` mirrors the blog index, except entries group by `category` and sort by
`order` then `title`, and each group renders under an `<h2>` inside a `Section`.
`resources/[slug].astro` mirrors the blog detail page without the date and author line.

- [ ] **Step 7: Write `website/src/pages/rss.xml.ts`**

```ts
import rss from '@astrojs/rss'
import type { APIContext } from 'astro'
import { getCollection } from 'astro:content'

export async function GET(context: APIContext) {
  const posts = (await getCollection('blog', ({ data }) => !data.draft)).sort(
    (a, b) => b.data.pubDate.valueOf() - a.data.pubDate.valueOf(),
  )

  return rss({
    title: 'Project Template — Blog',
    description: 'Product news, engineering notes, and announcements.',
    // Requires `site` in astro.config.mjs; the build fails loudly without it.
    site: context.site!,
    items: posts.map((post) => ({
      title: post.data.title,
      description: post.data.description,
      pubDate: post.data.pubDate,
      link: `/blog/${post.id}/`,
    })),
  })
}
```

- [ ] **Step 8: Set `site` in `astro.config.mjs`**

```js
export default defineConfig({
  site: process.env.PUBLIC_SITE_URL ?? 'http://localhost:4321',
  // ...existing config
})
```

`PUBLIC_SITE_URL` is already documented in `.env.example` and delivered to the website service —
confirm rather than re-adding:

```bash
docker compose exec -T website printenv | grep PUBLIC_SITE_URL
```

- [ ] **Step 9: Check, build, and verify the routes and feed**

```bash
docker compose exec website pnpm check
docker compose exec website pnpm build
docker compose exec website sh -c "ls dist/blog dist/resources && head -20 dist/rss.xml"
```

Expected: `check` and `build` pass; `dist/blog/` contains an `index.html` plus a directory per
post; `rss.xml` opens with a valid `<rss version="2.0">` element listing both posts.

- [ ] **Step 10: Commit**

```bash
git add website/src/content.config.ts website/src/content website/src/pages website/package.json \
  website/pnpm-lock.yaml website/astro.config.mjs
git commit -m "feat: add blog and resources content collections with an RSS feed"
```

---

## Task 22: The remaining marketing pages

**Files:**
- Create: `website/src/pages/features.astro`, `about.astro`, `contact.astro`, `faq.astro`,
  `privacy.astro`, `terms.astro`, `404.astro`
- Create: `website/src/components/LegalNotice.astro`

**Interfaces:**
- Consumes: `Base`, `Button`, `Card`, `Container`, `Section` (Task 19).
- Produces: `LegalNotice.astro` — zero props, the replace-before-launch banner.

- [ ] **Step 1: Write `LegalNotice.astro`**

```astro
<aside class="notice" role="note">
  <strong>Placeholder text.</strong> This page ships with the template and has not been reviewed
  by a lawyer. Replace it with your own reviewed policy before launch.
</aside>

<style>
  .notice {
    padding: var(--space-4);
    margin-bottom: var(--space-8);
    font-size: var(--font-size-sm);
    color: var(--warning-text);
    background-color: var(--warning-subtle);
    border: 1px solid var(--warning);
    border-radius: var(--radius-md);
  }
</style>
```

A template must not ship plausible-looking legal copy that a project could mistake for reviewed
text. The banner is not decoration — it is the reason these pages are allowed to exist at all.

- [ ] **Step 2: Write `features.astro`**

A `Base` page with a hero, then three or four `Section`s, each with a heading, a lead, and a grid
of `Card`s describing what the template provides (identity, billing, communications, the design
system). Every string is placeholder copy that says so. Use the same `.grid` pattern as
`index.astro`.

- [ ] **Step 3: Write `about.astro` and `contact.astro`**

`about.astro` — `Container width="prose"` with placeholder company narrative and a `Button` to
`/contact`.

`contact.astro` — a mailto-backed form is out of scope (no backend endpoint exists for it, and
inventing one would violate the "no backend changes" constraint). Ship instead: a prose block, a
`mailto:` link, and a `Button href="/register"`. Add a comment in the file explaining that a
generated project wiring a real contact form should add a backend endpoint rather than posting to
a third party.

- [ ] **Step 4: Write `faq.astro`**

A `Section` containing native `<details>`/`<summary>` disclosure elements styled from tokens — no
JavaScript, keyboard-accessible for free, and correct without a component. Six placeholder
questions.

- [ ] **Step 5: Write `privacy.astro` and `terms.astro`**

Each: `Base` → `Container width="prose"` → `LegalNotice` → a `.prose` block of clearly-marked
placeholder headings (Information we collect / How we use it / Retention / Your rights / Contact
for privacy; Acceptance / Accounts / Payment / Termination / Liability / Governing law for
terms). Each section's body is one sentence saying what belongs there, not invented policy.

- [ ] **Step 6: Write `404.astro`**

`Base` with `title="Page not found"`, a short message, and two `Button`s — home and blog.

- [ ] **Step 7: Check, build, and walk every page**

```bash
docker compose exec website pnpm check
docker compose exec website pnpm build
docker compose exec website sh -c "ls dist"
```

Expected: a directory or `.html` for every page listed above. Then open each in a browser at
375px in both themes and confirm no horizontal scroll and legible contrast.

- [ ] **Step 8: Commit**

```bash
git add website/src/pages website/src/components/LegalNotice.astro
git commit -m "feat: add the standard SaaS marketing pages"
```

---

## Task 23: The mobile-viewport e2e gate

Gate 4 of four, and the one that makes "mobile responsiveness is non-negotiable" enforceable.

**Files:**
- Create: `frontend/e2e/mobile-overflow.ts`
- Create: `frontend/e2e/website-mobile.spec.ts`
- Modify: `frontend/playwright.config.ts`
- Modify: `frontend/e2e/identity.spec.ts`, `billing.spec.ts`, `health.spec.ts`, `notifications.spec.ts`
- Modify: `scripts/test.sh`, `scripts/test.ps1`

**Interfaces:**
- Consumes: nothing.
- Produces: `expectNoHorizontalOverflow(page: Page): Promise<void>` — asserts
  `document.documentElement.scrollWidth <= clientWidth`, reporting the offending element when it
  fails.

- [ ] **Step 1: Write the helper**

```ts
import { expect, type Page } from '@playwright/test'

/**
 * A page that scrolls sideways on a phone is broken, and it is the single most
 * common way a "responsive" layout silently regresses. Screenshot baselines
 * would also catch it, at the cost of per-machine brittleness every generated
 * project inherits; this assertion catches the same failure with none.
 */
export async function expectNoHorizontalOverflow(page: Page): Promise<void> {
  const result = await page.evaluate(() => {
    const root = document.documentElement
    if (root.scrollWidth <= root.clientWidth) return null

    // Name the culprit: "the page is 40px too wide" is not actionable on its own.
    const offenders: string[] = []
    for (const element of Array.from(document.querySelectorAll<HTMLElement>('*'))) {
      const box = element.getBoundingClientRect()
      if (box.right > root.clientWidth + 1) {
        offenders.push(`${element.tagName.toLowerCase()}.${element.className || '(no class)'} right=${Math.round(box.right)}`)
      }
      if (offenders.length >= 5) break
    }
    return { scrollWidth: root.scrollWidth, clientWidth: root.clientWidth, offenders }
  })

  expect(
    result,
    result === null
      ? ''
      : `Page scrolls horizontally: ${result.scrollWidth}px content in a ${result.clientWidth}px viewport.\nWidest elements:\n  ${result.offenders.join('\n  ')}`,
  ).toBeNull()
}
```

- [ ] **Step 2: Add the mobile project to `playwright.config.ts`**

```ts
import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  // ...existing config
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'] } },
    {
      name: 'mobile',
      // 375x667 — the narrowest viewport still in meaningful use. If it works
      // here it works on everything wider.
      use: { ...devices['iPhone SE'], viewport: { width: 375, height: 667 } },
    },
  ],
})
```

If the existing config has no `projects` array, adding one changes how existing specs run — every
spec now runs twice. That is intended. Confirm `pnpm test:e2e` still completes and note the new
runtime.

- [ ] **Step 3: Add the assertion to every page visit in the existing specs**

In `identity.spec.ts`, `billing.spec.ts`, `health.spec.ts`, and `notifications.spec.ts`, import
the helper and call it after each navigation and after each state change that re-renders the page:

```ts
import { expectNoHorizontalOverflow } from './mobile-overflow'

// ...after each page.goto() and each significant interaction:
await expectNoHorizontalOverflow(page)
```

The assertion is cheap (one `evaluate`) and passes trivially on desktop, so it is safe to call
unconditionally rather than gating it on the project name.

- [ ] **Step 4: Write `website-mobile.spec.ts`**

The marketing site has no e2e coverage at all today, and it is now the larger surface.

```ts
import { expect, test } from '@playwright/test'

import { expectNoHorizontalOverflow } from './mobile-overflow'

const siteUrl = process.env.PUBLIC_SITE_URL ?? 'http://localhost:4321'

const paths = [
  '/',
  '/features',
  '/pricing',
  '/blog',
  '/resources',
  '/faq',
  '/about',
  '/contact',
  '/privacy',
  '/terms',
  '/does-not-exist',
]

for (const path of paths) {
  test(`${path} renders and never scrolls sideways`, async ({ page }) => {
    const response = await page.goto(`${siteUrl}${path}`)
    // The 404 route is expected to 404; everything else must be 200.
    expect(response?.status()).toBe(path === '/does-not-exist' ? 404 : 200)

    await expect(page.locator('main')).toBeVisible()
    await expectNoHorizontalOverflow(page)
  })
}

test('a blog post renders its content', async ({ page }) => {
  await page.goto(`${siteUrl}/blog`)
  await page.getByRole('link', { name: /PLACEHOLDER/ }).first().click()
  await expect(page.locator('.prose')).toBeVisible()
  await expectNoHorizontalOverflow(page)
})

test('the legal pages carry the replace-before-launch notice', async ({ page }) => {
  for (const path of ['/privacy', '/terms']) {
    await page.goto(`${siteUrl}${path}`)
    await expect(page.getByRole('note')).toContainText('Placeholder text')
  }
})
```

`astro dev` serves a 404 page with a 404 status only when built and previewed; under `astro dev`
it may return 200. If it does, assert on the page's heading instead of the status and note why in
a comment — do not delete the check.

- [ ] **Step 5: Run the full e2e suite**

```bash
cd frontend && pnpm test:e2e
```

Expected: every spec passes in both the `desktop` and `mobile` projects. Failures in `mobile` are
real bugs in the restyle work — fix the CSS, not the assertion.

Note from `sprint_status.md`: on this WSL2 host, the gate's parallel e2e run has intermittently
timed out a webhook POST under load. Doubling the spec count makes that more likely. If it
recurs, re-run serially (`pnpm exec playwright test --workers=1`) to confirm it is saturation
rather than a defect, and record it — do not weaken the assertion.

- [ ] **Step 6: Commit**

```bash
git add frontend/e2e frontend/playwright.config.ts
git commit -m "test: run the e2e suite at 375x667 and fail on any horizontal overflow"
```

---

## Task 24: `docs/design-system.md` and the measured contrast ratios

**Files:**
- Create: `docs/design-system.md`
- Create: `frontend/src/design/tests/contrast.test.ts`
- Modify: `README.md` (link to the new doc)

**Interfaces:**
- Consumes: `design/tokens.css`.
- Produces: `contrastRatio(foreground: string, background: string): number` — exported for the
  measurement script; **not** wired as a build gate (out of scope per the spec), but used to
  produce the numbers recorded in the doc.

- [ ] **Step 1: Write the contrast measurement helper and its test**

This is a measurement tool, not a gate: it prints ratios so the doc can record real numbers
instead of claims. The test asserts the maths, not the palette.

```ts
import { describe, expect, it } from 'vitest'

import { contrastRatio } from './contrast'

describe('contrastRatio', () => {
  it('black on white is 21:1', () => {
    expect(contrastRatio('#000000', '#ffffff')).toBeCloseTo(21, 1)
  })

  it('a colour against itself is 1:1', () => {
    expect(contrastRatio('#3b82f6', '#3b82f6')).toBeCloseTo(1, 5)
  })

  it('is symmetric', () => {
    expect(contrastRatio('#0f172a', '#f8fafc')).toBeCloseTo(contrastRatio('#f8fafc', '#0f172a'), 5)
  })
})
```

`frontend/src/design/tests/contrast.ts`:

```ts
function channel(value: number): number {
  const s = value / 255
  return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
}

function luminance(hex: string): number {
  const clean = hex.replace('#', '')
  const full = clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean
  const r = parseInt(full.slice(0, 2), 16)
  const g = parseInt(full.slice(2, 4), 16)
  const b = parseInt(full.slice(4, 6), 16)
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
}

/** WCAG 2.1 relative-contrast ratio, 1–21. AA body text needs ≥ 4.5. */
export function contrastRatio(foreground: string, background: string): number {
  const a = luminance(foreground)
  const b = luminance(background)
  const [lighter, darker] = a > b ? [a, b] : [b, a]
  return (lighter + 0.05) / (darker + 0.05)
}
```

- [ ] **Step 2: Measure every semantic pair**

Write a throwaway script (do not commit it) that resolves each semantic token to its primitive
hex and prints the ratio for these pairs, in both themes:

| Foreground | Background |
|---|---|
| `--text-primary` | `--surface-page` |
| `--text-primary` | `--surface-raised` |
| `--text-muted` | `--surface-page` |
| `--text-muted` | `--surface-raised` |
| `--text-on-accent` | `--accent` |
| `--accent-text` | `--surface-raised` |
| `--accent-text` | `--accent-subtle` |
| `--danger-text` | `--danger-subtle` |
| `--success-text` | `--success-subtle` |
| `--warning-text` | `--warning-subtle` |

```bash
docker compose exec frontend node --experimental-strip-types scripts/measure-contrast.ts
```

- [ ] **Step 3: Fix anything below 4.5:1 by editing `design/tokens.css`**

Any pair under 4.5 is a real defect, not a documentation problem. The likely offenders in the
palette shipped in Task 1 are `--text-muted` on `--surface-page` in light mode, and the
`*-text` on `*-subtle` pairs in dark mode. Adjust the primitive ramp step the semantic token
points at — e.g. `--text-muted: var(--color-gray-600)` instead of `500` — re-run the sync script,
re-measure, and only then write the numbers down.

- [ ] **Step 4: Write `docs/design-system.md`**

Sections, in order:

1. **What this is and the one rule** — semantic tokens only in components, and why: it is what
   makes a theme a remapping and a rebrand a one-file edit. Name the two gates that enforce it.
2. **Rebranding a generated project** — the exact procedure: edit `design/tokens.css` (accent
   ramp, `--font-family-sans`, `--radius-*`), run `scripts/sync-tokens.sh`, run
   `bash scripts/test.sh`, commit the regenerated copies. Include a worked example changing the
   accent from blue to green, showing the three lines that change.
3. **Token reference** — one table per layer, every token, its value, and one sentence on when to
   use it. Mark the semantic table "components use these" and the primitive table "themes use
   these; components must not".
4. **Themes** — how `data-theme` works, the pre-paint script in `frontend/index.html` and
   `Base.astro`, the shared `app-theme` storage key, and how to add a third theme.
5. **Component reference** — a table per primitive: name, import path, props with types, and one
   line on the behaviour it owns (focus trap, roving focus, live region). Point at `/design` for
   the live version.
6. **Responsive contract** — the three breakpoints, the mobile-first rule, the 44px touch target,
   the `Table` card-stack behaviour, and the overflow gate.
7. **Accessibility** — what the primitives guarantee, and the measured contrast table from
   Step 2 with both themes side by side and a note that these were measured, not asserted, plus
   the explicit statement that no automated axe gate ships and why.
8. **The website's parallel components** — what exists in `website/src/components/`, why it is
   duplicated rather than shared, and the `.prose` class.

- [ ] **Step 5: Link it from `README.md`**

Add to the documentation list: `- [Design system](docs/design-system.md) — tokens, themes,
primitives, and how to rebrand.`

- [ ] **Step 6: Run the gate and commit**

```bash
bash scripts/test.sh
git add docs/design-system.md README.md frontend/src/design/tests/contrast.ts \
  frontend/src/design/tests/contrast.test.ts design/tokens.css \
  frontend/src/styles/tokens.generated.css website/src/styles/tokens.generated.css
git commit -m "docs: document the design system and record measured contrast ratios"
```

---

## Task 25: Cold-volume verification and closing the sprint

**Files:**
- Modify: `sprint_status.md`, `sprint_history.md`, `CLAUDE.md`, `AGENTS.md`

- [ ] **Step 1: Confirm the roadmap renumbering is present**

The spec commit renumbered Production readiness to Phase 6. If this branch was cut before that
landed on `main`, apply it now:

```bash
grep -n "Phase 5\|Phase 6" AGENTS.md CLAUDE.md sprint_status.md
```

Expected: `CLAUDE.md`'s roadmap lists Design at 5 and Production readiness at 6; both deferred
security items in `AGENTS.md` say **Phase 6**; `sprint_status.md`'s table has six rows. Fix any
that do not.

- [ ] **Step 2: Verify the rebrand claim by actually doing it**

The headline acceptance criterion is not testable by assertion — do it by hand:

```bash
# Change the accent ramp to green and the radius scale, then:
bash scripts/sync-tokens.sh
docker compose restart frontend website
```

Open the app and the site. Both must visibly rebrand with no component edited. Then revert:

```bash
git checkout design/tokens.css && bash scripts/sync-tokens.sh
```

Record in `sprint_history.md` that this was verified by hand and what changed.

- [ ] **Step 3: Run the whole gate from a cold volume**

A warm database hides migration-ordering failures; a warm `node_modules` hides missing
dependencies. This is the check that has caught real problems in every previous phase.

```bash
docker compose down -v
docker compose up -d --build
docker compose ps
bash scripts/test.sh
```

Expected: all seven services healthy from empty, and `All checks passed.`

- [ ] **Step 4: Walk the acceptance criteria**

Go through the spec's acceptance list item by item and confirm each against the running cold
stack — not from memory of having implemented it. Specifically confirm by hand:

- `/design` renders every primitive in both themes, and `grep -rl DesignShowcase frontend/dist`
  finds nothing after `pnpm build`.
- Dark mode persists across a reload and does not flash on load, in both applications.
- Every marketing page renders; `/rss.xml` is valid; both legal pages show the notice.
- No page scrolls horizontally at 375px — spot-check by hand as well as by the gate.

- [ ] **Step 5: Write the `sprint_history.md` entry**

Append a `## Phase 5 — Design System & UI Foundation` entry using the file's existing structure
(Dates / Scope completed / Decisions made / Problems encountered / Deferred work / Technical debt
/ Lessons learned / Recommended next steps). Record honestly:

- Which gates caught real defects during the restyle, and what they were.
- Any contrast pair that had to be adjusted in Step 3 of Task 24, and to what.
- Any place a `design-token-exempt:` or `primitive-drift-exempt:` marker was genuinely needed,
  and why — each one is a small hole in a gate and the next phase should know where they are.
- Whether the doubled e2e run reintroduced the WSL2 saturation flake recorded in Phase 3.

Do not edit earlier entries; the renumbering note at the top of the file already covers them.

- [ ] **Step 6: Update `sprint_status.md`**

Mark Phase 5 complete and Phase 6 next. Replace the Phase-4 carry-forward list with what Phase 6
should carry from this phase. Add a `## Phase 5 acceptance — verified from a clean volume`
section mirroring the Phase 3 one, with a checked box per acceptance criterion.

- [ ] **Step 7: Final commit and merge**

```bash
git add sprint_status.md sprint_history.md CLAUDE.md AGENTS.md
git commit -m "docs: close Phase 5 — design system verified from a cold volume"
```

Then use the `superpowers:finishing-a-development-branch` skill to decide how to integrate.

---

## Summary

| # | Task | Deliverable |
|---|---|---|
| 1 | Token source, sync script, drift gate | `design/tokens.css` is canonical and cannot drift |
| 2 | Global styles and theme provider | Light/dark with no flash, in both apps |
| 3 | No-hardcoded-values gate | Literals fail the build; companion proves the check runs |
| 4 | Button | The primitive pattern |
| 5 | Field and form controls | Label/error/ARIA wiring owned in one place |
| 6 | Card, Alert, Badge, Spinner, Skeleton, EmptyState | The presentational set |
| 7 | Table and Pagination | Mobile card-stack instead of horizontal scroll |
| 8 | Focus trap and Modal | Trapped, Escape-closing, focus-restoring dialog |
| 9 | Roving focus, DropdownMenu, Tooltip | Keyboard-navigable overlays |
| 10 | Tabs | Roving tabindex, controlled |
| 11 | Toast | Polite live region; danger never auto-dismisses |
| 12 | AppShell | Header, sidebar, focus-trapped mobile drawer |
| 13 | `/design` showcase | Dev-only kitchen sink, excluded from production |
| 14 | Primitive-drift gate | Added skipped; re-enabled in Task 18 |
| 15 | Auth pages restyled | `AuthLayout` + `Field` + `Alert` |
| 16 | Organization pages restyled | `Table`, `Modal`, `Badge`, `EmptyState` |
| 17 | Billing, home, notifications restyled | `Tabs`, four explicit states, toasts |
| 18 | AppShell wired; drift gate on | The app becomes an application |
| 19 | Website styles, primitives, chrome | `Base` with header, footer, theme toggle |
| 20 | Existing website pages restyled | Index, pricing, login, register |
| 21 | Content collections | Blog, resources, RSS |
| 22 | Marketing pages | Features, about, contact, FAQ, legal, 404 |
| 23 | Mobile e2e gate | 375×667 project, no horizontal overflow |
| 24 | Docs and measured contrast | `docs/design-system.md` |
| 25 | Cold-volume verification | Sprint closed |

## Verification

The phase is done when, from a cold volume (`docker compose down -v && docker compose up -d --build`):

- `bash scripts/test.sh` reports `All checks passed.`, including all four new gates.
- Both deliberate-violation companion tests fail when their violation is planted.
- Editing only `design/tokens.css` visibly rebrands both applications.
- Every e2e spec passes in the `mobile` project with no horizontal overflow.
- `frontend/dist` contains no reference to `DesignShowcase`.
- `docs/design-system.md` records measured contrast ratios, all ≥ 4.5:1 for body text.

## Self-Review

Checked against the spec:

- **Spec coverage.** Every "In scope" bullet maps to a task: token system → 1; themes → 1, 2;
  React primitives → 4–12; Astro primitives → 19; AppShell and restyling → 12, 15–18; four
  explicit states and form UX → the conversion contract and 15–18; responsiveness → 7, 12, 19, 23;
  marketing pages and collections → 20–22; four gates → 1, 3, 14, 23; docs and showcase → 13, 24.
  Roadmap renumbering → the Roadmap change section and Task 25.
- **Out-of-scope respected.** No Storybook, no screenshot baselines, no axe gate (Task 24 measures
  and records instead), no icon library, no CMS, no backend changes. The only new dependencies are
  `fast-glob` (dev, frontend) and `@astrojs/rss` (website).
- **Naming consistency.** `Violation` is defined in Task 3 and reused in Task 14.
  `FieldControlProps` is defined in Task 5 and consumed in 15–17. `useFocusTrap` (Task 8) is used
  by `Modal` and `AppShell` (Task 12). `useRovingFocus` (Task 9) is used by `DropdownMenu` and
  `Tabs` (Task 10). `THEME_STORAGE_KEY` is `'app-theme'` in Task 2 and matches the literal in
  `ThemeToggle.astro` and `Base.astro` (Task 19).
- **Known soft spot, called out rather than hidden.** Tasks 16, 17, 20, and 22 specify end-state
  requirements plus the conversion table rather than full "after" listings, because those source
  files will have changed when Phase 4 merges and a fabricated listing would be confidently wrong.
  The two representative pages (`LoginPage`, `RegisterPage`) are written out in full as the
  worked pattern. Each of those tasks carries explicit, checkable end-state assertions and a
  "run the existing tests, restore any dropped hook" step.
