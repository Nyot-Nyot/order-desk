# OrderDesk

AI-powered B2B Order Operations platform that transforms unstructured customer conversations (starting with WhatsApp) into validated sales orders and manages the subsequent operational workflow.

## Documentation

Source-of-truth documents live under `docs/`:

- [Product Concept](docs/product-concept.md)
- [Product Requirements Document (PRD)](docs/prd.md)
- [UI/UX Design](docs/design.md)
- [Technical Design Document (TDD)](docs/tdd.md)
- [Free-Tier Deployment Runbook](docs/deployment/FREE_DEPLOYMENT.md)
- [Demo Guide](docs/deployment/DEMO_GUIDE.md)

## Tech Stack

- **Backend:** Python 3.13, FastAPI, SQLAlchemy, Pydantic
- **Database, Auth & Storage:** Supabase (PostgreSQL, Supabase Auth, Supabase Storage) or plain PostgreSQL
- **Migrations:** SQL migrations (`supabase/migrations/`) applied by `scripts/migrate.py`
- **Async Queue:** Redis + Celery (worker + Celery Beat scheduler)
- **Frontend:** Next.js 15 + TypeScript + HeroUI under `frontend/`
- **Messaging:** Meta WhatsApp Cloud API (production) or a WhatsApp Web bridge (zero-cost demos)

## Run the Demo (one command)

```bash
./scripts/demo_up.sh          # Linux / macOS
.\scripts\demo_up.ps1         # Windows
```

This seeds the demo dataset (100 products, 20 customers, sample conversations and
orders), starts the API and the dashboard, and prints the login
(`owner@orderdesk.demo` / `demo123`). No external service, API key, or Meta
account is required — the WhatsApp mock and the deterministic AI interpreter
run fully offline.

To demo with a **real phone** instead of the mock, start the bridge and open the
pairing page:

```bash
docker compose --profile whatsapp-bridge up -d bridge
# open http://127.0.0.1:8787/pairing and scan the QR code with
# WhatsApp → Linked devices → Link a device
```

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
| Scheduler | `apps/scheduler/Dockerfile` | `celery -A shared.queue.celery_app:celery_app beat` |
| Dashboard | `frontend/Dockerfile` | `node server.js` (Next.js standalone output) |
| Migrations | `apps/api/Dockerfile` | `python -m scripts.migrate` |
| WhatsApp bridge | `apps/whatsapp-bridge/Dockerfile` | `node src/index.js` |

```powershell
docker compose up -d --build
```

The `migrate` service applies pending SQL migrations before the API, worker, and
scheduler start. On a VPS with a public hostname, add the reverse proxy profile
for automatic HTTPS:

```bash
docker compose --profile vps up -d --build
```

Operational endpoints:

- `GET /health` — liveness probe.
- `GET /health/ready` — readiness probe (verifies database connectivity).

Every API response carries an `X-Request-ID` header; API and worker logs are emitted as
structured JSON documents containing the same correlation id.

Before a production start, the configuration is validated:

```bash
uv run python -m scripts.preflight
```

## Development Tracking

- [Development Progress](docs/development/PROGRESS.md)
- [Milestone Reflections](docs/development/REFLECTION.md)
