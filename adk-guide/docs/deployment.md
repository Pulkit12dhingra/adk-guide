# ADK deployment and scaling reference

The deployment example adds a hardened container scaffold around ADK's FastAPI server. It is designed to be buildable on a local Docker installation or the repository's public GitHub Actions runner; it does not require a paid VM.

## Readiness and liveness

`deployment/app.py` wraps the ADK FastAPI application factory and exposes:

- `/health/live`: process liveness, independent of model credentials.
- `/health/ready`: startup/configuration readiness. Missing API credentials, bearer token, persistent session store or invalid configuration returns 503 with reason codes only.
- API endpoints: require a bearer token, constant-time compared, and return 401 when absent/incorrect. API requests are rejected with 503 while the app is not ready.

A single shared bearer token is only a reference guard. Production systems should use Cloud Run IAM, IAP, an OIDC-aware gateway or an equivalent identity-aware proxy and enforce per-user permissions. The readiness check verifies required configuration and successful ADK startup; it is not a continuous deep health probe for an external database.

The middleware limits declared `Content-Length` to `ADK_MAX_REQUEST_BYTES` (default 4 MiB). Chunked requests may not include that header, so configure a matching request-size limit at the ingress/reverse proxy as well.

## Secrets and service configuration

- Never bake `GOOGLE_API_KEY`, `ADK_API_BEARER_TOKEN`, database URLs or service-account credentials into Docker build arguments or image layers.
- Inject secrets at runtime using the platform's secret manager or a local `--env-file` with restrictive file permissions.
- For Vertex AI, use workload identity/application default credentials and configure project/location; do not mount a long-lived service-account key unless absolutely necessary.
- The container requires a persistent session URI by default. It uses a single-instance SQLite database and file artifact store under `/data` for local container testing.
- For production horizontal scaling, use a shared database session service and an ADK-supported object-store artifact URI. PostgreSQL session storage uses the optional `db` extra; the GCS artifact backend uses the optional `gcs` extra. Both are included in the deployment image. Local SQLite/files are not a distributed persistence layer.

## Container hardening

The Dockerfile:

- uses a multi-stage build and a locked dependency install;
- runs as UID/GID 10001, not root;
- excludes `.env`, local databases, virtual environments and unrelated repository files from the build context;
- keeps the root filesystem read-only at runtime, with `/tmp` tmpfs and `/data` as the only writable persistent mount;
- exposes only port 8080 and includes a liveness health check.

The smoke workflow runs the image with a read-only root, bounded memory/CPU/PIDs, dropped Linux capabilities and `no-new-privileges`, then verifies health/readiness and API authentication using placeholder credentials. It does not make a model request.

## Cost and scaling boundaries

- Local Docker and the public-repository GitHub Actions container smoke test avoid a paid VM.
- Cloud Run is an optional user-operated deployment path, not part of CI. Set minimum instances to zero, cap maximum instances, bound CPU/memory/concurrency/timeouts, configure a billing budget alert and inspect current pricing first.
- Cloud Run and related managed services can still incur costs. Deleting the service does not automatically delete Artifact Registry images, Secret Manager entries, databases or buckets.
- The SQLite/file defaults are for local/single-instance demonstrations. Use a shared durable store before enabling multiple instances.

See [the deployment README](../deployment/README.md) for exact local container commands and the optional Cloud Run command shape.
