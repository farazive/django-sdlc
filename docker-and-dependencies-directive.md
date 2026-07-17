# Directive: Docker as the Only Path + Dependency Corrections

This supersedes section 3 (Dependencies) of the pipeline readiness checklist and amends sections 10 and 11.

**Decision: Docker is the only way this app runs.** Local development, tests, lint, e2e, and CI all execute inside the container. There is no host venv. There is no second path. If an instruction anywhere else implies a host-level `python` or `pip` invocation, it is superseded by this document.

The scope boundary from the original checklist still applies: **no feature changes, no validation rules, no business logic.** If any item here appears to require a behaviour change, stop and ask.

---

## 1. Establish ground truth before pinning anything

Do this first and report the output verbatim. Do not guess, and do not carry over version numbers from any previous plan.

- [ ] Current Django version — actual, from the running environment.
- [ ] Full current dependency set (`pip freeze`).
- [ ] Contents of `entrypoint.sh`, verbatim.
- [ ] Confirm the base image is `python:3.12-slim`. If it is not, stop and report — a Python version change is a real change and must be a deliberate decision, not a side effect of this task.

Report all four before making changes.

## 2. Dependency management — pip-tools, not hand-pinned

Hand-pinning direct dependencies with `==` leaves every transitive dependency floating. A fresh clone months from now resolves a different tree, and CI can turn red on a PR that changed nothing. That ambiguity is unacceptable in a repo whose purpose is to isolate agent behaviour.

- [ ] Add `pip-tools` to the dev dependency set.
- [ ] `requirements.in` — direct runtime deps only, unpinned or loosely constrained. Contents: `django`, `gunicorn`, `django-environ`, `whitenoise`.
- [ ] `requirements-dev.in` — starts with `-c requirements.txt` (constrain against runtime pins), then: `pytest`, `pytest-django`, `pytest-cov`, `factory-boy`, `playwright`, `pytest-playwright`, `ruff`, `pip-tools`.
- [ ] Generate `requirements.txt` and `requirements-dev.txt` via `pip-compile --generate-hashes`. Both are committed. Both are fully pinned including transitives.
- [ ] **Never hand-edit the generated `.txt` files.** Note this in `CLAUDE.md` and add it to `docs/constitution.md` as a non-negotiable.
- [ ] Compile inside the container, so the resolved tree matches the runtime platform.
- [ ] Remove `mysqlclient`. Remove `python-dotenv` (superseded by `django-environ`).

## 3. Dockerfile — three stages

Existing file is single-stage and carries a MySQL build toolchain. Restructure it.

- [ ] `base` — `python:3.12-slim`. Keep the existing `PYTHONDONTWRITEBYTECODE=1` and `PYTHONUNBUFFERED=1`. Install runtime deps from `requirements.txt`.
- [ ] **Remove `default-libmysqlclient-dev`, `pkg-config`, and `gcc`.** These exist only to build `mysqlclient`. With SQLite there is nothing to compile — no `apt-get` layer should remain unless something else provably needs it. Report the image size before and after.
- [ ] `dev` — extends `base`. Installs `requirements-dev.txt`, then `playwright install --with-deps chromium`.
- [ ] `runtime` — extends `base`. App code, `collectstatic` run **at build time**, gunicorn. No dev deps, no browsers, no source mount.

**Entrypoint rule:** `ENTRYPOINT` is declared **only in the `runtime` stage**. It must not exist in `base` or `dev`.

Every `make` target runs via `docker compose run --rm`, which fires the entrypoint. If the entrypoint does migrate/collectstatic work, every single `make test` pays for it — a slow inner loop, and a class of failure that has nothing to do with the code under test. Move `collectstatic` into the `runtime` build layer where it belongs; it is a build artifact, not a startup step.

- [ ] `.dockerignore`: `.git`, `.venv`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `htmlcov/`, `.coverage`, `node_modules/`, `test-results/`, `playwright-report/`, `*.sqlite3`, `.env`.

## 3a. Static files — WhiteNoise, no nginx

nginx is removed from this project entirely. Delete the service, the `nginx/` config directory, and the `static_volume`.

- [ ] Add `whitenoise` to `requirements.in`.
- [ ] `WhiteNoiseMiddleware` directly after `SecurityMiddleware` in `MIDDLEWARE`.
- [ ] `STATIC_ROOT` set; `collectstatic` runs in the `runtime` build stage.
- [ ] Gunicorn serves the app; WhiteNoise serves static in-process. There is no reverse proxy in this repo.

## 4. File ownership — do not skip this

The container writes files onto the bind-mounted source tree: migrations, `__pycache__`, coverage output, and any code an agent generates. If the container runs as root, those files land on the host owned by root, and subsequent host-side tooling cannot edit them. This will break the agent workflow, and it will look like an agent failure rather than a permissions failure.

- [ ] Create a non-root user in the image.
- [ ] Pass host `UID`/`GID` as build args and create the user with those IDs.
- [ ] `Makefile` supplies them: `UID=$(shell id -u) GID=$(shell id -g)`.
- [ ] Verify explicitly: run `make test` from a clean tree, then confirm every newly created file on the host is owned by the host user, not root. Report the result of this check.

## 5. SQLite location — named volume, not bind mount

The database file must not live on the bind-mounted source tree. SQLite over a bind mount is prone to locking issues, it pollutes the working tree, and it risks being committed.

- [ ] Named volume mounted at `/data`.
- [ ] `DATABASE_URL=sqlite:////data/db.sqlite3` (four slashes — absolute path).
- [ ] `.env.example` shows this exact form.
- [ ] `make reset-db` removes the file inside the volume, migrates, seeds.
- [ ] In CI, no volume is needed — the database is created fresh inside the container each run.

## 6. Compose

The current file has three services and a database. Replace it.

**`dev` service — the only service that starts by default.**

- [ ] Builds `target: dev`, with `UID`/`GID` build args.
- [ ] Source tree bind-mounted for live editing.
- [ ] `/data` named volume for the SQLite file.
- [ ] **No `restart:` policy.** A restarting container masks boot failures — it looks alive when it isn't. Dev and CI both need crashes to be loud.
- [ ] `env_file` must not hard-fail when absent. There is no `.env` in CI:
      ```yaml
      env_file:
        - path: .env
          required: false
      ```
- [ ] No `container_name`. No exposed database port — SQLite is a file.

**`prod` profile — does not start unless explicitly requested.**

- [ ] Single `web` service under `profiles: ["prod"]`, building `target: runtime`.
- [ ] No source bind mount. No `/data` volume. Fresh SQLite inside the container.
- [ ] Port published so it can be curled.
- [ ] `restart: unless-stopped` is fine here and nowhere else.
- [ ] **Delete the `db` service, all `MYSQL_*` variables, the `mysql_data` volume, the `nginx` service, and the `static_volume`.**

**The line that keeps this honest:** nothing in the inner loop may depend on the prod profile. `make setup`, `lint`, `test`, and `e2e` must all pass with the prod profile never started.

## 7. Make targets — the contract

Every target runs via `docker compose run --rm`. **Use `run --rm`, not `exec`.** `exec` requires an already-running container and will fail from a cold start or in CI; `run --rm` works from nothing and cleans up after itself.

- [ ] `make setup` — build the `dev` image, migrate, seed. From a fresh clone with only Docker installed, this must be sufficient.
- [ ] `make test` — pytest, unit + integration, excludes `tests/e2e/`
- [ ] `make lint` — `ruff check` + `ruff format --check` + `makemigrations --check --dry-run` + `pip-compile --quiet --check` on both `.in` files
- [ ] `make e2e` — Playwright suite
- [ ] `make seed`
- [ ] `make reset-db`
- [ ] `make shell` — interactive shell in the dev container
- [ ] `make prod-smoke` — build `runtime`, start it, poll `/` for 200, tear down. Same command CI calls.
- [ ] No target requires a host-level `python`, `pip`, or `venv`. Docker is the only host prerequisite.

## 8. CI

- [ ] `.github/workflows/ci.yml`, triggers on `push` and `pull_request`.
- [ ] No service containers. No host Python setup step.
- [ ] Build the `dev` image with `docker/build-push-action` and `cache-from`/`cache-to: type=gha`. Without layer caching, every run reinstalls the Playwright browsers.
- [ ] Jobs `lint`, `test`, `e2e` each call the corresponding `make` target. **No command logic duplicated into YAML** — if CI and local can drift, they will.
- [ ] Fourth job `prod-smoke`: build the `runtime` target, start it, poll `/` until it returns 200, fail on timeout. This is where deployability gets verified — it catches the collectstatic-broke and gunicorn-won't-boot failures that the dev stage never sees. Keep it under a minute.
- [ ] Job names stable and unique; they become required status checks.
- [ ] Green on the current codebase before this task is done.

## 9. Cleanup

- [ ] No `venv`/`virtualenv` instructions remain in `README.md`, `CLAUDE.md`, or any script.
- [ ] `docs/constitution.md` non-negotiables updated:
  - Agents may never modify: `.github/workflows/**`, `Dockerfile`, `docker-compose.yml`, `Makefile`, `config/settings.py`, `docs/constitution.md`
  - Generated requirement `.txt` files are never hand-edited — change the `.in` and recompile
  - No new runtime dependency without explicit approval
  - Tests are never deleted, skipped, or xfailed to make a build pass

---

## Report back

1. Ground truth from item 1 — all four, verbatim, including `entrypoint.sh`.
2. What you removed: confirm the `db`, `nginx`, `mysql_data`, and `static_volume` are gone, and that no `mysqlclient` build toolchain remains in the image.
3. Image size before and after removing the MySQL build dependencies.
4. Result of the file-ownership verification in item 4.
5. Final image sizes for `dev` and `runtime`.
6. Wall-clock time for `make setup` from a cold cache, and for `make test`.
7. Anything you could not complete, and why.
8. Confirmation that a fresh clone with **only Docker installed** passes `make setup && make lint && make test && make e2e && make prod-smoke`.
