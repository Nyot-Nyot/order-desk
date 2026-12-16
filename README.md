# OrderDesk

AI-powered B2B Order Operations platform that transforms unstructured customer conversations (starting with WhatsApp) into validated sales orders and manages the subsequent operational workflow.

## Documentation

Source-of-truth documents live under `docs/`:

- [Product Concept](docs/product-concept.md)
- [Product Requirements Document (PRD)](docs/prd.md)
- [UI/UX Design](docs/design.md)
- [Technical Design Document (TDD)](docs/tdd.md)

## Tech Stack

- **Backend:** Python 3.13, FastAPI, SQLAlchemy, Pydantic
- **Database, Auth & Storage:** Supabase (PostgreSQL, Supabase Auth, Supabase Storage)
- **Migrations:** Supabase SQL migrations (`supabase/migrations/`)
- **Async Queue:** Redis + Celery
- **Frontend:** Next.js + TypeScript + HeroUI (planned under `frontend/`)

## Local Setup

1. Copy environment variables and fill in your Supabase credentials:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Create / sync Python virtual environment:
   ```powershell
   uv sync
   ```
3. Start local Redis (and optional local services) via Docker Compose:
   ```powershell
   docker compose up -d
   ```

## Production Containers

Production images are defined for each runtime:

| Service | Dockerfile | Command |
|---|---|---|
| API | `apps/api/Dockerfile` | `uvicorn apps.api.main:app --host 0.0.0.0 --port 8000` |
| Worker | `apps/worker/Dockerfile` | `celery -A shared.queue.celery_app:celery_app worker` |
| Dashboard | `frontend/Dockerfile` | `node server.js` (Next.js standalone output) |

```powershell
docker compose up -d --build api worker frontend
```

Operational endpoints:

- `GET /health` — liveness probe.
- `GET /health/ready` — readiness probe (verifies database connectivity).

Every API response carries an `X-Request-ID` header; API and worker logs are emitted as
structured JSON documents containing the same correlation id.

## Development Tracking

- [Development Progress](docs/development/PROGRESS.md)
- [Milestone Reflections](docs/development/REFLECTION.md)
