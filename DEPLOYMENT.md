# Optional deployment guide

Local Windows development does not need Docker or cloud hosting. The simplest local run is in [README.md](README.md). Docker Compose is an optional single-origin setup with PostgreSQL, persistent local volumes, health checks, and Nginx forwarding `/api` to FastAPI. Compose waits for healthy dependencies before starting dependent services, following [Docker's startup-order guidance](https://docs.docker.com/compose/how-tos/startup-order/).

## Docker Compose

1. Copy `.env.docker.example` to `.env.docker` and replace the database password. Use a long URL-safe random value (hex is convenient).
2. Run `docker compose --env-file .env.docker up --build` from the project root.
3. Visit <http://localhost:8080>. Stop with Ctrl+C, or run `docker compose --env-file .env.docker down` in another PowerShell window.
4. `down` keeps named data volumes; `down --volumes` deletes the local PostgreSQL database and uploaded images.

The included API container currently starts one worker. Add shared Redis rate limiting and object storage before running multiple API replicas.

## Render or Railway

Both providers can run Docker-based services. See [Render's Docker guide](https://render.com/docs/docker), [Render persistent disks](https://render.com/docs/disks), and [Railway's Dockerfile guide](https://docs.railway.com/builds/dockerfiles).

The backend Docker image installs the TensorFlow inference runtime and copies the included model files, so image builds and cold starts are larger than a model-free API. For either provider:

1. Create a managed PostgreSQL database and deploy the API using `backend/Dockerfile` with the repository root as build context. Set `DATABASE_URL`, `AUTH_COOKIE_SECURE=true`, `ALLOWED_ORIGINS`, and `UPLOAD_DIR` in the service environment.
2. Attach persistent storage at `/app/backend/storage` for uploads, or update `UPLOAD_DIR` to an object storage adapter when you add one. Render's default service filesystem is ephemeral, so uploaded files need a persistent disk or object store.
3. Build and deploy the frontend using `frontend/Dockerfile` with the repository root as context. The provided Nginx config expects an `api` service name on the same Docker network; if the provider deploys services separately, change the proxy target to the private API hostname.
4. Prefer one HTTPS site origin and route `/api` to the backend. The current `SameSite=Lax` session cookies work best when the browser sees a same-site frontend and API. If using different subdomains, use subdomains of the same custom domain, allow the exact frontend origin in `ALLOWED_ORIGINS`, and verify cookie behavior over HTTPS. Avoid unrelated default provider domains for frontend and API because cross-site cookies are blocked by the current policy.
5. Use a managed PostgreSQL service rather than putting a database on an ephemeral app filesystem. Store secrets in the provider's environment settings, not in Git.

Render documents Docker services and persistent disks separately; persistent disk support depends on service eligibility and plan. Review current provider terms before selecting a plan.

## Vercel frontend

Vercel can host a Vite frontend; see [Vercel's Vite guide](https://vercel.com/docs/frameworks/frontend/vite). This does not host the FastAPI app. Deploy FastAPI and PostgreSQL separately, then set `VITE_API_URL` at build time and configure the API's exact `ALLOWED_ORIGINS` value. For the current secure cookie policy, use same-site custom domains and HTTPS, or put the API behind a same-origin `/api` proxy. A Vercel default domain paired with an unrelated API domain is not a supported cookie configuration for this app as currently written.

## Model rollout

Place your trained `ml/model.keras`, ordered `ml/class_names.json`, and matching `ml/recommendations.json` in the project before building the API image. The model file is intentionally excluded from Git but is included by Docker when present. Test the model preprocessing assumptions in `ml/README.md`; large TensorFlow dependencies are optional and are not installed in the local demo environment.
