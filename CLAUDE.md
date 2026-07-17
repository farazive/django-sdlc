# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A minimal Django app (project package `config`, single app `hello`) that serves as the target for an agentic SDLC pipeline. The app is small on purpose — the CI pipeline and the agent workflow around it are the actual deliverable. SQLite is the only database engine, used identically in local dev, tests, and CI. Static files are served in-process by WhiteNoise; there is no reverse proxy and no container.

## Commands

Everything runs on the host via `uv`. `uv run <cmd>` syncs the environment before executing, so there's no venv to activate and no install step to remember. Every `make` target is a thin wrapper over `uv run`.

```bash
make setup       # sync deps, install chromium, migrate, seed, generate .env — then exits
make run         # dev server in the foreground: http://localhost:8000/ (ctrl-c to stop)
make test        # pytest, unit + integration, excludes tests/e2e/
make lint        # ruff check + ruff format --check + makemigrations --check + uv lock --check
make e2e         # Playwright suite (tests/e2e/)
make seed        # re-run seed_demo
make reset-db    # delete the SQLite file, migrate, seed
make shell       # Django shell
make lock        # regenerate uv.lock from pyproject.toml
```

**Agent / CI loop**: `make lint && make test && make e2e`. Every one of those builds nothing, leaves nothing running, and exits — there's no ordering dependency between them and no state one leaks into the next. `make run` is for humans only and is never part of a pipeline.

## Architecture

**Request path:** browser → `runserver` → Django. WhiteNoise (`whitenoise.middleware.WhiteNoiseMiddleware`, right after `SecurityMiddleware`) is configured to serve everything under `/static/` in-process from `STATIC_ROOT` — no Nginx, no separate static file server.

**There is no WSGI server and no deploy path.** `gunicorn` and a `prod-smoke` stage both existed here and were removed deliberately: nothing deploys this app, it has no static assets of its own, and testing showed the stage caught nothing `make test` didn't already catch. `config/wsgi.py` remains as the entry point a future deploy would use. Re-adding a server is a real option the day there's somewhere to deploy to — see the note on static validation below, which is the coverage that went with it.

**Dependency management is uv, not pip/pip-tools.** Direct dependencies live in `pyproject.toml` (`[project].dependencies` for runtime, `[dependency-groups].dev` for tooling); `uv.lock` pins the full resolved graph and is committed. **Never hand-edit `uv.lock`** — change `pyproject.toml` and run `make lock`. `make lint` runs `uv lock --check`, so a stale lockfile fails CI. CI uses `uv sync --frozen`, which refuses to resolve and errors instead if the lock doesn't match.

**`SECRET_KEY` has no default and three separate suppliers.** `config/settings.py` does `SECRET_KEY = env("SECRET_KEY")` with no fallback, so a missing value is an `ImproperlyConfigured` at startup rather than a silent insecure default. Nothing changes that. What differs is who provides it:
- `make setup` generates a random key into `.env` (gitignored) — that's what `make run` uses.
- Tests get one from `pytest-env` (`[tool.pytest.ini_options].env` in `pyproject.toml`). It must live there rather than in a `conftest.py`, because pytest-django calls `django.setup()` during initial conftest loading — before a root `conftest.py` would be imported. The `D:` prefix means "default", so a real environment value still wins.
- `make lint`'s `makemigrations --check` needs Django to import but never serves a request, so the Makefile hands it an obvious dummy (`CHECK_ENV`).

No key is ever written to a file that's committed, or logged.

**Config via environment**: `config/settings.py` uses `django-environ`. `.env` is gitignored and optional — CI runs with no `.env` at all. `.env.example` is the committed reference. `DATABASE_URL` defaults to a `db.sqlite3` beside `manage.py`; `DEBUG` defaults to `False`; `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` are read the same way.

**`DEBUG=true` in the generated `.env` is deliberate and dev-only.** Without it `runserver` won't serve static files (it only auto-serves them under `DEBUG=True`) and nothing has run `collectstatic`, so WhiteNoise would have nothing to serve either.

**Static storage differs between serving and testing, and nothing currently validates static references.** `STATICFILES_BACKEND` defaults to WhiteNoise's `CompressedManifestStaticFilesStorage`, whose manifest is strict: every `{% static %}` reference must resolve against what `collectstatic` wrote. Tests never run `collectstatic`, so there's no manifest, and strict mode would raise on *every* reference — including valid ones. `pytest-env` therefore overrides the backend to plain `StaticFilesStorage` for tests.

The consequence, verified: a `{% static %}` reference to a file that doesn't exist now passes the whole pipeline. Nothing runs `collectstatic`, so nothing catches it. That's an accepted gap while the app has no static assets — but if you add real assets, close it, either by running `collectstatic` in a stage or by reinstating a smoke test that serves under the manifest backend. Do not "fix" a static failure by loosening `manifest_strict`.

**SQLite is case-sensitive on string comparison** — any case-insensitive behavior must be implemented explicitly in application code, never assumed from the database.

**The `user` table is a Django-managed model, not `auth_user`.** `hello.AppUser` (`hello/models.py`) maps to `db_table = "user"` via a normal migration-driven model — deliberately distinct from `django.contrib.auth`'s `auth_user` table, which still exists and backs `/admin/` login. Don't confuse the two.

**Forms follow the ModelForm idiom, not manual validation.** `hello/forms.py`'s `AppUserForm` derives its fields (and validators — e.g. `EmailField` format checking, `username`'s `unique=True` constraint) from `AppUser`'s field types. `phone_number` is explicitly overridden with a custom `forms.Field` subclass (`hello/fields.py::PhoneNumberField`) for bespoke normalization (`to_python` strips formatting chars) and validation (`validate` checks a regex). `hello/views.py::user_edit` follows the standard bind → `is_valid()` → `save()`/re-render-with-errors pattern (POST/redirect/GET on success).

**No service container.** "Services" are plain classes imported directly at the call site (see `hello/services/`) — Python's module cache gives singleton-like behavior for free. A settings-driven swappable implementation, if ever needed, is a dotted-path string loaded via `django.utils.module_loading.import_string()`, not autowiring.

**`hello/services/` is a package split for file-size reasons only, with no auto-discovery.** Every class must be re-exported by hand in `hello/services/__init__.py`. Contrast with `hello/management/commands/`, which Django scans automatically — every `.py` file there becomes a command named after the file (see `greet.py`, `seed_demo.py`), no registration required.

**Deterministic seed data**: `hello/management/commands/seed_demo.py` wipes `AppUser` and inserts a fixed set with explicit PKs, in a fixed order — no `random`/`faker`. `tests/factories.py` has a separate `factory_boy` `AppUserFactory` for test-time object creation.

**Logging**: `config/settings.py`'s `LOGGING` dict only wires up the `hello` logger (propagates to all `hello.*` submodules) to a console handler at `INFO`. Django's own loggers (`django.request`, etc.) use Django's default config.

## CI Context

- Never commit directly to the default branch — always branch, open a PR.
- Run `make lint && make test` before opening a PR. `make e2e` too if the change touches templates/views/forms.
- `.github/workflows/ci.yml` runs `lint`, `test`, `e2e` as separate jobs, each just calling the matching `make` target — no test/lint/build logic lives in the YAML itself. Keep it that way: the Makefile is the single definition of what each stage means, so local and CI cannot drift.
- The `e2e` job caches Playwright's browser download against the resolved Playwright version. A cache hit still runs `playwright install-deps` — the cached binary needs its system libraries regardless.
- See `docs/agent-rules.md` for the rules agents may never break.
