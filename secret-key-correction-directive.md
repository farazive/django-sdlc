# Directive: Correction to Item 4 (SECRET_KEY)

**This replaces item 4 of `makefile-compose-fixes-directive.md` in full.** Items 1, 2, 3, 5, and 6 of that document stand unchanged.

Scope boundary still applies: build/config only. No feature changes, no business logic.

---

## Background: the previous instruction was wrong

Item 4 specified this on the `web` service:

```yaml
SECRET_KEY: ${SECRET_KEY:?SECRET_KEY is required}
```

Do **not** implement that. Compose interpolates the entire file at parse time, *before* profile filtering. A `:?` on a service inside the `prod` profile therefore aborts every compose command in the repo — `make up`, `make test`, `make lint`, `make down` — none of which touch that service. It poisons the file.

Confirm this yourself before changing anything. With `SECRET_KEY` unset in the environment:

```bash
docker compose config
```

Report what happens.

## The requirement, restated

- No hardcoded secret key anywhere in the `prod` path.
- A missing `SECRET_KEY` must cause a **loud failure at boot**, not a silent fallback.
- Compose must parse cleanly with `SECRET_KEY` unset, so unrelated targets keep working.

## The fix

The guard already exists. `settings.py` has `SECRET_KEY = env("SECRET_KEY")` with no default, which raises `ImproperlyConfigured` at startup when the variable is absent. Compose does not need to duplicate it — it needs to stop getting in the way.

- [ ] `web` service: use the bare pass-through form.
      ```yaml
      environment:
        - SECRET_KEY
      ```
      A bare name means "inherit from the host environment if set, omit if not." Nothing hardcoded, nothing to interpolate, no parse-time failure.
- [ ] `dev` service: **leave as is.** `SECRET_KEY: ${SECRET_KEY:-dev-only-insecure-key-change-for-real-deploys}` is a `:-` default, which cannot error, and a throwaway key for local dev is acceptable.
- [ ] Do not add a `SECRET_KEY` value to `.env.example` for the prod path. Document the variable as required; do not supply one.

## Generating the throwaway key in `prod-smoke`

Use the **`runtime` image that `prod-smoke` has already built**. Its first line is `docker compose --profile prod build web`, so a Python-bearing image is already present. No extra pull, no dev build, no host tooling.

```
docker run --rm django-pipeline-runtime:local \
  python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Do **not** use: a separately pulled `python:3.12-slim` (an extra pull for something already on disk), the `dev` image (in CI this job doesn't build `dev`, so it would trigger a full build including the Chromium download to produce a random string), or host `openssl` (a second host dependency, against the Docker-only rule).

Make recipe shape — each line of a recipe runs in its own shell, so the assignment and the commands that use it must be a single continued line:

```make
prod-smoke:
	docker compose --profile prod build web
	@SECRET_KEY=$$(docker run --rm django-pipeline-runtime:local \
	    python -c "import secrets; print(secrets.token_urlsafe(50))"); \
	export SECRET_KEY; \
	docker compose --profile prod up -d web; \
	<existing poll of http://localhost:8001/ >; \
	docker compose --profile prod down
```

- [ ] The generated key is never written to a file, never committed, never echoed to stdout.
- [ ] Preserve the existing behaviour on failure: dump `docker compose --profile prod logs web`, tear down, exit non-zero.
- [ ] `prod-smoke` must be callable from a fresh clone with no `SECRET_KEY` in the environment and no `.env` present.

## Verification

Two checks, and the distinction between them is the entire point of this change:

- [ ] With `SECRET_KEY` unset: `docker compose config` succeeds. Compose parses the file cleanly.
- [ ] With `SECRET_KEY` unset: `docker compose --profile prod up web` fails with a **Django `ImproperlyConfigured`** error from settings — *not* a compose interpolation error.

If the second check produces a compose error rather than a Django one, the guard is in the wrong layer and the fix is not done.

---

## Report back

1. What `docker compose config` did with the old `:?` form and `SECRET_KEY` unset — verbatim.
2. Error text from `docker compose --profile prod up web` with `SECRET_KEY` unset, after the fix — verbatim. Confirm it originates in Django settings, not compose.
3. Confirmation that `make up`, `make test`, and `make lint` all still work with `SECRET_KEY` unset and no `.env` present.
4. Confirmation that `make prod-smoke` passes from a fresh clone with no `SECRET_KEY` in the environment.
5. Confirmation that the generated key appears in no file, no log, and no commit.
