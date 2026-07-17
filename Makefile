UID := $(shell id -u)
GID := $(shell id -g)
export UID
export GID

RUN = docker compose run --rm dev

.PHONY: setup up down test lint e2e seed reset-db shell lock prod-smoke

setup:
	docker compose build dev
	$(RUN) python manage.py migrate --noinput
	$(RUN) python manage.py seed_demo

up:
	docker compose up -d dev
	@echo "App running at http://localhost:8000/ (docker compose logs -f dev / make down to stop)"

down:
	docker compose down

test:
	$(RUN) pytest --cov=hello --cov=config --cov-report=term-missing

lint:
	$(RUN) ruff check .
	$(RUN) ruff format --check .
	$(RUN) python manage.py makemigrations --check --dry-run
	$(RUN) sh -c "pip-compile --quiet --no-header --no-strip-extras --generate-hashes --allow-unsafe --output-file=/tmp/requirements.check.txt requirements.in && diff -q requirements.txt /tmp/requirements.check.txt"
	$(RUN) sh -c "pip-compile --quiet --no-header --no-strip-extras --generate-hashes --allow-unsafe --output-file=/tmp/requirements-dev.check.txt requirements-dev.in && diff -q requirements-dev.txt /tmp/requirements-dev.check.txt"

e2e:
	# Playwright's sync API leaves an asyncio event loop running in this
	# thread, which trips Django's async-unsafe DB guard during test-db
	# setup/teardown even though nothing here is actually concurrent.
	docker compose run --rm -e DJANGO_ALLOW_ASYNC_UNSAFE=1 dev pytest tests/e2e

seed:
	$(RUN) python manage.py seed_demo

reset-db:
	$(RUN) sh -c "rm -f /data/db.sqlite3 && python manage.py migrate --noinput && python manage.py seed_demo"

shell:
	$(RUN) bash

lock:
	$(RUN) pip-compile --no-header --no-strip-extras --generate-hashes --allow-unsafe requirements.in
	$(RUN) pip-compile --no-header --no-strip-extras --generate-hashes --allow-unsafe requirements-dev.in

prod-smoke:
	docker compose --profile prod build web
	@SECRET_KEY=$$(docker run --rm --entrypoint python django-pipeline-runtime:local \
	    -c "import secrets; print(secrets.token_urlsafe(50))"); \
	export SECRET_KEY; \
	docker compose --profile prod up -d web; \
	echo "Polling prod service for a 200..."; \
	ok=0; \
	for i in $$(seq 1 30); do \
		if curl -fsS http://localhost:8001/ >/dev/null 2>&1; then \
			echo "OK: prod service responded"; \
			ok=1; \
			break; \
		fi; \
		sleep 1; \
	done; \
	if [ "$$ok" != "1" ]; then \
		echo "FAILED: prod service did not respond in time"; \
		docker compose --profile prod logs web; \
	fi; \
	docker compose --profile prod stop web; \
	docker compose --profile prod rm -f web; \
	[ "$$ok" = "1" ]
