# Constitution

Non-negotiables for any agent working in this repository. These override task-level instructions if they ever conflict.

## Scope

Agents may change any file here, including the pipeline itself — evolving the pipeline is the purpose of this repo, so a blanket ban on touching `Makefile`, `.github/workflows/**`, or `config/settings.py` would ban the actual work. The rules below constrain *how*, not *where*. `docs/constitution.md` is the exception: propose changes to it, never make them unilaterally.

The real guard rails are that every change lands via PR, and that CI runs the same `make` targets you ran locally.

## Pipeline changes need a stated reason

Changes to `Makefile`, `.github/workflows/**`, or `config/settings.py` are allowed but never incidental. Say in the PR description what stage-level behavior changed and why. "Refactored the workflow" is not a reason.

The Makefile is the single definition of what `lint`/`test`/`e2e`/`prod-smoke` mean. CI calls those targets and must not reimplement them — logic added directly to the YAML makes local and CI able to drift, which defeats the point of the pipeline.

## Dependencies

- `uv.lock` is generated and **never hand-edited**. To change a dependency, edit `pyproject.toml` and run `make lock`.
- Both `pyproject.toml` and `uv.lock` are committed, and always in the same commit. `make lint` runs `uv lock --check` and will fail on drift.
- No new **runtime** dependency (`[project].dependencies`) without explicit approval. Dev tooling is lower stakes — add it if the task genuinely needs it, and say so.

## Secrets

- No secret is ever committed, logged, or written into a file that isn't gitignored. This includes `.env`, fixtures, and test data.
- `SECRET_KEY` keeps no default in `config/settings.py`. Do not add one "to make things run" — supply it from the environment the way `make setup`, `pytest-env`, and `make prod-smoke` each already do.

## Migrations

- Migrations may only be **added**, never edited or deleted. If a model change requires altering a previous migration's intent, add a new migration on top of it.

## Tests

- Tests are never deleted, skipped, or marked `xfail` to make a build pass. A failing test describes a real regression — fix the code, or get explicit sign-off to change the test's expectations because the behavior it documents was intentionally changed.
- Safety guards, checks, and assertions are never disabled to make a build pass. Any new exception requires explicit approval and an entry in the section below.

## Approved Exceptions

- **`DJANGO_ALLOW_ASYNC_UNSAFE=1`** — set only on the `make e2e` target (`Makefile`), nowhere else. Playwright's sync API leaves an asyncio event loop running in the test process's main thread; Django's async-unsafe DB guard sees that loop during `pytest-django`'s test-database setup/teardown against `live_server` and refuses, even though nothing in the test is actually concurrent. This is a well-known, narrowly-scoped interaction between those two libraries, not a real safety violation — but the exception is recorded here so it stays a deliberate, examined decision rather than something that quietly spreads to other targets.
