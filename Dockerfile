# syntax=docker/dockerfile:1
FROM node:26.15.1-trixie-slim AS node
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts --no-fund
COPY frontend .

FROM node AS frontend
RUN npm run build

# The browser flow. The tag is the version of @playwright/test in package.json.
FROM mcr.microsoft.com/playwright:v1.66.1-noble AS e2e
WORKDIR /src
COPY --from=node /src .
USER pwuser
CMD ["node_modules/.bin/playwright", "test", "--output=/tmp/test-results"]

FROM ghcr.io/astral-sh/uv:0.14.0 AS uv

FROM python:3.15.3-slim-trixie AS python
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PATH=/venv/bin:$PATH UV_PROJECT_ENVIRONMENT=/venv UV_PYTHON_DOWNLOADS=0
WORKDIR /app

FROM python AS build
# Some Docker hosts allow a billion open files, and apt then spends ages closing them.
RUN ulimit -n 1024 && apt-get update && apt-get install -y --no-install-recommends gettext && rm -rf /var/lib/apt/lists/*
COPY --from=uv /uv /usr/local/bin/uv
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-cache
COPY backend .
RUN SECRET_KEY=build POSTGRES_PASSWORD=build python manage.py compilemessages -l ar

FROM build AS test
RUN uv sync --frozen --no-cache && useradd --create-home --uid 10001 app && chown -R app /app
USER app

FROM python AS app
RUN useradd --uid 10001 app
COPY --from=build /venv /venv
COPY --from=build --exclude=tests /app /app
COPY --from=frontend /src/dist /app/dist
USER app
EXPOSE 8000
CMD ["sh", "entrypoint.sh"]
