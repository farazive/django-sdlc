# Pipeline Readiness Checklist

**Goal:** bring this Django project to a state where an agentic SDLC pipeline can be built on top of it.

**Scope boundary — read this first.**
Do **not** add new features, validation rules, business logic, or endpoints. Do not add uniqueness constraints, error-code contracts, or field validation. The app's *behaviour* stays exactly as it is today. This task is entirely about reproducibility, testability, and CI. If you believe a behaviour change is required to complete an item, stop and ask.

**Definition of done for the whole task:**
A fresh clone on a machine that has never seen this project runs `make setup && make test && make lint && make e2e` and all three pass, with zero manual steps and no reference to any local path, local database, or local credential.

---

## 1. Secrets and history

- [ ] Run `gitleaks detect --no-git` and `gitleaks detect` (full history). Report every finding. Do not proceed past this item until findings are zero or explicitly cleared.
- [ ] Grep history for `.env`, `settings.py` credentials, `*.sql`, `*.dump`, `*.sqlite3`. Report anything found.
- [ ] `.gitignore` covers: `.env`, `*.sqlite3`, `__pycache__/`, `.pytest_cache/`, `htmlcov/`, `.coverage`, `staticfiles/`, `node_modules/`, `test-results/`, `playwright-report/`.

## 2. Configuration

- [ ] No credentials, hostnames, or secrets anywhere in `settings.py`. All config via environment variables.
- [ ] Use `django-environ`. `DATABASE_URL`, `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` all read from env.
- [ ] `SECRET_KEY` has no default in code. Missing env var = loud startup failure, not a fallback.
- [ ] Commit `.env.example` with every required key present and dummy values. This is the contract; keep it accurate.

## 3. Dependencies

- [ ] `requirements.txt` — runtime deps, fully pinned (`==`, exact versions).
- [ ] `requirements-dev.txt` — pytest, pytest-django, pytest-cov, factory-boy, playwright, pytest-playwright, ruff.
- [ ] Both install cleanly into a fresh venv on Python 3.12. Verify by actually doing it.
- [ ] Record the exact Python version in `.python-version`.

## 4. Database — migrate MySQL to SQLite

Do this **before** writing any tests (section 7). The characterization baseline must describe the app on the database it is keeping.

- [ ] Grep the codebase for raw SQL (`.raw(`, `cursor.execute`, `RunSQL`) and MySQL-specific field types or options. Report findings **before** changing anything. If any exist, stop and ask.
- [ ] Switch `DATABASE_URL` to SQLite. No `mysqlclient` / `PyMySQL` in `requirements.txt` afterwards.
- [ ] Database file lives at a path set by env var, gitignored, never committed.
- [ ] Migrations run clean from an empty SQLite file.
- [ ] Same engine everywhere: local, tests, CI. No per-environment database switching.
- [ ] Note in `CLAUDE.md`: SQLite is case-sensitive on string comparison. Any case-insensitive behaviour must be implemented explicitly in application code, never assumed from the database.

## 5. Migrations

- [ ] All migrations committed. No pending model changes.
- [ ] `python manage.py makemigrations --check --dry-run` exits 0. This becomes a CI gate — model drift must fail the build.
- [ ] Migrations run clean from an empty database.

## 6. Deterministic seed data

- [ ] Management command `python manage.py seed_demo` that wipes and inserts a fixed, known set of users.
- [ ] Fully deterministic — same rows, same IDs, same order, every run. No `random`, no `faker` without a fixed seed, no `timezone.now()` in seeded values.
- [ ] `factory_boy` factories for test-time object creation, separate from the seed command.

## 7. Test suite (characterization only)

Write tests that **describe what the app does today**, including anything that looks like a bug. Do not fix behaviour. If a test documents something that seems wrong, add `# CHARACTERIZATION: current behaviour, not necessarily correct` above it and move on.

- [ ] `pytest.ini` / `pyproject.toml` configured for pytest-django. `conftest.py` at repo root.
- [ ] Home page: returns 200, lists seeded users, correct template.
- [ ] Edit form GET: returns 200 for existing user, renders current values.
- [ ] Edit form GET: whatever currently happens for a non-existent ID (assert reality, not ideals).
- [ ] Edit POST: valid change persists, redirects as currently implemented.
- [ ] Edit POST: whatever currently happens on bad input (assert reality).
- [ ] Model-level test for each field's current behaviour.
- [ ] Coverage baseline recorded. Report the number; do not chase a target.

## 8. Linting

- [ ] `ruff` configured in `pyproject.toml` for both lint and format.
- [ ] `ruff check .` and `ruff format --check .` both pass. Fix violations mechanically — no logic changes.
- [ ] Keep the ruleset small and fast. This gate runs on every agent PR.

## 9. Playwright E2E

- [ ] `pytest-playwright` wired to Django's `live_server` fixture.
- [ ] Exactly **one** smoke test: load home page, click edit on a seeded user, change a field, save, assert the change appears in the list.
- [ ] Runs headless. Deterministic. No `sleep()` — use Playwright's auto-waiting locators.
- [ ] E2E tests live in `tests/e2e/` and are excluded from the default `make test` run.

## 10. Canonical commands

A `Makefile` at repo root. Every operation has exactly one entrypoint. These names are a contract — agents and CI will both call them.

- [ ] `make setup` — venv, deps, migrate, seed
- [ ] `make test` — unit + integration, excludes e2e
- [ ] `make lint` — ruff check + format check + `makemigrations --check`
- [ ] `make e2e` — Playwright suite
- [ ] `make seed`
- [ ] `make reset-db` — delete the SQLite file, migrate, seed

## 11. CI

- [ ] `.github/workflows/ci.yml`, triggers on `push` and `pull_request`.
- [ ] No database service container needed. SQLite is created fresh per run.
- [ ] Jobs: `lint`, `test`, `e2e`. Each calls the corresponding `make` target — no logic duplicated into YAML.
- [ ] Job names are stable and unique. They become required status checks.
- [ ] Pip cache enabled. Playwright browser cache enabled.
- [ ] Green on the current codebase before this task is considered done.

## 12. Agent-facing docs

- [ ] `CLAUDE.md` at repo root:
  - Stack, layout, where things live
  - The `make` targets and when to use each
  - Conventions actually observable in the existing code
  - A `## CI Context` section: never commit to main, always branch, run `make lint && make test` before opening a PR
- [ ] `docs/constitution.md` — non-negotiables:
  - Files agents may never modify: `.github/workflows/**`, `settings.py`, `Makefile`, `docs/constitution.md`
  - Migrations may only be added, never edited or deleted
  - No new runtime dependencies without explicit approval
  - Tests may never be deleted or marked skip/xfail to make a build pass
- [ ] `specs/` directory with `.gitkeep`.

---

## Report back

When done, report:

1. Secret scan results (item 1) — verbatim.
2. Raw SQL / MySQL-specific findings from item 4, and what the swap required.
3. Coverage percentage and the list of characterization tests written.
4. Anything you found that looks like a bug but that you left alone per the scope boundary. **List these explicitly** — they are candidate tickets.
5. Any item you could not complete, and why.
6. Confirmation that a fresh clone passes `make setup && make test && make lint && make e2e`.
