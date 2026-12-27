# Deployment

The system has two deployable parts:

| Part | Where | Why |
|---|---|---|
| Frontend (React build) | **Vercel** | Static files; `vercel.json` at the repo root configures everything. |
| API (FastAPI) + PostgreSQL | **Any Docker host** (Render, Railway, Fly.io, ECS) | Long-running process with a database connection pool, migrations and multi-second model calls. Serverless functions are a poor fit for these. |

Deploy the API first, because the frontend needs its URL at build time.

## 1. Database

Create a managed **PostgreSQL 16** database and copy its connection URL.

You can paste the URL exactly as the host provides it. `postgres://…`, `postgresql://…` and `?sslmode=require` are all converted to the async driver format automatically.

## 2. API

Deploy `docker/Dockerfile.api` from this repository, and run `alembic upgrade head` as the pre-deploy (release) command. The container listens on port **8000**.

| Variable | Value |
|---|---|
| `APP_ENV` | `production` |
| `DATABASE_URL` | the URL from step 1 |
| `JWT_SECRET` | 32 or more random characters (`openssl rand -hex 32`) |
| `CORS_ORIGINS` | your Vercel URL, e.g. `https://ai-interview-coach.vercel.app` (comma-separate several) |
| `LLM_DEFAULT_PROVIDER` | `fake` for an offline demo, or a real provider |
| Provider API key + `*_MODEL` IDs | required for a real provider. See `.env.example`. |
| `GLOBAL_DAILY_LLM_CALL_BUDGET` | a low value for a public demo |

In production the API refuses to start if `JWT_SECRET` is weak, `LOG_CONTENT=true`, or `CORS_ORIGINS` contains `*`.

Check that it's running: `GET https://<api-host>/health` should return `{"status":"ok","db":"ok",…}`.

## 3. Frontend on Vercel

1. In Vercel, choose **Add New → Project** and import this repository. **Leave the Root Directory as `./`**, because `vercel.json` already points the build at `frontend/`.
2. Add the environment variable **`VITE_API_BASE_URL`** = `https://<api-host>`, with no `/api` suffix and no trailing slash.
3. Deploy.

`vercel.json` does the following:
- installs and builds `frontend/`, and serves `frontend/dist`
- sends client-side routes (for example `/report/<id>`) to `index.html`
- sets security headers (CSP, frame denial, `nosniff`) and long-lived caching for hashed assets

`.vercelignore` keeps the Python backend out of the Vercel build.

`VITE_API_BASE_URL` is read **at build time**. After changing it, redeploy.

## 4. Smoke test

```bash
BASE_URL=https://<api-host> python scripts/smoke_e2e.py
```

This registers a user and runs a full interview through to the report. Optionally, seed a demo account with `python scripts/seed_demo.py` in the API container (login `demo@example.com` / `demo-password`).

The microphone only works on HTTPS origins. Vercel and the hosts above provide HTTPS by default.

---

## Local development

```bash
cp .env.example .env            # set JWT_SECRET; LLM_DEFAULT_PROVIDER=fake needs no keys
make up                         # Docker Compose: db, migrate, api, web → http://localhost:8080
make seed                       # optional demo data
```

Without Docker for the app processes:

```bash
uv sync --extra dev
docker compose -f docker/docker-compose.yml up -d db
alembic upgrade head
make dev                                  # API on :8000
cd frontend && npm ci && npm run dev      # SPA on :5173, proxies /api to :8000
```

Quality checks: `make lint typecheck test`, `make frontend-lint frontend-test`, `make prompts-verify`.
