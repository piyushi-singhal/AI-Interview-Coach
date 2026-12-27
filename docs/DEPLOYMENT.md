# Deployment

The production deployment runs entirely on **Vercel**, with a **Neon PostgreSQL** database:

| Part | Runs as | Source |
|---|---|---|
| Frontend | Static files on Vercel's CDN | `frontend/` (built by `vercel.json`) |
| API | A Vercel Python function serving the FastAPI app under `/api` on the same domain | `api/index.py` → `app/` |
| Database | Neon PostgreSQL, connected through the Vercel integration | `DATABASE_URL_UNPOOLED` |

Because the API is served on the same domain, the frontend needs no API URL and no CORS setup. Why the serverless entrypoint differs from the container (lazy start-up, no connection pool, unpooled URL) is recorded in ADR-040.

Every push to `main` deploys automatically.

## Environment variables (Vercel → Project → Settings → Environment Variables)

| Variable | Value |
|---|---|
| `DATABASE_URL`, `DATABASE_URL_UNPOOLED` | added by the Neon integration |
| `APP_ENV` | `production` |
| `JWT_SECRET` | 32 or more random characters (`openssl rand -hex 32`) |
| `LLM_DEFAULT_PROVIDER` | `fake` for the offline demo, or a real provider |
| Provider API key + `*_MODEL` IDs | required for a real provider. See `.env.example`. |
| `GLOBAL_DAILY_LLM_CALL_BUDGET` | keep low on a public demo |
| `OPENAI_BASE_URL` | optional: any OpenAI-compatible endpoint. The live demo uses Groq (`https://api.groq.com/openai/v1`) with `openai/gpt-oss-20b` for role analysis and interviewer turns and `openai/gpt-oss-120b` for planning, evaluation and reports. Free-tier limits are per model (100 requests/day, 8,000 tokens/minute when checked on 2026-12-27), so splitting models roughly doubles capacity. |
| `CANDIDATE_PROFILE_MODEL` | model for resume analysis (the live demo uses `openai/gpt-oss-120b`) |
| `OPENAI_REASONING_EFFORT`, `LLM_MAX_OUTPUT_TOKENS` | `low` and `6000` for reasoning models, whose hidden reasoning counts against the output limit |

In production the API refuses to start if `JWT_SECRET` is weak, `LOG_CONTENT=true`, or `CORS_ORIGINS` contains `*`.

## Database migrations and demo data

Migrations are not run by the build. After a schema change, run them from a machine that has the unpooled URL:

```bash
DATABASE_URL="<DATABASE_URL_UNPOOLED>" alembic upgrade head
DATABASE_URL="<DATABASE_URL_UNPOOLED>" python scripts/seed_demo.py   # optional demo account
```

The URL can be pasted exactly as Neon provides it; it is converted to the async driver format automatically.

## Checks after a deploy

- `GET https://<domain>/api/health` returns `{"status":"ok","db":"ok",…}`
- `BASE_URL=https://<domain>/api python scripts/smoke_e2e.py` runs a full interview through to the report

## Alternative: container hosting

`docker/Dockerfile.api` runs the same API with uvicorn on any Docker host (port 8000, with `alembic upgrade head` as the release command). Deploy the frontend with `VITE_API_BASE_URL=https://<api-host>` and set `CORS_ORIGINS` to the frontend's URL.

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
