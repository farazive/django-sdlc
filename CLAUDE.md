# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A Django hello-world app (project package `config`, single app `hello`) that serves as the target for an agentic SDLC pipeline. It runs entirely inside Docker — there is no host venv, no host Python, and no host `pip`. SQLite is the only database engine, used identically in local dev, tests, and CI. Static files are served in-process by WhiteNoise; there is no reverse proxy.

## Commands

**Docker is the only execution path.** Every operation goes through the `Makefile`, which wraps `docker compose run --rm dev <command>`. Never run `python`/`pip`/`manage.py` on the host — there's nothing installed there to run it with.

```bash
make setup       # build the dev image, migrate, seed_demo — then exits, nothing left running
make up          # start the dev server in the background: http://localhost:8000/
make down        # stop it
make test        # pytest, unit + integration, excludes tests/e2e/
make lint        # ruff check + ruff format --check + makemigrations --check --dry-run + pip-compile --check
make e2e         # Playwright suite (tests/e2e/)
make seed        # re-run seed_demo
make reset-db    # delete the SQLite file, migrate, seed
make shell       # interactive bash in the dev container
make lock        # regenerate requirements.txt / requirements-dev.txt from the .in files
make prod-smoke  # build the runtime image, start it on :8001, poll for 200, tear down
```

No target requires anything on the host besides Docker (and `curl`, used only by `prod-smoke`'s poll loop).

**Two different loops, don't mix them up:**
- **Human, browsing locally**: `make setup` once, then `make up` / `make down` as needed.
- **Agent / CI**: `make setup && make lint && make test && make e2e && make prod-smoke` — this never calls `up`. Every target here builds, does its work, and exits; none of them leave a container running, so there's no ordering dependency between them and no state one target can leak into the next.

## Architecture

**Request path:** browser → `gunicorn` (the `runtime`-stage container's `CMD`) → Django. WhiteNoise (`whitenoise.middleware.WhiteNoiseMiddleware`, right after `SecurityMiddleware`) serves everything under `/static/` in-process from `STATIC_ROOT` — no Nginx, no separate static file server.

**Dockerfile has three stages** (`base` / `dev` / `runtime`):
- `base` installs pinned runtime deps from `requirements.txt` and creates the non-root `appuser` (UID/GID passed as build args, matching the host user — see below).
- `dev` adds `requirements-dev.txt` and `playwright install --with-deps chromium`. Has no `ENTRYPOINT`/`CMD` — every invocation is `docker compose run --rm dev <command>`. This is the stage every `make` target runs against.
- `runtime` bakes `collectstatic` in at **build time** (not container startup — it's a build artifact) and owns the only `ENTRYPOINT` (`entrypoint.sh`: `migrate --noinput` then `exec "$@"`). Used only by the `prod` Compose profile, which is off by default; `make setup/test/lint/e2e` never start it.

**File ownership**: the `dev` container's bind-mounted source tree means anything the container writes (migrations, `__pycache__`, coverage output, agent-generated code) must be owned by the host user, not root. `Makefile` exports `UID`/`GID` (via Make's `export`, not a shell `export UID=...` — bash treats `UID` as a readonly builtin, so that specific spelling only works through Make's env-passing mechanism) and `docker-compose.yml` passes them as build args to create `appuser` with matching IDs.

**SQLite location**: named volume `sqlite_data` mounted at `/data` for the `dev` service; `DATABASE_URL=sqlite:////data/db.sqlite3` (four slashes — scheme + absolute path). The `prod` profile gets a fresh, unmounted SQLite file inside the container on every start. **SQLite is case-sensitive on string comparison** — any case-insensitive behavior must be implemented explicitly in application code, never assumed from the database.

**Ports**: `dev` publishes `8000` (browse it via `make up`); the `prod` profile publishes `8001` — deliberately different so `make prod-smoke` can run at any time without contending for the port a human might have `make up` holding. `prod-smoke` polls `http://localhost:8001/`.

**`dev` vs `prod` SECRET_KEY handling differs on purpose.** `dev`'s compose environment has `SECRET_KEY: ${SECRET_KEY:-dev-only-insecure-key-...}` — a throwaway default so a fresh clone with no `.env` still boots; acceptable because it's never anything but a local/CI sandbox. `web` (the `prod` profile) instead uses the bare pass-through form `environment: [SECRET_KEY, ...]` — inherit from the invoking shell if set, omit if not. It deliberately has **no default and no `${VAR:?...}` guard in the compose file**: Compose interpolates `${VAR:?...}` at parse time for the *whole* file, before profile filtering, so a required-var guard there would break every command (`make up`, `test`, `lint`, `down`) even though none of them touch `web`. The actual "missing secret = loud failure" guard lives where it belongs, in `config/settings.py` (`SECRET_KEY = env("SECRET_KEY")`, no default → `ImproperlyConfigured`). `make prod-smoke` generates its own throwaway key at run time via the already-built `runtime` image (`docker run --rm --entrypoint python django-pipeline-runtime:local -c "import secrets; ..."` — the `--entrypoint` override is required, since the image's real `ENTRYPOINT` runs `migrate` first and would otherwise swallow the one-off command); the key is never written to a file, logged, or committed.

**`dev`'s `DEBUG`/`ALLOWED_HOSTS` are hardcoded in `docker-compose.yml`, not left to `.env`.** Without `DEBUG=true`, `manage.py runserver` won't serve static files at all (it only auto-serves them under `DEBUG=True`), and the `dev` image never runs `collectstatic` — so WhiteNoise would have nothing to serve either. This is dev-only; the `prod` profile stays `DEBUG=False` and picks up `ALLOWED_HOSTS` from `.env` normally.

**Dependency management is pip-tools, not hand-pinned.** `requirements.in` / `requirements-dev.in` list direct dependencies loosely; `requirements.txt` / `requirements-dev.txt` are fully pinned with hashes, generated via `pip-compile --generate-hashes --allow-unsafe`, and committed. **Never hand-edit the generated `.txt` files** — change the `.in` file and run `make lock`.

**Config via environment**: `config/settings.py` uses `django-environ`. `SECRET_KEY` has no default — a missing env var is a loud startup failure, not a silent fallback. `DATABASE_URL`, `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` are all read the same way. `.env` is gitignored and optional (`env_file` is `required: false` in Compose, so CI runs with no `.env` at all); `.env.example` is the committed contract.

**The `user` table is a Django-managed model, not `auth_user`.** `hello.AppUser` (`hello/models.py`) maps to `db_table = "user"` via a normal migration-driven model — deliberately distinct from `django.contrib.auth`'s `auth_user` table, which still exists and backs `/admin/` login. Don't confuse the two.

**Forms follow the ModelForm idiom, not manual validation.** `hello/forms.py`'s `AppUserForm` derives its fields (and validators — e.g. `EmailField` format checking, `username`'s `unique=True` constraint) from `AppUser`'s field types. `phone_number` is explicitly overridden with a custom `forms.Field` subclass (`hello/fields.py::PhoneNumberField`) for bespoke normalization (`to_python` strips formatting chars) and validation (`validate` checks a regex). `hello/views.py::user_edit` follows the standard bind → `is_valid()` → `save()`/re-render-with-errors pattern (POST/redirect/GET on success).

**No service container.** "Services" are plain classes imported directly at the call site (see `hello/services/`) — Python's module cache gives singleton-like behavior for free. A settings-driven swappable implementation, if ever needed, is a dotted-path string loaded via `django.utils.module_loading.import_string()`, not autowiring.

**`hello/services/` is a package split for file-size reasons only, with no auto-discovery.** Every class must be re-exported by hand in `hello/services/__init__.py`. Contrast with `hello/management/commands/`, which Django scans automatically — every `.py` file there becomes a command named after the file (see `greet.py`, `seed_demo.py`), no registration required.

**Deterministic seed data**: `hello/management/commands/seed_demo.py` wipes `AppUser` and inserts a fixed set with explicit PKs, in a fixed order — no `random`/`faker`. `tests/factories.py` has a separate `factory_boy` `AppUserFactory` for test-time object creation.

**Logging**: `config/settings.py`'s `LOGGING` dict only wires up the `hello` logger (propagates to all `hello.*` submodules) to a console handler at `INFO`. Django's own loggers (`django.request`, etc.) use Django's default config.

## CI Context

- Never commit directly to the default branch — always branch, open a PR.
- Run `make lint && make test` before opening a PR. `make e2e` too if the change touches templates/views/forms.
- `.github/workflows/ci.yml` runs `lint`, `test`, `e2e`, `prod-smoke` as separate jobs, each just calling the matching `make` target — no test/lint/build logic lives in the YAML itself.
- See `docs/constitution.md` for files agents may never modify and other non-negotiables.
