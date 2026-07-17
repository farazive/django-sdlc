# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A Django hello-world app demonstrating a full local stack: Django ORM against MySQL, Gunicorn, and Nginx as a reverse proxy, all wired together with Docker Compose. Project package is `config`, the only app is `hello`.

## Commands

Everything runs inside Docker; there is no local virtualenv, and Django is not installed on the host.

```bash
docker compose up -d --build      # build + start db, web, nginx
docker compose logs web --tail 50 # gunicorn/migration/collectstatic output
docker compose down                # stop (named volumes mysql_data, static_volume persist)
```

Run any `manage.py` command inside the `web` container:

```bash
docker compose exec web python manage.py <command>
docker compose exec -it web python manage.py createsuperuser   # -it needed for interactive prompts
docker compose exec web python manage.py makemigrations        # after changing hello/models.py
docker compose exec web python manage.py test
```

No local build/lint/test tooling is configured in this repo (no Makefile, no linter config, no CI). If asked to add tests, use `python manage.py test`.

App is served through Nginx on `http://localhost:8080/`. `web` does not publish a port itself — only `nginx` (8080→80) and `db` (3306→3306, for external DB clients) do.

## Architecture

**Request path:** browser → `nginx` (port 8080, `nginx/nginx.conf`) → `gunicorn` (`web` container, port 8000 internal) → Django. Nginx serves `/static/` directly from the `static_volume` (populated by `collectstatic` in `entrypoint.sh`); everything else is proxied to Django.

**Startup sequence** (`entrypoint.sh`, runs as the container's ENTRYPOINT): waits for MySQL to accept TCP connections on `MYSQL_HOST:MYSQL_PORT`, runs `migrate --noinput`, runs `collectstatic --noinput`, then `exec`s the Dockerfile's `CMD` (gunicorn). Migrations and static collection therefore happen automatically on every container start/rebuild — no manual step needed after a `models.py` change once a migration file exists.

**Config via environment**: `config/settings.py` loads `.env` via `python-dotenv` (for running `manage.py` outside Docker) and reads everything else from `os.environ` — `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `MYSQL_*`. Inside Docker, `docker-compose.yml`'s `env_file: .env` injects these directly; `.env` is gitignored, `.env.example` is the committed template. `MYSQL_HOST` is `db` (the Compose service name) — the app never talks to `localhost` for the database.

**Nginx must forward the port-qualified Host header.** `proxy_set_header Host $http_host;` (not `$host`, which strips the port) — otherwise Django's CSRF Origin check rejects same-origin POSTs because `request.get_host()` won't match the browser's `Origin: http://localhost:8080`. If you ever change the exposed port/host, update both `CSRF_TRUSTED_ORIGINS` in `.env` and this Nginx setting stays as `$http_host`.

**The `user` MySQL table is a Django-managed model, not `auth_user`.** `hello.AppUser` (`hello/models.py`) maps to `db_table = "user"` via a normal migration-driven model — deliberately distinct from `django.contrib.auth`'s `auth_user` table, which still exists and backs `/admin/` login. Don't confuse the two when querying via DBeaver or `dbshell`.

**Forms follow the ModelForm idiom, not manual validation.** `hello/forms.py`'s `AppUserForm` derives its fields (and their validators — e.g. `EmailField` format checking, `username`'s `unique=True` constraint) from `AppUser`'s field types. `phone_number` is the one field explicitly overridden with a custom `forms.Field` subclass (`hello/fields.py::PhoneNumberField`) to get bespoke normalization (`to_python` strips formatting chars) and validation (`validate` checks a regex) beyond what a plain `CharField` would guess. `hello/views.py::user_edit` follows the standard bind → `is_valid()` → `save()`/re-render-with-errors pattern (POST/redirect/GET on success).

**No service container.** There is no Symfony-style DI container in Django. "Services" are plain classes imported directly at the call site (see `hello/services/`) — Python's module cache is what gives you singleton-like behavior for free. When a settings-driven swappable implementation is genuinely needed, the idiom is a dotted-path string in `settings.py` loaded via `django.utils.module_loading.import_string()` (see how Django itself does this for `EMAIL_BACKEND`/`STORAGES`), not autowiring.

**`hello/services/` is a package split for file-size reasons only, with no auto-discovery.** Every class must be re-exported by hand in `hello/services/__init__.py` (`from .user_audit_logger import UserAuditLogger`) for `from hello.services import X` to work — adding a new file there does nothing on its own. Contrast this with `hello/management/commands/`, which Django's `manage.py` machinery does scan automatically: every `.py` file placed there becomes a command named after the file (see `greet.py`), no registration required.

**Logging**: `config/settings.py`'s `LOGGING` dict only wires up the `hello` logger (propagates to all `hello.*` submodules) to a console handler at `INFO`. Django's own loggers (`django.request`, etc.) use Django's default config, not this one.
