# Design system

This is the reference for the design system Phase 5 built: the tokens, the primitive
component library in `frontend/src/design/`, the theming mechanism, and the responsive and
accessibility contracts that bind them. If you are rebranding a project generated from this
template, start with [Rebranding a generated project](#2-rebranding-a-generated-project).

## 1. What this is, and the one rule

Every visual value a component needs — colour, spacing, radius, type scale, duration — is a
CSS custom property defined once in `design/tokens.css`. There are two layers, and the
distinction is the whole point:

- **Primitive tokens** are raw material: palette ramps (`--color-gray-500`,
  `--color-accent-600`, …) and scales (`--space-4`, `--radius-md`, …). They carry no meaning.
- **Semantic tokens** name a *role* — `--surface-page`, `--text-muted`, `--danger-text`.
  Components reference semantic tokens **only**. Themes are implemented entirely by
  redeclaring the semantic block; no primitive value and no component ever changes.

**The one rule: components use semantic tokens, never primitives, never a literal colour or
pixel value.** That is what makes a theme a remapping of one file instead of an edit to every
component, and what makes a rebrand a one-file edit instead of a hunt through the codebase.

Two automated gates enforce this rule (both run in `bash scripts/test.sh` via `pnpm vitest`):

- **`no-hardcoded-values`** (`frontend/src/design/tests/no-hardcoded-values.test.ts`) — scans
  every `.css`/`.tsx`/`.ts` file in `frontend/src` and every `.css`/`.astro` file in
  `website/src` for literal hex colours, `rgb()`/`hsl()`, and bare pixel/rem values outside
  `design/tokens.css` and its generated copies.
- **`no-primitive-drift`** (`frontend/src/design/tests/no-primitive-drift.test.ts`) — scans
  `frontend/src/pages/**/*.tsx` for raw `<button>`, `<input>`, `<select>`, `<textarea>`, and
  `<table>` elements, catching pages that bypass the primitive components entirely (the
  showcase page and test files are exempt).

Two further gates protect the mechanism itself, not the rule: **token-drift**
(`frontend/src/design/tests/token-drift.test.ts`) fails if the generated copies fall out of
sync with `design/tokens.css`, and the **mobile-overflow** Playwright check
(`frontend/e2e/mobile-overflow.ts`) fails if any page scrolls horizontally at a phone width.

## 2. Rebranding a generated project

Rebranding a project created from this template is a single-file edit, then a regeneration
step:

1. Open `design/tokens.css`. Edit the primitive block — the accent ramp
   (`--color-accent-*`), `--font-family-sans`, and/or the radius scale (`--radius-*`) — to the
   new brand's values. Do not touch the semantic block; it already maps correctly to whichever
   primitives you name.
2. Regenerate both applications' copies:
   ```bash
   bash scripts/sync-tokens.sh          # or: powershell -File scripts/sync-tokens.ps1
   ```
   This writes `frontend/src/styles/tokens.generated.css` and
   `website/src/styles/tokens.generated.css`. Both are committed — each app's Docker build
   context cannot reach outside itself, so each needs its own in-context copy.
3. Run the gate:
   ```bash
   bash scripts/test.sh
   ```
4. Commit `design/tokens.css` together with both regenerated copies.

### Worked example: blue → green accent

The shipped default is a blue accent. To rebrand to green, replace the accent ramp's eight
lines in `design/tokens.css`:

```diff
-  --color-accent-50: #eff6ff;
-  --color-accent-100: #dbeafe;
-  --color-accent-200: #bfdbfe;
-  --color-accent-400: #60a5fa;
-  --color-accent-500: #3b82f6;
-  --color-accent-600: #2563eb;
-  --color-accent-700: #1d4ed8;
-  --color-accent-900: #1e3a8a;
+  --color-accent-50: #f0fdf4;
+  --color-accent-100: #dcfce7;
+  --color-accent-200: #bbf7d0;
+  --color-accent-400: #4ade80;
+  --color-accent-500: #22c55e;
+  --color-accent-600: #16a34a;
+  --color-accent-700: #15803d;
+  --color-accent-900: #14532d;
```

Nothing else changes. Every button, focus ring, link, active tab, and accent badge in both
apps — in both themes — is now green, because every one of them reads `--accent` /
`--accent-hover` / `--accent-subtle` / `--accent-text`, and those semantic tokens still point
at the same primitive *names*, which now resolve to green hex values. Re-run
`sync-tokens.sh` and `test.sh` as above; nothing else needs to change for the accent to
propagate everywhere, including the contrast ratios (spot-check with the measuring approach in
[§7](#7-accessibility) if you substantially change lightness).

## 3. Token reference

### Semantic tokens — components use these

| Token | Light value | Dark value | Use for |
|---|---|---|---|
| `--surface-page` | `gray-50` | `gray-950` | The page background. |
| `--surface-raised` | `gray-0` | `gray-900` | Cards, panels, modals — anything sitting above the page. |
| `--surface-sunken` | `gray-100` | `gray-800` | Wells, code blocks, inset areas. |
| `--surface-overlay` | `gray-0` | `gray-800` | Popovers, dropdown menus, tooltips. |
| `--surface-hover` | `gray-100` | `gray-800` | Hover background for interactive rows/items. |
| `--surface-backdrop` | `rgb(2 6 23 / 45%)` | `rgb(2 6 23 / 70%)` | Modal/drawer backdrop. |
| `--text-primary` | `gray-900` | `gray-100` | Body text, headings. |
| `--text-muted` | `gray-500` | `gray-400` | Secondary text, hints, captions. |
| `--text-inverse` | `gray-0` | `gray-900` | Text on a filled dark/light surface opposite the theme. |
| `--text-on-accent` | `gray-0` | `gray-0` | Text on a solid `--accent` background (primary buttons). |
| `--border-default` | `gray-200` | `gray-700` | Standard 1px borders. |
| `--border-strong` | `gray-300` | `gray-600` | Emphasis borders, dividers that need to read as boundaries. |
| `--accent` | `accent-600` | `accent-600` | Primary buttons, links, active states, focus accents. |
| `--accent-hover` | `accent-700` | `accent-500` | Hover/active state of `--accent` elements. |
| `--accent-subtle` | `accent-50` | `accent-900` | Accent-tinted backgrounds (info alert, accent badge). |
| `--accent-text` | `accent-700` | `accent-200` | Text/icon colour on an `--accent-subtle` background. |
| `--danger` / `-hover` / `-subtle` / `-text` | `red-600`/`700`/`50`/`700` | `red-500`/`600`/`950`/`400` | Destructive actions, error states. |
| `--success` / `-subtle` / `-text` | `green-600`/`50`/`700` | `green-600`/`950`/`600` | Confirmations, positive status. |
| `--warning` / `-subtle` / `-text` | `amber-600`/`50`/`700` | `amber-600`/`950`/`600` | Caution, non-blocking issues. |
| `--focus-ring` | `accent-500` | `accent-400` | The `:focus-visible` ring on every interactive element. |
| `--shadow-sm` / `-md` / `-lg` | subtle black-alpha | subtle black-alpha (de-emphasised) | Elevation. Dark mode uses flatter shadows on purpose — elevation reads differently on a dark surface. |

### Primitive tokens — themes use these; components must not

| Group | Tokens | Notes |
|---|---|---|
| Gray ramp | `--color-gray-0`…`--color-gray-950` (12 steps) | The neutral scale both themes remap from. |
| Accent ramp | `--color-accent-50/100/200/400/500/600/700/900` | Rebrand by replacing this ramp (§2). |
| Red/green/amber ramps | `--color-red-*`, `--color-green-*`, `--color-amber-*` | Status colours. `red-400` was added in Task 24 for dark-mode danger-text contrast (§7). |
| Typography | `--font-family-sans`, `--font-family-mono`, `--font-size-xs…3xl`, `--font-weight-normal/medium/semibold`, `--line-height-tight/normal/relaxed` | No web-font dependency: system font stacks only. |
| Space | `--space-0…16` | The only spacing scale; no ad-hoc margin/padding values. |
| Shape | `--radius-sm/md/lg/full` | |
| Motion | `--duration-fast/normal/slow/slower`, `--ease-out` | Fast/normal (120/200ms) are for interaction feedback; slow/slower are for skeleton shimmer, not UI transitions. |
| Layout | `--tap-target-min` (44px), `--bp-sm/md/lg`, `--layout-content-max`, `--layout-prose-max`, `--layout-sidebar-width` | Breakpoints are documentation/JS-consumption values — CSS `@media` cannot read `var()`, so media queries repeat the three numbers literally. |

## 4. Themes

Theming is a `data-theme` attribute on `<html>`, driven by three cooperating pieces:

- **`design/tokens.css`** declares three blocks: the theme-agnostic primitives, a
  `@media (prefers-color-scheme: dark)` block scoped to `:root:not([data-theme='light'])` (so
  system dark mode applies unless the user explicitly chose light), and an explicit
  `:root[data-theme='dark']` block that always wins regardless of the OS setting.
- **A pre-paint inline script**, duplicated (not shared — the two apps have no shared runtime)
  in `frontend/index.html` and `website/src/layouts/Base.astro`, reads the stored preference
  and sets `data-theme` on `<html>` *before* the first paint, so there is never a flash of the
  wrong theme. `frontend/src/theme/theme-init.ts` is the source of truth for the script's text
  (`THEME_INIT_SCRIPT`) and the storage key (`THEME_STORAGE_KEY`).
- **A shared `'app-theme'` localStorage key.** The React app's `ThemeProvider`
  (`frontend/src/theme/ThemeProvider.tsx`) and the website's `ThemeToggle.astro` both read and
  write the same key, so a visitor who picks a theme on the marketing site keeps it when they
  open the app, and vice versa. The value is `'light'`, `'dark'`, or absent (meaning "follow
  the OS").

To add a third theme (e.g. a high-contrast theme): add a new `:root[data-theme='hc']` block to
`design/tokens.css` redeclaring the semantic tokens (never touch the primitive block for this),
extend the `Theme` union in `frontend/src/theme/theme-init.ts`, and extend the toggle's cycle
in both `ThemeProvider.tsx` and `ThemeToggle.astro`. No component changes — the same semantic
tokens resolve to the new theme's values automatically.

## 5. Component reference

Every primitive lives under `frontend/src/design/<Name>/` and is re-exported from
`frontend/src/design/index.ts`. The live, interactive version of all of them is at `/design`
(`frontend/src/pages/design/DesignShowcase.tsx`) — run the frontend and open that route to see
them in both themes.

| Component | Import | Key props | Owns |
|---|---|---|---|
| `Button` | `design` | `variant: 'primary'\|'secondary'\|'ghost'\|'danger'`, `size: 'sm'\|'md'`, `fullWidth?: boolean`, `loading?: boolean` | Defaults `type="button"` (never accidental form submit); `loading` disables and announces busy without removing the accessible label. |
| `Field` | `design` | `id`, `label`, `hint?`, `error?`, `required?`, `children: (props) => ReactNode` | Wires `aria-describedby`/`aria-invalid`/`required` onto its control via a render prop; renders the error with `role="alert"`. |
| `Input` / `Textarea` / `Select` | `design` | Native `input`/`textarea`/`select` attributes, forwarded ref | Thin styled wrappers; use inside `Field`. |
| `Checkbox` / `Radio` | `design` | `label: ReactNode` + native input attributes | Owns its own `<label>` wrapping so click target and association are both correct. |
| `Card` | `design` | `title?`, `actions?`, `padded?` (default `true`) | Header/body layout; omits the header entirely when no `title`/`actions`. |
| `Alert` | `design` | `tone: 'info'\|'success'\|'warning'\|'danger'`, `title?`, `onRetry?: () => void` | `role="alert"` for danger, `role="status"` otherwise; renders a "Try again" button when `onRetry` is supplied. |
| `Badge` | `design` | `tone: 'neutral'\|'accent'\|'success'\|'warning'\|'danger'` | Inline status label. |
| `Spinner` | `design` | `label?: string` (default `'Loading…'`) | `role="status"` with an accessible label. |
| `Skeleton` | `design` | `lines?: number`, `width?: string` | `aria-hidden` — a screen reader gains nothing from placeholder bars; the surrounding region carries the busy state. |
| `EmptyState` | `design` | `title`, `description?`, `action?: { label, onClick }` | Always pairs the empty message with a way forward when one exists. |
| `Table<Row>` | `design` | `caption: string`, `columns: Column<Row>[]`, `rows: Row[]`, `rowKey`, `empty?: ReactNode` | Card-stack layout below `--bp-sm` via `data-label`; required `caption` for an accessible name. |
| `Pagination` | `design` | `page`, `pageCount`, `onChange: (page) => void` | Renders nothing for a single page; `aria-live="polite"` status text. |
| `Modal` | `design` | `open`, `onClose`, `title: string`, `footer?` | Focus trap (`useFocusTrap`), Escape-to-close, focus return to trigger, body scroll lock. |
| `DropdownMenu` | `design` | `label: ReactNode`, `items: MenuItem[]` | Roving tabindex (`useRovingFocus`), Escape closes and returns focus, outside-click closes. |
| `Tooltip` | `design` | `content: string`, `children: ReactElement` | Hover **and** focus triggered; description exists via `aria-describedby` even when not visibly painted. |
| `Tabs` | `design` | `label: string`, `tabs: TabDefinition[]`, `activeKey`, `onChange` | Roving tabindex with automatic activation on arrow keys; keeps keyboard cursor aligned with externally-driven `activeKey` changes. |
| `ToastProvider` / `useToast` | `design` | `show({ message, tone?, durationMs? })` | `role="status"`/`aria-live="polite"` region; danger toasts persist until dismissed instead of auto-expiring. |
| `AppShell` | `design` | `brand`, `nav: NavItem[]`, `headerActions?`, `children` | Skip link, responsive drawer↔rail nav with a focus trap only while the drawer is an overlay, Escape closes the drawer. |

## 6. Responsive contract

- **Three breakpoints**, defined once as `--bp-sm` (640px), `--bp-md` (768px), `--bp-lg`
  (1024px) and repeated literally in `@media` queries (CSS cannot read `var()` in a media
  query).
- **Mobile-first.** Base styles target the smallest viewport; `@media (min-width: …)` adds
  layout for larger ones. Never write a `max-width` query to remove something added at the base.
- **44×44px minimum touch target** (`--tap-target-min`) on every interactive element —
  buttons, the theme toggle, menu items, pagination controls.
- **`Table` card-stacks below `--bp-sm`.** Each row becomes a bordered card; each cell's
  `data-label` attribute (the column header text) is shown via `::before` so the row remains
  legible without the table header, which is hidden below the breakpoint. Above `--bp-sm` the
  table renders normally with a visible `<thead>`.
- **The mobile-overflow gate** (`frontend/e2e/mobile-overflow.ts`, `expectNoHorizontalOverflow`)
  is a Playwright helper that fails a test if `document.documentElement.scrollWidth` exceeds
  `clientWidth` at a phone viewport, and names the widest offending element(s) so the failure
  is actionable. It runs as part of the Playwright smoke test in `scripts/test.sh`.

## 7. Accessibility

**What the primitives guarantee**, independent of any particular screen using them correctly:
a `:focus-visible` ring on every interactive element (never removed without an equally visible
replacement); keyboard completeness in `Modal`, `DropdownMenu`, `Tabs`, and `AppShell`'s drawer
(focus trap, Escape to close, roving tabindex where relevant, focus returned to the trigger on
close); semantic HTML first (`<button>`, `<nav>`, `<table>`, `<caption>`) with ARIA filling
genuine gaps (`role="dialog"`, `role="alert"`/`"status"`, `role="tooltip"`); reduced motion
respected globally; and — the subject of this section — the semantic-token colour pairs meeting
WCAG 2.1 AA contrast.

### Measured contrast ratios

These numbers are **measured**, not asserted. `frontend/src/design/tests/contrast.ts` exports
`contrastRatio(foreground, background)`, a standard WCAG 2.1 relative-luminance ratio
calculation (sRGB channel linearization → relative luminance → `(L₁+0.05)/(L₂+0.05)`). Its test
(`contrast.test.ts`) checks the *maths* — black-on-white is 21:1, a colour against itself is
1:1, the ratio is symmetric — not the palette; it is not wired into any build gate, deliberately
(out of scope per the Phase 5 spec — a full automated contrast/axe gate was not built, see
below). The table below was produced by resolving every semantic token below to its primitive
hex value and running `contrastRatio` on each pair, in both themes, via a throwaway script
(not committed).

AA requires **≥ 4.5:1** for body text. All twenty measured pairs meet it.

| Foreground | Background | Light | Dark |
|---|---|---|---|
| `--text-primary` | `--surface-page` | 17.06:1 | 18.41:1 |
| `--text-primary` | `--surface-raised` | 17.85:1 | 16.30:1 |
| `--text-muted` | `--surface-page` | 4.55:1 | 7.87:1 |
| `--text-muted` | `--surface-raised` | 4.76:1 | 6.96:1 |
| `--text-on-accent` | `--accent` | 5.17:1 | 5.17:1 |
| `--accent-text` | `--surface-raised` | 6.70:1 | 12.56:1 |
| `--accent-text` | `--accent-subtle` | 6.16:1 | 7.29:1 |
| `--danger-text` | `--danger-subtle` | 5.91:1 | 5.84:1 |
| `--success-text` | `--success-subtle` | 4.79:1 | 4.52:1 |
| `--warning-text` | `--warning-subtle` | 4.84:1 | 4.70:1 |

### Two tokens were fixed to reach AA

The palette as originally shipped (Task 1) failed AA on two pairs, both in dark mode. Both were
fixed in `design/tokens.css` by pointing the semantic token at a different ramp step, then
re-measured with the numbers above (already reflecting the fix):

- **`--text-on-accent` on `--accent`, dark theme**: white text on `--color-accent-500`
  (`#3b82f6`) measured **3.68:1** — below AA, and this pair is the primary button's label, so
  the failure was live on every primary action in dark mode. Fixed by pointing dark `--accent`
  at `--color-accent-600` (`#2563eb`, the same hex the light theme already uses) instead of
  `-500`. New ratio: **5.17:1**. `--accent-hover` was shifted from `-400` to `-500` to keep the
  hover step one ramp position lighter than the base, as before.
- **`--danger-text` on `--danger-subtle`, dark theme**: `--color-red-500` (`#ef4444`) on
  `--color-red-950` measured **4.29:1** — just below AA. Fixed by adding a new primitive,
  `--color-red-400: #f87171`, and pointing dark `--danger-text` at it instead of `-500`. New
  ratio: **5.84:1**.

The likely offender the plan flagged — `--text-muted` on `--surface-page` in light mode — in
fact measured **4.55:1**, which clears AA (the ramp step, `--color-gray-500`, was already
correct); no change was needed there.

### No automated contrast/axe gate ships

`contrastRatio` is a measurement tool, used to produce the table above and available for future
manual audits after a rebrand — it is **not** wired into `scripts/test.sh` as a build gate, and
no `axe-core`/similar automated accessibility scan runs in CI. This is a deliberate scope
decision for Phase 5, not an oversight: a palette-contrast gate would need to enumerate every
semantic pair a project might introduce (including ones added post-rebrand) and would falsely
pass or fail on component-specific compositions (overlapping translucent surfaces, disabled
states) that a generic sweep cannot reason about correctly. If you substantially change the
accent or status ramps during a rebrand (§2), re-run the same measuring approach — resolve each
semantic token this section lists to its new primitive hex and check `contrastRatio` — before
shipping, and update this table.

## 8. The website's parallel components

`website/src/components/` (`Button.astro`, `Card.astro`, `Badge.astro`, `Container.astro`,
`Section.astro`, `SiteHeader.astro`, `SiteFooter.astro`, `ThemeToggle.astro`,
`LegalNotice.astro`) is a **separate, deliberately duplicated** set of presentational
components, not a shared package with `frontend/src/design/`. Both consume the same
`tokens.generated.css`, so they are visually and thematically identical, but they are not the
same code:

- The two apps are different frameworks (React vs. Astro) with different build tooling and
  separate Docker build contexts; a shared package would need its own publish/link step that
  neither app's `compose.yaml` context can reach.
- The website's components are markup-and-interaction-light (a button, a card, a badge) — the
  complex, stateful behaviour (focus traps, roving focus, live regions) lives entirely in the
  React primitives, because the website has no client-side application state that needs it.
- Duplication here is bounded and cheap: eight small files versus the coordination cost of a
  cross-framework shared library, for a template whose whole purpose is that generated projects
  diverge from it anyway.

`.prose` (`website/src/styles/global.css`) is the one shared *content* convention: a class for
long-form text (blog posts, docs pages) that sets `max-width: var(--layout-prose-max)` (the
45–75 character measure), relaxed line-height, and consistent vertical rhythm between headings,
paragraphs, lists, and blockquotes. Apply it to a wrapper around rendered Markdown/CMS content;
it is not used by application UI, which controls its own layout directly.
