# Milestone Reflections

## Milestone: Phase 1 — Foundation

Status: Completed

### Implemented
- Supabase project provisioned (`order-desk`, ref `jznbhhajjsdprkgtyuih`, `ap-southeast-1`) and initial SQL migration applied via Supabase MCP (`supabase/migrations/20261208013600_phase1_foundation.sql`).
- Core modular monolith infrastructure under `shared/` (settings, SQLAlchemy session/base, standardized `{success, data, error}` response envelopes, domain error hierarchy, RBAC roles/permissions) and `apps/api/` (`/health`, dependency injection, `/api/v1` router).
- `modules/users` and `modules/auth` with `SupabaseAuthGateway` (GoTrue password sign-in, logout revocation, JWKS/HS256 JWT + `/auth/v1/user` session verification) and backend RBAC enforcement (`owner`, `manager`, `staff`).
- `modules/customers` with WhatsApp E.164 normalization (`+62...`), duplicate phone conflict flagging (`whatsapp_conflict`), CSV import validation, list/detail endpoints, and `identify_by_whatsapp`.
- `modules/products` with catalog CRUD/import, multi-alias management, ambiguity detection across SKUs, and tiered search (`exact_sku` -> `exact_name` -> `exact_alias` -> `partial`).

### Technical Decisions
- Aligned stack docs to **HeroUI** (`@heroui/react`) for frontend UI and **Full Supabase** (Postgres, Auth, Storage) with imperative SQL migrations in `supabase/migrations/` applied via Supabase MCP.
- Enabled RLS on all `public` tables; policies read `app_metadata.role` from JWT (never `user_metadata`) and avoid self-referential subqueries on `public.users` to prevent recursion.
- Kept `customers.whatsapp_number` non-unique and `product_aliases.normalized_alias` unique only per `(product_id, normalized_alias)` so cross-account phone conflicts and cross-SKU alias ambiguity are explicitly detected rather than silently dropped.
- Used `sqlalchemy.Uuid` in ORM models so unit/integration tests run rapidly on isolated SQLite files while matching PostgreSQL `uuid` in Supabase.

### Discoveries
- Supabase security advisor passed with 0 lints when `set search_path = ''` was set on `public.set_updated_at()` and `(select auth.uid())` / `(select auth.jwt())` wrappers were used in RLS policies.
- FastAPI `UploadFile` requires `python-multipart`, and JWKS verification uses `pyjwt[crypto]`.

### Problems and Limitations
- Supabase Auth live integration and direct PostgreSQL connection tests against `jznbhhajjsdprkgtyuih` were not executed locally yet because Supabase DB password and secret key are not stored in `.env`; automated tests verify behavior against SQLite + `FakeAuthGateway`.
- Local `docker` CLI is not installed on this workstation (Redis/local services deferred until needed).

### Follow-up
- Phase 2 (Deterministic Order Engine) will add `unit_conversions`, `price_lists`, `product_prices`, `inventory_records`, `order_tasks` (or draft container), `order_drafts`, and `order_items` via a new `supabase/migrations/` SQL migration, building deterministic pricing, unit conversion, stock freshness validation, and order calculation.
