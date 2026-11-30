# Containerized ADK API server

This directory contains a non-root container reference and a small synthetic ADK agent. The server uses ADK's FastAPI application factory, explicit health/readiness endpoints and a bearer-token middleware wrapper.

## Configuration

Required at runtime:

- `GOOGLE_API_KEY`, or Vertex AI mode with `GOOGLE_GENAI_USE_VERTEXAI=true`, `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION`.
- `ADK_API_BEARER_TOKEN` for the sample API authentication middleware.
- A persistent session service URI when `ADK_REQUIRE_PERSISTENT_SESSIONS=true` (the container default is a SQLite file under `/data`).
- A persistent artifact service URI when `ADK_REQUIRE_PERSISTENT_ARTIFACTS=true` (the container default is a file store under `/data`).

Optional:

- `ADK_ARTIFACT_SERVICE_URI` (the container default is a file artifact store under `/data`).
- `ADK_MODEL`, `ADK_AGENTS_DIR`, `ADK_BIND_HOST`, `PORT`, `ADK_ALLOWED_ORIGINS`.
- `ADK_MAX_REQUEST_BYTES` (default 4 MiB; applies to requests with a `Content-Length` header; enforce a matching ingress/proxy limit for chunked requests).

Secret values are read from the environment and are not copied into the image. See the root `.env.example` for local-development placeholders.

## Health and authentication

- `GET /health/live` is a public liveness probe.
- `GET /health/ready` is a public readiness probe. It returns 503 with non-secret reason codes when required configuration is missing or ADK startup has not completed.
- All other HTTP routes require `Authorization: Bearer $ADK_API_BEARER_TOKEN`.
- Oversized declared request bodies are rejected with 413. Invalid `Content-Length` values are rejected with 400.

This bearer middleware is a simple shared-token example, not a user identity system. For production internet-facing deployments, put the service behind Cloud Run IAM, IAP, an OIDC-aware gateway or an equivalent identity-aware proxy, and implement per-user authorization as appropriate. ADK's own warning about unauthenticated non-loopback binding is conservative: it does not introspect this wrapper middleware, so keep the wrapper enabled and verify the network boundary.

## Local container build and run

From the `adk-guide/` directory:

```bash
docker build -f deployment/Dockerfile -t adk-guide-deployment:local .
docker volume create adk-guide-data
chmod 600 .env.deploy  # create this file yourself; never commit it

docker run --rm --name adk-guide-api \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --mount source=adk-guide-data,target=/data \
  --publish 127.0.0.1:8080:8080 \
  --memory 1g --cpus 1.0 --pids-limit 128 \
  --cap-drop ALL --security-opt no-new-privileges \
  --env-file .env.deploy \
  adk-guide-deployment:local
```

The image runs as UID/GID 10001, keeps the root filesystem read-only, and writes session/artifact data only under `/data`. `/tmp` is a bounded tmpfs. Do not mount source code, `.env` files or credentials into the image layers.

Check the probes and API authentication:

```bash
curl -fsS http://127.0.0.1:8080/health/live
curl -fsS http://127.0.0.1:8080/health/ready
curl -i http://127.0.0.1:8080/list-apps
curl -fsS -H "Authorization: Bearer $ADK_API_BEARER_TOKEN" \
  http://127.0.0.1:8080/list-apps
```

The image installs the optional `db` and `gcs` extras so the local SQLite/PostgreSQL session backend and GCS artifact backend are available. The Docker build and read-only runtime smoke test are also exercised in the `ADK deployment container` GitHub Actions workflow. The local development machine used to prepare this change does not have Docker installed, so the image build is not claimed as a local test; CI is the build verification path.

## Session and artifact persistence

The Docker image defaults to a single-instance SQLite session database and file artifact store under `/data`. This is useful for a local container or a single-instance demonstration with a persistent volume. It is not a shared multi-instance data plane.

For production scaling, configure an ADK-supported shared database session URI (for example PostgreSQL via the optional `db` extra) and an object-store artifact URI supported by the installed ADK version. Store database credentials in a secret manager, grant the runtime identity only the required database/storage permissions, and set `ADK_REQUIRE_PERSISTENT_SESSIONS=true`.

## Optional Cloud Run path

Cloud Run is optional; no cloud deployment is performed by this repository workflow. It is not a VM, but requests, CPU/memory allocation, Artifact Registry, Secret Manager, Cloud SQL and object storage can incur charges. Use `--min 0 --max 1` as a conservative starting point, configure a billing budget alert, and review current pricing before deploying.

A deployment should:

1. Build and push this image to your Artifact Registry repository.
2. Create Secret Manager entries for `GOOGLE_API_KEY` (or use Vertex AI workload identity), `ADK_API_BEARER_TOKEN` and a durable `ADK_SESSION_SERVICE_URI`.
3. Configure a shared session database and a durable artifact store; do not use the container's local SQLite/file defaults for multi-instance Cloud Run.
4. Deploy with `--no-allow-unauthenticated`, `--min 0`, `--max 1`, bounded CPU/memory/concurrency and a finite request timeout.
5. Grant the Cloud Run service identity only Secret Manager, database and object-store access it needs.

Example command shape (replace every placeholder and confirm the selected services/pricing first):

```bash
gcloud run deploy adk-guide-api \
  --image REGION-docker.pkg.dev/PROJECT/REPOSITORY/adk-guide:TAG \
  --region REGION \
  --min 0 --max 1 --cpu 1 --memory 1Gi --concurrency 8 --timeout 60 \
  --no-allow-unauthenticated \
  --set-env-vars GOOGLE_GENAI_USE_VERTEXAI=false,ADK_REQUIRE_PERSISTENT_SESSIONS=true,ADK_MAX_REQUEST_BYTES=4194304,ADK_ARTIFACT_SERVICE_URI=gs://YOUR_BUCKET \
  --set-secrets GOOGLE_API_KEY=google-api-key:latest,ADK_API_BEARER_TOKEN=adk-api-token:latest,ADK_SESSION_SERVICE_URI=adk-session-uri:latest
```

The database URI secret must target a database service supported by the ADK version in the image. Configure Cloud SQL connectivity/IAM or the equivalent for your chosen database. Cloud Run IAM protects the service ingress; the sample bearer middleware remains an additional application-level check.

Teardown only resources created for this experiment:

```bash
gcloud run services delete adk-guide-api --region REGION
# Delete the dedicated Artifact Registry repository and dedicated secrets only
# if they were created solely for this experiment and are no longer needed.
```

Deleting the Cloud Run service does not automatically delete Artifact Registry images, databases, buckets, secrets or monitoring resources. Review and remove those separately to avoid ongoing charges.
