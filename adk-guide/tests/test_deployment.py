"""Offline tests for deployment config, health/readiness and API authentication."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from deployment.app import DeploymentConfig, create_app


def deployment_config(
    tmp_path: Path, *, token: str | None = "test-token", errors=()
) -> DeploymentConfig:
    agents_dir = Path(__file__).resolve().parents[1] / "deployment" / "agents"
    return DeploymentConfig(
        agents_dir=agents_dir,
        session_service_uri=None,
        artifact_service_uri=None,
        model="offline-test-model",
        bind_host="testserver",
        port=8080,
        max_request_bytes=4096,
        allow_origins=(),
        api_bearer_token=token,
        readiness_errors=tuple(errors),
    )


def test_missing_secrets_leave_app_live_but_not_ready(monkeypatch, tmp_path: Path) -> None:
    for name in (
        "GOOGLE_API_KEY",
        "GOOGLE_GENAI_USE_VERTEXAI",
        "GOOGLE_CLOUD_PROJECT",
        "GOOGLE_CLOUD_LOCATION",
        "ADK_API_BEARER_TOKEN",
        "ADK_SESSION_SERVICE_URI",
        "ADK_REQUIRE_PERSISTENT_SESSIONS",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(
        "ADK_AGENTS_DIR", str(Path(__file__).resolve().parents[1] / "deployment" / "agents")
    )
    monkeypatch.setenv("ADK_BIND_HOST", "testserver")
    config = DeploymentConfig.from_env()
    assert "missing_google_api_key" in config.readiness_errors
    assert "missing_api_bearer_token" in config.readiness_errors
    assert "missing_persistent_session_store" in config.readiness_errors
    assert config.api_bearer_token is None
    assert "test-token" not in repr(config)
    assert "sessions.db" not in repr(config)
    app = create_app(config)
    with TestClient(app) as client:
        assert client.get("/health/live").status_code == 200
        ready = client.get("/health/ready")
        assert ready.status_code == 503
        assert "missing_google_api_key" in ready.text
        assert "test-token" not in ready.text
        assert client.get("/openapi.json").status_code == 503


def test_ready_app_requires_bearer_token_for_adk_api_routes(tmp_path: Path) -> None:
    config = deployment_config(tmp_path)
    app = create_app(config)
    with TestClient(app) as client:
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/ready").status_code == 200
        assert client.get("/openapi.json").status_code == 401
        assert (
            client.get("/openapi.json", headers={"Authorization": "Bearer wrong-token"}).status_code
            == 401
        )
        response = client.get("/openapi.json", headers={"Authorization": "Bearer test-token"})
        assert response.status_code == 200
        assert "test-token" not in response.text
    assert app.state.ready is False


def test_vertex_config_requires_project_and_location(monkeypatch) -> None:
    monkeypatch.setenv("GOOGLE_GENAI_USE_VERTEXAI", "true")
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    monkeypatch.delenv("GOOGLE_CLOUD_LOCATION", raising=False)
    monkeypatch.setenv("ADK_API_BEARER_TOKEN", "test-token")
    monkeypatch.setenv(
        "ADK_AGENTS_DIR", str(Path(__file__).resolve().parents[1] / "deployment" / "agents")
    )
    monkeypatch.setenv("ADK_BIND_HOST", "testserver")
    config = DeploymentConfig.from_env()
    assert "missing_google_cloud_project" in config.readiness_errors
    assert "missing_google_cloud_location" in config.readiness_errors


def test_request_size_limit_rejects_oversized_declared_body_before_auth(tmp_path: Path) -> None:
    app = create_app(deployment_config(tmp_path))
    with TestClient(app) as client:
        response = client.post(
            "/openapi.json",
            content=b"",
            headers={"Content-Length": "4097"},
        )
    assert response.status_code == 413
    assert "Request body too large" in response.text


def test_invalid_content_length_is_rejected(tmp_path: Path) -> None:
    app = create_app(deployment_config(tmp_path))
    with TestClient(app) as client:
        response = client.post(
            "/openapi.json",
            content=b"",
            headers={"Content-Length": "not-a-number"},
        )
    assert response.status_code == 400
    assert "Invalid Content-Length" in response.text


def test_invalid_limits_and_required_artifact_store_fail_readiness(
    monkeypatch,
) -> None:
    agents_dir = Path(__file__).resolve().parents[1] / "deployment" / "agents"
    monkeypatch.setenv("GOOGLE_API_KEY", "placeholder")
    monkeypatch.setenv("ADK_API_BEARER_TOKEN", "placeholder-token")
    monkeypatch.setenv("ADK_AGENTS_DIR", str(agents_dir))
    monkeypatch.setenv("ADK_REQUIRE_PERSISTENT_SESSIONS", "false")
    monkeypatch.setenv("ADK_REQUIRE_PERSISTENT_ARTIFACTS", "true")
    monkeypatch.delenv("ADK_ARTIFACT_SERVICE_URI", raising=False)
    monkeypatch.setenv("ADK_MAX_REQUEST_BYTES", "1")
    monkeypatch.setenv("PORT", "70000")

    config = DeploymentConfig.from_env()
    assert "missing_persistent_artifact_store" in config.readiness_errors
    assert "invalid_max_request_bytes" in config.readiness_errors
    assert "invalid_port" in config.readiness_errors
    assert config.max_request_bytes == 4 * 1024 * 1024
    assert config.port == 8080
