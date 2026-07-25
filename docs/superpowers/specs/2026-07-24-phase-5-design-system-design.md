# Phase 5 — Design System & UI Foundation

**Status:** Approved, ready for implementation planning
**Date:** 2026-07-24
**Source PRD:** [docs/reusable-project-template.md](../../reusable-project-template.md)
**Predecessor:** [Phase 4 — Communications](2026-07-24-phase-4-communications-design.md)
**Depends on:** Phase 4 complete. Notification UI (bell, dropdown, toasts, preference forms)
is part of what this phase styles, so starting before Phase 4 lands means restyling twice.

## Roadmap change

This phase is inserted as **Phase 5**. The former Phase 5 — Production readiness — becomes
**Phase 6**. Three files carry the old numbering and are corrected in the same commit that
adds this phase to the roadmap:

- `CLAUDE.md` — the "Delivery roadmap" list gains Design at 5 and renumbers Production
  readiness to 6.
- `AGENTS.md` — the deferred `AllowAny` health-endpoint exception and the deferred
  invitation-conversion risk both read "an explicit item for the Phase 5 security review";
  both become **Phase 6**.
- `sprint_status.md` — the roadmap table.

Renumbering is part of this phase's work, not a follow-up. A stale "Phase 5 security review"
pointer would send a future session to the wrong phase.

## Scope

Phases 1–4 delivered a working, layered, tested product skeleton with **no CSS whatsoever**.
There is no stylesheet in `frontend/`, no styling in `website/src/layouts/Base.astro`, and no
CSS framework installed in either app. Every screen is raw browser-default HTML.

Phase 5 delivers a **lightweight, token-driven design system**, applies it to every screen
built in Phases 1–4, and builds out the marketing site into a standard SaaS site. The target
is that a project generated from this template starts from an excellent UI/UX foundation and
rebrands by editing **one file**.

**In scope:**

- A two-layer CSS custom-property token system with a single canonical source,
  `design/tokens.css`, synced into both apps.
- Light and dark themes from day one, driven entirely by remapping semantic tokens.
- A React primitive component library at `frontend/src/design/` (standard SaaS set), each
  primitive shipping keyboard and focus behavior and unit tests.
- A small parallel set of `.astro` primitives for the marketing site, sharing tokens.
- An `AppShell` (header + collapsible sidebar + content) and restyling of every existing
  React screen: auth, organizations, roles, members, billing, notifications.
- The four explicit screen states — loading, empty, error, loaded — on every data-fetching
  screen, plus form UX (inline field errors, pending buttons, focus-moving error summaries).
- Mobile-first responsiveness as a **gated, non-negotiable** requirement.
- Standard SaaS marketing pages on the Astro site, with blog and resources built on Astro
  content collections.
- Four new build gates: token drift, no hardcoded design values, no primitive drift, and a
  mobile-viewport e2e project.
- `docs/design-system.md` and a dev-only `/design` showcase route.

**Explicitly out of scope:**

- **Storybook.** The `/design` route plus per-primitive unit tests cover the need without
  imposing a second build system and its maintenance on every generated project.
- **Visual-regression screenshot baselines.** Brittle across machines and OSes; the
  maintenance tax would be inherited by every generated project. The mobile overflow
  assertion covers the failure mode that actually matters.
- **Automated accessibility/contrast gates (axe).** The palette's contrast ratios are
  verified manually against WCAG AA and **recorded in `docs/design-system.md`**; no build
  gate ships. Primitives still ship correct semantics, focus management, and ARIA wiring —
  what is out of scope is the automated checker, not the accessibility.
- **An icon library.** A handful of inline SVGs where UI demands them; no dependency.
- **An animation system** beyond token-level durations and easing curves.
- **A CMS or CMS adapter.** Content collections are in-repo Markdown.
- **Backend changes.** This phase touches no Django code, no domain, no API. Its entire
  footprint is `design/`, `frontend/`, `website/`, `scripts/`, and docs.

## Decisions

**Plain CSS + CSS Modules, not Tailwind.** Tokens are CSS custom properties; CSS Modules
consume them with zero new runtime or build dependency, and work identically in React and
Astro. The decisive factor is enforceability: "no hardcoded design values" is a
straightforward source scan against CSS Modules, and near-impossible against Tailwind's
arbitrary-value syntax. The cost — writing utility conveniences by hand — is bounded and
one-time.

**No headless primitive library (Radix/Base UI).** It would give better accessibility per
unit of effort, but it is React-only, so the Astro site could not share it, and it adds a
dependency every generated project inherits. Accessible behavior is implemented directly in
the primitives and unit-tested.

**Semantic tokens only in components.** Components reference semantic tokens
(`--surface-raised`), never primitives (`--color-gray-100`) and never literals. This one rule
is what makes dark mode free — a theme is a remapping of semantics to primitives, touching no
component — and what makes rebranding a single-file edit. It is enforced by gate 2.

**Neutral, restrained default look.** Grayscale plus one accent, system font stack, modest
radii, borders in preference to heavy shadows. A distinctive default demos better but imposes
a personality each project must *undo*, and undoing is harder than adding.

**Generated token copies, not a workspace package and not a root build context.** See below.

**Astro components duplicate, rather than share, the React primitives.** Astro cannot import
React components without a renderer integration, and a marketing button and an application
button have genuinely different jobs. Duplication is bounded to roughly five small
components; the shared token file keeps them visually identical.

## Architecture

### The token pipeline

`compose.yaml:157` and `compose.yaml:178` set per-app Docker build contexts (`./frontend`,
`./website`). A repo-root `design/tokens.css` is therefore **outside both build contexts** and
neither Dockerfile can `COPY` it. Two alternatives were rejected:

- *Moving both build contexts to the repo root* — drags `node_modules`, `.venv`, and build
  artifacts into every image build and modifies working Docker configuration for a cosmetic
  gain.
- *Two hand-maintained copies* — defeats "edit one file".

The chosen mechanism: `design/tokens.css` is canonical. `scripts/sync-tokens.sh` and
`scripts/sync-tokens.ps1` write byte-identical copies to
`frontend/src/styles/tokens.generated.css` and `website/src/styles/tokens.generated.css`,
each prefixed with a `/* GENERATED — edit design/tokens.css and run scripts/sync-tokens */`
header. The generated copies **are committed**, because the Docker builds need them in
context. A gate regenerates and fails the build on any drift, so the copies cannot silently
diverge from the source.

### Token layers

**Primitive tokens** — the raw material. Palette ramps (`--color-gray-50` … `--color-gray-950`,
one accent ramp, success/warning/danger ramps), a type scale (`--font-size-xs` …
`--font-size-3xl`, `--font-weight-*`, `--line-height-*`), a spacing scale (`--space-1` …
`--space-16`), radii, shadows, durations and easings, and the breakpoints
`--bp-sm: 640px`, `--bp-md: 768px`, `--bp-lg: 1024px`.

**Semantic tokens** — what components reference. `--surface-page`, `--surface-raised`,
`--surface-sunken`, `--surface-overlay`, `--text-primary`, `--text-muted`, `--text-inverse`,
`--border-default`, `--border-strong`, `--accent`, `--accent-hover`, `--accent-contrast`,
`--danger`, `--danger-contrast`, `--success`, `--warning`, `--focus-ring`.

Two theme blocks map semantics to primitives: `:root` (light) and `:root[data-theme="dark"]`.
`@media (prefers-color-scheme: dark)` supplies the initial value; an explicit user choice
writes `data-theme` on `<html>` and persists to `localStorage`. A tiny inline script in
`frontend/index.html` and `Base.astro` applies the stored theme before first paint so the page
does not flash the wrong theme.

### React primitives — `frontend/src/design/`

One folder per primitive: `Component.tsx`, `Component.module.css`, `Component.test.tsx`.
Barrel export at `frontend/src/design/index.ts`.

Inventory: `Button`, `Input`, `Textarea`, `Select`, `Checkbox`, `Radio`, `Field`, `Card`,
`Alert`, `Badge`, `Table`, `Spinner`, `Skeleton`, `Modal`, `DropdownMenu`, `Tabs`, `Toast`,
`Pagination`, `Tooltip`, `EmptyState`, `AppShell`.

Behavioral requirements, not decoration:

- `Field` owns label association, hint text, error text, and the `aria-describedby` /
  `aria-invalid` wiring for whichever control it wraps. Controls do not each reinvent this.
- `Modal` renders in a portal, traps focus, closes on `Escape`, restores focus to the trigger,
  and marks background content inert.
- `DropdownMenu` is arrow-key navigable with `Home`/`End`, closes on `Escape` and outside
  click, and returns focus to its trigger.
- `Tabs` implements the roving-tabindex pattern with `role="tablist"`/`tab`/`tabpanel`.
- `Tooltip` opens on focus as well as hover, and is never the only carrier of information.
- `Toast` renders into an `aria-live="polite"` region; a `ToastProvider` exposes an imperative
  `useToast()`.
- Every interactive primitive renders a visible `--focus-ring` on `:focus-visible`.

### Astro primitives — `website/src/components/`

`Button.astro`, `Card.astro`, `Badge.astro`, `Container.astro`, `Section.astro`, plus
`SiteHeader.astro` and `SiteFooter.astro` consumed by `Base.astro`. These import the generated
token copy and nothing else.

### Application of the system

`AppShell` provides a header (product mark, organization switcher, notification bell, theme
toggle, user menu) and a sidebar (primary navigation, permission-gated) around a content
region. Below `--bp-md` the sidebar becomes a drawer opened by a header button, with focus
trapped while open.

Every existing React screen is restyled onto the primitives: the five auth pages, the home
page, the organization switcher, the member list, the role editor, the billing page, the
checkout return page, and Phase 4's notification bell/dropdown and preferences page. Each
data-fetching screen implements all four states explicitly — `Skeleton` while loading (not a
bare spinner), `EmptyState` with a primary action when empty, `Alert` with a retry on error,
and the loaded view. Forms show inline field-level errors via `Field`, disable and label the
submit button while pending, and move focus to an error summary on submission failure.

### Responsiveness

Mobile-first: base styles target small screens, `min-width` media queries add complexity
upward. Touch targets are at least 44px. The `Table` primitive documents and implements a
card-stack mode below `--bp-sm` rather than a horizontal scroll region. Layout uses flex and
grid with `minmax`/`clamp` in preference to breakpoint-switched fixed widths.

## Website content

**Existing pages** (`index`, `pricing`, `login`, `register`) are restyled and re-laid-out on
the new `Base.astro` with `SiteHeader`/`SiteFooter`.

**New pages:** `features`, `about`, `contact`, `faq`, `privacy`, `terms`, `404`, plus
`blog/index` + `blog/[slug]` and `resources/index` + `resources/[slug]`.

Legal pages (`privacy`, `terms`) ship as **clearly marked placeholder text** with a visible
banner stating they must be replaced with reviewed copy before launch. A template must not
ship plausible-looking legal text that a project could mistake for reviewed text.

**Content collections** (`website/src/content.config.ts`), schema-validated:

- `blog` — `title`, `description`, `pubDate`, `author`, `tags[]`, `draft`.
- `resources` — `title`, `description`, `category`, `order`.

Index pages list entries and filter by tag/category; detail pages render Markdown through a
`.prose` block styled from tokens. Drafts are excluded from production builds. RSS ships at
`/rss.xml` via `@astrojs/rss`. Two blog entries and two resource entries ship, each with
`PLACEHOLDER` in the title. `astro check`, already in the gate, type-checks the schemas.

## Documentation and showcase

`docs/design-system.md` covers: the full token reference; the rebrand procedure (edit
`design/tokens.css`, run `scripts/sync-tokens`, run the gate); the semantic-tokens-only rule
and why it exists; a per-primitive usage table with props; the responsive breakpoint contract;
and the measured WCAG AA contrast ratios for every semantic foreground/background pair in both
themes.

A `/design` route in the React app renders every primitive in every state across both themes.
It is dev-only — excluded from the production bundle by an `import.meta.env.DEV` guard on both
the route registration and the lazy import, so it does not ship in a generated product's build.
It is the manual visual check the automated gates deliberately do not attempt.

## Testing and gates

Added to `scripts/test.sh` and `scripts/test.ps1`:

1. **Token drift.** Regenerate both copies into a temporary location and compare against the
   committed files. Any difference fails.
2. **No hardcoded design values.** Scan `frontend/src` and `website/src` for hex colors,
   `rgb()`/`hsl()` literals, and px font-size/spacing declarations outside `design/tokens.css`
   and the two generated copies. **Ships with a deliberate-violation companion test** that
   plants a violation and asserts the check fails — matching the existing import-contract
   pattern, so a green suite is evidence the check actually ran rather than silently passing.
3. **No primitive drift.** Files under `frontend/src/pages/` must not render raw `<button>`,
   `<input>`, `<select>`, `<textarea>`, or `<table>` elements; they import from
   `frontend/src/design/`. `frontend/src/design/` itself is exempt. Also ships with a
   deliberate-violation companion test.
4. **Mobile viewport e2e.** A second Playwright project at 375×667 runs the identity and
   billing flows. Every page visited asserts
   `document.documentElement.scrollWidth <= document.documentElement.clientWidth` — horizontal
   overflow fails the build. No screenshot baselines.

Plus per-primitive vitest unit tests: render, each variant, disabled state, error state, and
the keyboard/focus behavior specified above for `Modal`, `DropdownMenu`, `Tabs`, and `Toast`.

## Acceptance criteria

- [ ] Editing only `design/tokens.css` (accent hue, font stack, radius scale) and running the
      sync script visibly rebrands both the React app and the Astro site.
- [ ] Every Phase 1–4 React screen is styled through the primitives; no raw HTML controls
      remain in `frontend/src/pages/`.
- [ ] Dark mode toggles, persists across reload, respects `prefers-color-scheme` on first
      visit, and does not flash the wrong theme on load.
- [ ] Every listed marketing page renders; blog and resources index/detail routes work; RSS
      validates; legal pages carry the placeholder banner.
- [ ] All identity and billing e2e flows pass at 375×667 with no horizontal overflow on any
      visited page.
- [ ] All four new gates pass, and both deliberate-violation companion tests fail when their
      violation is planted.
- [ ] `docs/design-system.md` records measured WCAG AA contrast ratios for both themes.
- [ ] `/design` renders every primitive in both themes and is absent from a production build.
- [ ] All seven services healthy from a cold volume (`docker compose down -v && up -d --build`).
- [ ] `scripts/test.sh` passes in full — `All checks passed.`
- [ ] `CLAUDE.md`, `AGENTS.md`, and `sprint_status.md` renumber the security review to Phase 6.
- [ ] `sprint_status.md` updated to reflect Phase 5 complete and Phase 6 next.
