FROM node:22.20.0-bookworm-slim@sha256:b21fe589dfbe5cc39365d0544b9be3f1f33f55f3c86c87a76ff65a02f8f5848e AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm install --global npm@11.13.0 --no-audit --no-fund \
    && npm ci --engine-strict --strict-peer-deps --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv
FROM python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS base
WORKDIR /app/backend
ENV PATH="/app/backend/.venv/bin:${PATH}" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

FROM base AS dependencies
COPY --from=uv /uv /usr/local/bin/uv
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-build --no-python-downloads --python /usr/local/bin/python

FROM base
COPY --from=dependencies /app/backend/.venv ./.venv
COPY backend/medequiflow/ ./medequiflow/
COPY datasets/synthetic/development.json /app/datasets/synthetic/development.json
COPY --from=frontend /build/dist /app/frontend/dist
USER 10001:10001
EXPOSE 8000
STOPSIGNAL SIGTERM
HEALTHCHECK --interval=30s --start-period=30s --start-interval=1s --timeout=3s --retries=3 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/api/health', timeout=2).close()"]
CMD ["uvicorn", "medequiflow.release:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--loop", "asyncio", "--http", "medequiflow.api:DeliveryProtocol", "--timeout-graceful-shutdown", "30", "--no-access-log", "--no-proxy-headers", "--no-server-header"]
