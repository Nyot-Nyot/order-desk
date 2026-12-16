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

## Development Tracking

- [Development Progress](docs/development/PROGRESS.md)
- [Milestone Reflections](docs/development/REFLECTION.md)
