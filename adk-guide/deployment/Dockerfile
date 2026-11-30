# syntax=docker/dockerfile:1.7
FROM python:3.12-slim-bookworm AS builder

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy
WORKDIR /app

RUN pip install --no-cache-dir --disable-pip-version-check "uv==0.8.22"
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --extra db --extra gcs --no-install-project
COPY deployment ./deployment

FROM python:3.12-slim-bookworm AS runtime

ENV VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8080 \
    ADK_BIND_HOST=0.0.0.0 \
    ADK_AGENTS_DIR=/app/deployment/agents \
    ADK_SESSION_SERVICE_URI=sqlite+aiosqlite:////data/sessions.db \
    ADK_ARTIFACT_SERVICE_URI=file:///data/artifacts \
    ADK_REQUIRE_PERSISTENT_SESSIONS=true \
    ADK_REQUIRE_PERSISTENT_ARTIFACTS=true \
    ADK_MAX_REQUEST_BYTES=4194304

RUN groupadd --gid 10001 adk \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin adk \
    && mkdir -p /app /data \
    && chown -R 10001:10001 /app /data
COPY --from=builder --chown=10001:10001 /opt/venv /opt/venv
COPY --from=builder --chown=10001:10001 /app/deployment /app/deployment

WORKDIR /app
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/live', timeout=2)"]
CMD ["uvicorn", "deployment.app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
