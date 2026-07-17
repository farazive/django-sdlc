# Every target is a thin wrapper over `uv run`. CI calls these same targets, so
# there is exactly one definition of what "lint" or "test" means.
RUN = uv run

# Throwaway key for the one target that needs Django to import but never
# serves a request. settings.py has no SECRET_KEY default on purpose, so this
# would otherwise fail with ImproperlyConfigured. (Tests get theirs from
# pytest-env; `make run` gets a generated one from .env.)
CHECK_ENV = SECRET_KEY=lint-only-not-a-real-key

.PHONY: setup run test lint e2e seed reset-db shell lock

setup: .env
	uv sync
	$(RUN) playwright install chromium
	$(RUN) python manage.py migrate --noinput
	$(RUN) python manage.py seed_demo
	@echo "Setup complete. 'make run' to browse at http://localhost:8000/"

# Generated, never committed (.env is gitignored). Real deployments set these
# vars in the environment instead; .env is a local-dev convenience only.
.env:
	@echo "Generating .env with a fresh local SECRET_KEY..."
	@printf 'SECRET_KEY=%s\nDEBUG=true\nALLOWED_HOSTS=localhost,127.0.0.1\n' \
	    "$$(python3 -c 'import secrets; print(secrets.token_urlsafe(50))')" > .env

run:
	$(RUN) python manage.py runserver 0.0.0.0:8000

test:
	$(RUN) pytest --cov=hello --cov=config --cov-report=term-missing

lint:
	$(RUN) ruff check .
	$(RUN) ruff format --check .
	$(CHECK_ENV) $(RUN) python manage.py makemigrations --check --dry-run
	uv lock --check

e2e:
	# Playwright's sync API leaves an asyncio event loop running in this
	# thread, which trips Django's async-unsafe DB guard during test-db
	# setup/teardown even though nothing here is actually concurrent.
	DJANGO_ALLOW_ASYNC_UNSAFE=1 $(RUN) pytest tests/e2e

seed:
	$(RUN) python manage.py seed_demo

reset-db:
	rm -f db.sqlite3
	$(RUN) python manage.py migrate --noinput
	$(RUN) python manage.py seed_demo

shell:
	$(RUN) python manage.py shell

lock:
	uv lock
