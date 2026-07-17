# django-pipeline

A deliberately small Django app (list users, edit a user, SQLite) that exists to
carry a full CI/SDLC pipeline that coding agents work inside.

The app is the fixture. The pipeline is the point.

## Quick start

Requires [uv](https://docs.astral.sh/uv/) and `make`. No system Python setup, no
virtualenv activation, no Docker — `uv` handles the interpreter and the venv.

```bash
make setup   # sync deps, install chromium, migrate, seed, generate a local .env
make run     # http://localhost:8000/
```

## The pipeline

```bash
make lint    # ruff check + ruff format --check + migration drift + uv lock --check
make test    # pytest, unit + integration (excludes tests/e2e/)
make e2e     # Playwright browser test against a live server
```

`.github/workflows/ci.yml` runs those three as separate jobs, and each job's only
real step is the matching `make` target. No test or lint logic lives in the YAML,
so what CI runs and what you run locally cannot drift apart.

Other targets: `make seed`, `make reset-db`, `make shell`, `make lock`.

## Layout

| Path | What's there |
| --- | --- |
| `config/` | Project package — settings, URLs, WSGI/ASGI |
| `hello/` | The single app: `AppUser` model, form, views, services |
| `tests/` | Unit and integration tests; `tests/e2e/` holds the Playwright suite |
| `docs/agent-rules.md` | Rules agents must follow in this repo |
| `CLAUDE.md` | Architecture notes and the reasoning behind non-obvious choices |

## Conventions worth knowing

**Dependencies live in `pyproject.toml`, pinned by `uv.lock`.** Both are
committed. Add a dependency by editing `pyproject.toml` and running `make lock`;
`make lint` fails if the lockfile has drifted.

**`SECRET_KEY` has no default.** A missing one is a startup failure rather than a
silent insecure fallback. `make setup` writes a generated key into `.env`
(gitignored); tests supply their own via `pytest-env`. Nothing commits a key.

**SQLite everywhere** — local, tests, and CI — so there's no engine mismatch
between environments. Note it's case-sensitive on string comparison; anything
case-insensitive has to be explicit in application code.

**Nothing deploys this yet.** There's no WSGI server and no smoke stage; both
were removed once testing showed they caught nothing the other stages didn't.
`config/wsgi.py` is still the entry point a future deploy would use. See
`CLAUDE.md` for the static-file gap that came with that decision.

**`hello.AppUser` is not `django.contrib.auth`'s user.** It maps to the `user`
table and is unrelated to `auth_user`, which still backs `/admin/`.
