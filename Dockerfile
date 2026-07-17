FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

ARG UID=1000
ARG GID=1000
RUN groupadd -g ${GID} appuser \
    && useradd -u ${UID} -g ${GID} --create-home --shell /bin/bash appuser \
    && mkdir -p /data \
    && chown appuser:appuser /data


# ---- dev: everything make setup/test/lint/e2e run against ----
FROM base AS dev

COPY requirements-dev.txt .
# System deps need root; the browser binary itself is installed as appuser
# (below) so it lands in appuser's cache dir, not root's — they run as
# different users, so root's ~/.cache/ms-playwright is invisible at runtime.
# Both happen before `COPY . .` so editing source doesn't force a re-download.
RUN pip install --no-cache-dir -r requirements-dev.txt \
    && playwright install-deps chromium
USER appuser
RUN playwright install chromium
USER root

COPY . .
RUN chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# No ENTRYPOINT: every one-off invocation is `docker compose run --rm dev
# <command>`, which overrides CMD anyway. CMD itself exists only so
# `docker compose up -d dev` has something to run — the live-reloading dev
# server for browsing the app locally.
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]


# ---- runtime: deployable image, no dev deps, no browsers ----
FROM base AS runtime

COPY . .
RUN mkdir -p /app/staticfiles \
    && chown -R appuser:appuser /app

# collectstatic is a build artifact, not a startup step, so it runs once here
# with throwaway settings values that never touch a real database.
RUN SECRET_KEY=build-time-placeholder-not-for-runtime \
    DATABASE_URL=sqlite:///build.sqlite3 \
    python manage.py collectstatic --noinput \
    && rm -f build.sqlite3

USER appuser

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
