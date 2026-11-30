"""ADK FastAPI application with readiness, bearer auth and safe config handling."""

from __future__ import annotations

import hmac
import os
from urllib.parse import urlparse
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from google.adk.cli.fast_api import get_fast_api_app


@dataclass(frozen=True, slots=True)
class DeploymentConfig:
    """Non-logging deployment configuration; secret values are hidden from repr."""

    agents_dir: Path
    session_service_uri: str | None = field(repr=False)
    artifact_service_uri: str | None = field(repr=False)
    model: str
    bind_host: str
    port: int
    max_request_bytes: int
    allow_origins: tuple[str, ...]
    api_bearer_token: str | None = field(default=None, repr=False)
    readiness_errors: tuple[str, ...] = ()

    @classmethod
    def from_env(cls) -> "DeploymentConfig":
        errors: list[str] = []
        use_vertex = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").strip().lower() == "true"
        if use_vertex:
            if not os.getenv("GOOGLE_CLOUD_PROJECT"):
                errors.append("missing_google_cloud_project")
            if not os.getenv("GOOGLE_CLOUD_LOCATION"):
                errors.append("missing_google_cloud_location")
        elif not os.getenv("GOOGLE_API_KEY"):
            errors.append("missing_google_api_key")

        token = os.getenv("ADK_API_BEARER_TOKEN")
        if not token:
            errors.append("missing_api_bearer_token")

        session_uri = os.getenv("ADK_SESSION_SERVICE_URI") or None
        artifact_uri = os.getenv("ADK_ARTIFACT_SERVICE_URI") or None
        require_persistent_sessions = (
            os.getenv("ADK_REQUIRE_PERSISTENT_SESSIONS", "true").strip().lower() == "true"
        )
        require_persistent_artifacts = (
            os.getenv("ADK_REQUIRE_PERSISTENT_ARTIFACTS", "false").strip().lower() == "true"
        )
        if require_persistent_sessions and (
            not session_uri or urlparse(session_uri).scheme == "memory"
        ):
            errors.append("missing_persistent_session_store")
        if require_persistent_artifacts and (
            not artifact_uri or urlparse(artifact_uri).scheme == "memory"
        ):
            errors.append("missing_persistent_artifact_store")

        try:
            max_request_bytes = int(os.getenv("ADK_MAX_REQUEST_BYTES", "4194304"))
            if not 1024 <= max_request_bytes <= 64 * 1024 * 1024:
                raise ValueError
        except ValueError:
            max_request_bytes = 4 * 1024 * 1024
            errors.append("invalid_max_request_bytes")

        default_agents_dir = Path(__file__).resolve().parent / "agents"
        agents_dir = Path(os.getenv("ADK_AGENTS_DIR", str(default_agents_dir))).resolve()
        if not agents_dir.is_dir():
            errors.append("agents_directory_unavailable")

        try:
            port = int(os.getenv("PORT", "8080"))
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            port = 8080
            errors.append("invalid_port")

        origins = tuple(
            origin.strip()
            for origin in os.getenv("ADK_ALLOWED_ORIGINS", "").split(",")
            if origin.strip()
        )
        return cls(
            agents_dir=agents_dir,
            session_service_uri=session_uri,
            artifact_service_uri=artifact_uri,
            model=os.getenv("ADK_MODEL", "gemini-2.5-flash"),
            bind_host=os.getenv("ADK_BIND_HOST", "0.0.0.0"),
            port=port,
            max_request_bytes=max_request_bytes,
            allow_origins=origins,
            api_bearer_token=token,
            readiness_errors=tuple(errors),
        )


def create_app(config: DeploymentConfig | None = None):
    """Create the ADK API app; missing credentials leave readiness safely false."""
    config = config or DeploymentConfig.from_env()
    app = get_fast_api_app(
        agents_dir=str(config.agents_dir),
        session_service_uri=config.session_service_uri,
        artifact_service_uri=config.artifact_service_uri,
        use_local_storage=False,
        allow_origins=list(config.allow_origins),
        web=False,
        host=config.bind_host,
        bind_host=config.bind_host,
        port=config.port,
        default_llm_model=config.model,
    )
    app.state.ready = False
    app.state.readiness_errors = config.readiness_errors

    adk_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def deployment_lifespan(application):
        async with adk_lifespan(application):
            application.state.ready = not application.state.readiness_errors
            try:
                yield
            finally:
                application.state.ready = False

    app.router.lifespan_context = deployment_lifespan

    @app.get("/health/live", include_in_schema=False)
    async def liveness() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/health/ready", include_in_schema=False)
    async def readiness() -> dict[str, object]:
        if not app.state.ready:
            raise HTTPException(
                status_code=503,
                detail={"status": "not_ready", "reasons": list(app.state.readiness_errors)},
            )
        return {"status": "ready"}

    @app.middleware("http")
    async def require_api_bearer(request: Request, call_next):
        if request.url.path in {"/health/live", "/health/ready"} or request.method == "OPTIONS":
            return await call_next(request)
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                declared_length = int(content_length)
            except ValueError:
                return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length"})
            if declared_length < 0:
                return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length"})
            if declared_length > config.max_request_bytes:
                return JSONResponse(status_code=413, content={"detail": "Request body too large"})
        if not app.state.ready:
            return JSONResponse(
                status_code=503,
                content={"detail": "Service is not ready"},
            )
        expected = config.api_bearer_token
        if not expected:
            return JSONResponse(
                status_code=503,
                content={"detail": "API authentication is not configured"},
            )
        supplied = request.headers.get("authorization", "")
        if not hmac.compare_digest(supplied, f"Bearer {expected}"):
            return JSONResponse(status_code=401, content={"detail": "Unauthorized"})
        return await call_next(request)

    return app


app = create_app()
