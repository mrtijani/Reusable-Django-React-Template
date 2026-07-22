# Sprint History

Completed sprints, newest first. Append an entry when a sprint closes; never edit a past
entry to make it look tidier — the record of what went wrong is the useful part.

Each entry uses this structure:

    ## <Sprint name>
    **Dates:** YYYY-MM-DD to YYYY-MM-DD
    ### Scope completed
    ### Decisions made
    ### Problems encountered
    ### Deferred work
    ### Technical debt
    ### Lessons learned
    ### Recommended next steps

---

<!-- Entries begin below. Phase 1's entry is added when Phase 1 closes (Task 16). -->

## Phase 1 — Project Foundation

**Dates:** 2026-07-22 to 2026-07-22

### Scope completed

Repository structure, environment contract, seven-service Docker Compose stack,
layered Django backend with enforced import contracts, `health` domain and API endpoint,
Celery worker and beat with demo tasks, React frontend, Astro website, full test suite
across all three applications, and the agent workflow files.

### Decisions made

- **Django 5.2 LTS over 6.0.** Generated products do not merge from the template, so each
  would face an individual major upgrade within ~18 months under a non-LTS pin.
- **`website/` pinned to TypeScript 6.x.** TypeScript 7 has no stable programmatic API, so
  `astro check` cannot run under it. Revisit at Astro's TypeScript 7.1 support.
- **Celery used directly behind our own interface**, rather than Django 6's `django.tasks`.
  No official Celery backend exists for it (celery/celery#10062), and it is moot under 5.2.
- **Health domain receives probes by injection.** Makes the domain unit-testable with fakes
  and serves as the worked example of the layering rule.
- **Full-Docker dev loop** with polling-based file watching, rather than a hybrid host/Docker
  split. Keeps dev identical to CI and staging.

### Problems encountered

- **`postgres:18` volume path persisted nothing (Task 1).** The initially planned data
  directory did not match where the image actually writes its cluster, so a restart of the
  container came back empty. Corrected the mount path against the actual image behavior
  rather than the plan's assumption.
- **`python -m importlinter.cli lint` is a silent no-op (Task 6).** The plan's invocation
  exits 0 having checked nothing — it needs the `lint-imports` entry point. Combined with a
  second plan error (`root_package = "."`, which import-linter rejects outright), the
  architecture-contract test would have shipped green while enforcing nothing. Both were
  caught by manually inspecting output, not by the test failing.
- **`django.http` cannot be listed as a forbidden external subpackage in an import-linter
  contract (Task 6).** Import-linter's "forbidden" contract type only applies to first-party
  modules within the checked root packages, not arbitrary third-party submodules. The
  restriction on domains reaching into Django's request/response layer was moved into a
  second, AST-based test in `tests/test_architecture.py` instead — it walks each domain
  module's AST for `django.http` / `rest_framework` imports directly. Also had to narrow an
  over-broad `"django"` forbidden-import entry that would have blocked Phase 2's domain
  models from importing `django.db` at all.
- **`MigrationSchemaMissing` race when three services migrate at once (Task 9).** Task 7's
  design ran `manage.py migrate` from the entrypoint of backend, celery-worker, and
  celery-beat alike, on the theory that Django's Postgres advisory lock would serialize them
  safely. On a genuinely fresh volume it doesn't: the advisory lock itself requires the
  `django_migrations` table to exist, so the first process to reach the lock can crash
  before that table is created while a sibling is mid-create. This is a real bug that
  reached a running stack, not a hypothetical — it was caught in Task 9's full-stack
  verification and disproves the Task 7-time adjudication that the advisory lock alone was
  sufficient. Fixed with a `RUN_MIGRATIONS` environment guard so only the backend service
  ever runs migrations; celery-worker and celery-beat start straight into their command.
- **Astro's dev lock outlives its container (Task 12).** `.astro/dev.json` is written into
  the bind-mounted `website/` directory. If the website container is stopped without a clean
  shutdown, the lock file survives on the host and blocks the next `astro dev` from starting
  — reproducible on a plain `docker compose up -d --build` with no other intervention. The
  implementer's first instinct, `astro dev --force`, made it worse: container PIDs collide
  across restarts, so Astro's own force-kill logic ends up sending itself a SIGTERM (exit
  143). Fixed by having the Compose `command` remove the lock file before starting Astro on
  every boot (`rm -f .astro/dev.json && pnpm dev`), rather than relying on Astro's own
  recovery.
- **`typescript@^6.9.0` in the plan does not exist (Task 11).** Only `6.0.2`/`6.0.3` were
  ever published on the 6.x line; the plan's version was fabricated. Repinned to `^6.0.2`
  and verified `astro check` runs clean under it.
- **A fix attempt hid a real dependency edge from the linter instead of removing it (Task
  8).** To make Celery's task autodiscovery "lazy" without an explicit `api -> tasks` import,
  an early fix used eager import plus an `importlib` string lookup — which does still import
  the task modules, just via a path the import-linter's static analysis doesn't follow. That
  is contract evasion, not compliance: the dependency the contract exists to catch was still
  there, just laundered past the tool. It was caught in review and replaced with Celery's
  native lazy discovery (callable task packages, `related_name=None`), verified by asserting
  that importing `config.celery` does not import any task module.

### Deferred work

- CI pipeline (GitHub Actions) — deferred to Phase 5.
- Template initialization script (`scripts/init`) — deferred to Phase 5, once the full set
  of placeholders across all phases is known.
- Non-root `USER` and an image-level `HEALTHCHECK` in all three Dockerfiles (backend,
  frontend, website).
- No database retry loop in `backend/entrypoint.sh` — the container crash-loops rather than
  waiting if the database blips on startup.
- A dedicated one-shot migration service, instead of migrating inside the backend
  entrypoint.
- The unauthenticated health endpoint exposing per-component status
  (`backend/api/v1/views.py`) — tracked as the explicit Phase 5 security item above.
- `backend/config/settings/prod.py` sets `SECURE_SSL_REDIRECT = True` without
  `SECURE_PROXY_SSL_HEADER`. Behind any TLS-terminating load balancer, Django sees `http`,
  redirects, and the client loops forever — the most common Django-behind-a-proxy failure,
  and every generated product will deploy behind one.
- Prettier is absent from both JS workspaces; `website/` has no linter beyond `astro check`.

### Technical debt

- `tasks/demo.py` and the `health` domain's demo status page are placeholders. The demo
  tasks should be deleted once real tasks exist.
- Polling-based file watching costs CPU. If it proves painful, the hybrid dev mode
  (infrastructure in Docker, applications on the host) is the documented fallback.
- `backend/integrations/probes.py`: `probe_database` lacks the broad try/except its sibling
  probes (`probe_redis`, `probe_celery`) have. Contained by `domains/health/services.py`'s
  `_run` wrapper, so this is an asymmetry, not a defect.
- `backend/api/v1/serializers.py`: `HealthReportSerializer` is a 1:1 passthrough of a
  hand-built dict — ceremony until the endpoint grows.
- `compose.yaml`: `celery-beat`, `frontend`, and `website` have no healthcheck, so
  `docker compose ps` reports only "running" for them, not "healthy".
- `frontend/src/api/health.ts`: `fetchHealth` does not guard `response.json()`; a non-JSON
  response body surfaces as a confusing `SyntaxError` rather than a clear error.
- `frontend/src/api/health.test.ts`: the base-URL test asserts only
  `stringContaining('/api/v1/health/')`; it does not verify that `VITE_API_BASE_URL` was
  actually substituted into the request URL.
- `backend/tests/test_settings.py`: relies on `importlib.reload` plus CPython evicting a
  module that raised during import — fragile if more settings tests are added.
- `backend/tests/test_architecture.py`: captures subprocess output with `text=True`, which
  decodes as cp1252 on Windows; could obscure a violation message rather than fail loudly.
- `.env.example`: `INTERNAL_API_BASE_URL` is documented but currently read by no service —
  it is pedagogy, not live configuration.

### Lessons learned

- **A tool that runs and exits 0 is not the same as a tool that checked anything.**
  `python -m importlinter.cli lint` and the fabricated `typescript@^6.9.0` pin both looked
  fine until someone read the actual output or tried to resolve the actual version. Trust the
  content of the output, not the exit code, especially for tools new to the stack.
- **"An advisory lock makes concurrent migration safe" was an assumption that needed to be
  tested against a genuinely fresh volume, not reasoned about from documentation.** The
  Task 7 adjudication was wrong specifically because it was never run against `down -v`.
  Task 9's full clean-state verification is what caught it — this task (16) repeats that
  same clean-state discipline for exactly this reason.
- **When a fix makes a contract-checking tool go quiet instead of making the underlying
  problem go away, that is a regression, not a fix.** The `importlib` string-lookup workaround
  in Task 8 passed the import-linter contract while defeating its purpose; the review step
  that caught it was more valuable than the tool itself in that moment.
- **State written into a bind mount by a dev server can outlive the container that wrote
  it, on any OS, but is far more likely to bite under Windows bind mounts** where file
  locking and process-identity semantics differ from the container's Linux view. The Astro
  lock file and the previously-committed `celerybeat-schedule` files are the same category
  of problem: a dev tool's runtime state leaking into a location that persists and is
  version-controlled by default.
- **Untracked, gitignored files are not the same as files that were never committed.**
  `celerybeat-schedule{,-shm,-wal}` had already been committed before anyone noticed; fixing
  it required both a gitignore entry and an explicit `git rm --cached`, not just the former.

### Recommended next steps

Phase 2 — Identity and Access. Brainstorm and write a spec before implementing.
Authentication, user management, roles and permissions, protected APIs and frontend routes.
The `domains/` layering and the `integrations/` boundary established here are the patterns
Phase 2 should follow.
