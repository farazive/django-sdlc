# Directive: Fixes to Makefile, Dockerfile, and Compose

Review of the current `Makefile`, `Dockerfile`, and `docker-compose.yml`. The three-stage build, the UID/GID handling, the `run --rm` pattern, and the `CMD runserver` decision in the `dev` stage are all correct — **do not change them.**

Scope boundary still applies: **no feature changes, no validation rules, no business logic.** Everything below is build/config only.

---

## 1. `make setup` must not leave a container running

`setup` currently ends with `docker compose up -d dev`, leaving a daemon bound to host port 8000.

Two problems:

- **It breaks the documented chain.** `make setup && make lint && make test && make e2e && make prod-smoke` fails at the last step, because `prod-smoke` does `up -d web` against the same host port 8000, which `setup` still holds. This passes locally only if `make down` was run in between, and fails in CI. That is the worst failure mode available: green on the developer's machine, red in the pipeline.
- **Every target an agent or CI can call must be stateless** — run, do the work, exit clean. A target that leaks a background process creates an implicit ordering dependency between targets. That ambiguity is exactly what this pipeline exists to eliminate.

Fixes:

- [ ] `setup` — build, migrate, seed, **exit**. No `up`. No `-d`. Nothing left running.
- [ ] New target `up` — `docker compose up -d dev`, plus the existing echo pointing at `http://localhost:8000/`. Browsing the app is a human action, not a setup step.
- [ ] Keep `down` as is.
- [ ] `README.md` / `CLAUDE.md`: the human loop is `make setup` once, then `make up` / `make down`. The agent and CI loop is `make setup && make lint && make test && make e2e && make prod-smoke`, and never calls `up`.

## 2. Prod smoke must not contend for the dev port

Even with item 1 done, `prod-smoke` should not care whether a human has `make up` running.

- [ ] `web` service publishes `8001:8000`.
- [ ] `prod-smoke` polls `http://localhost:8001/`.
- [ ] Verify explicitly: with `make up` running, `make prod-smoke` still passes. Report the result of this check.

## 3. The dev service cannot serve a request as configured

Compose sets `DATABASE_URL` and `SECRET_KEY` on `dev`, but not `DEBUG` or `ALLOWED_HOSTS`. Settings default `DEBUG` to `False` and `ALLOWED_HOSTS` to empty. Django with `DEBUG=False` and an empty `ALLOWED_HOSTS` returns **400 Bad Request to every request**. Static files also will not serve: `runserver` only serves them under `DEBUG=True`, and WhiteNoise reads `STATIC_ROOT`, which the `dev` stage never populates.

This currently appears to work only because a local `.env` exists. A fresh clone has none. The stated goal — fresh clone, `make setup`, `make up`, browse from the host — does not work today.

- [ ] Add to the `dev` service `environment` block:
      ```yaml
      DEBUG: "true"
      ALLOWED_HOSTS: localhost,127.0.0.1,0.0.0.0
      ```
- [ ] Verify from a clone with **no `.env` present**: `make setup && make up`, then confirm `curl -i http://localhost:8000/` returns 200 and the page renders with static assets. Report the status code.
- [ ] Do **not** add `DEBUG` to the `web` service. It must stay `False` there.

## 4. Remove the SECRET_KEY fallback from the prod service

`settings.py` correctly has no default for `SECRET_KEY`. But compose reintroduces one:

```yaml
SECRET_KEY: ${SECRET_KEY:-dev-only-insecure-key-change-for-real-deploys}
```

On `dev` this is acceptable — keep it. On `web` it is not: that is the deployable image, in a public repository, booting with a known hardcoded key. The requirement was a loud failure on a missing secret; relocating the default from settings to compose satisfies the wording and defeats the purpose.

- [ ] `web` service: `SECRET_KEY: ${SECRET_KEY:?SECRET_KEY is required}`.
- [ ] `prod-smoke` must therefore supply a throwaway `SECRET_KEY` explicitly when it invokes the prod profile. Generate it in the target; do not commit one.
- [ ] Verify: `docker compose --profile prod up web` with no `SECRET_KEY` set fails immediately and says why. Report the error text.

## 5. Report `entrypoint.sh`

Still not provided. `prod-smoke` has no migrate step, so the `runtime` image boots against an empty `/data` and its behaviour depends entirely on this script.

- [ ] Paste `entrypoint.sh` verbatim.
- [ ] State whether it runs `migrate`, `collectstatic`, or anything else, and whether it `exec`s `"$@"` as the final line.
- [ ] `collectstatic` now runs at build time in the `runtime` stage. If the entrypoint also runs it, remove it from the entrypoint — not from the Dockerfile.

## 6. Record the async-unsafe exception

`make e2e` sets `DJANGO_ALLOW_ASYNC_UNSAFE=1`. This is a legitimate, well-known workaround for sync Playwright against Django's `live_server`, and the inline justification is good practice. But it is an agent disabling a safety guard so that tests pass, and that must not become an unexamined precedent.

- [ ] Add to `docs/constitution.md` under a `## Approved Exceptions` heading: the variable, the single target it applies to, and why.
- [ ] Add the general rule alongside it: **safety guards, checks, and assertions are never disabled to make a build pass.** Any new exception requires explicit approval and an entry in this section.
- [ ] `DJANGO_ALLOW_ASYNC_UNSAFE` must appear only on the `e2e` target. Confirm it is set nowhere else.

---

## Report back

1. `entrypoint.sh`, verbatim (item 5).
2. Status code and rendering result from the no-`.env` browse check (item 3).
3. Error text from the missing-`SECRET_KEY` check (item 4).
4. Result of `make prod-smoke` while `make up` is running (item 2).
5. Confirmation that, from a fresh clone with no `.env` and nothing running, this passes in one shot with no manual steps in between:
   `make setup && make lint && make test && make e2e && make prod-smoke`
6. Anything you could not complete, and why.
