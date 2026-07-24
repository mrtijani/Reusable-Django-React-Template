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
