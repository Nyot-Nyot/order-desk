# OrderDesk

AI-powered B2B Order Operations platform that transforms unstructured customer conversations (starting with WhatsApp) into validated sales orders and manages the subsequent operational workflow.

## Documentation

Source-of-truth documents live under `docs/`:

- [Product Concept](docs/product-concept.md)
- [Product Requirements Document (PRD)](docs/prd.md)
- [UI/UX Design](docs/design.md)
- [Technical Design Document (TDD)](docs/tdd.md)

## Tech Stack (Proposed MVP)

- **Backend:** Python 3.13, FastAPI, SQLAlchemy, Alembic, Pydantic
- **Database:** PostgreSQL
- **Async Queue:** Redis + Celery
- **Frontend:** Next.js + TypeScript (planned under `frontend/`)

## Local Setup

1. Copy environment variables:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Create / sync Python virtual environment:
   ```powershell
   uv sync
   ```
3. Start infrastructure services (PostgreSQL & Redis):
   ```powershell
   docker compose up -d
   ```

## Development Tracking

- [Development Progress](docs/development/PROGRESS.md)
- [Milestone Reflections](docs/development/REFLECTION.md)
