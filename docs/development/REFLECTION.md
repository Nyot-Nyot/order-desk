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

---

## Milestone: Phase 2 — Deterministic Order Engine

Status: Completed

### Implemented
- Supabase SQL migration (`supabase/migrations/20261208014600_phase2_deterministic_order_engine.sql`) applied via MCP: `unit_conversions`, `price_lists`, `product_prices`, `inventory_records`, `order_tasks`, `order_drafts`, `order_items` with RLS policies and foreign-key indexes.
- `modules/products`: deterministic `difflib`/token fuzzy fallback (`FUZZY_MATCH_THRESHOLD=0.72`) with ambiguity margin flagging and `UnitConversionModel` (`convert_quantity` preferring product-specific rules over global rules).
- `modules/pricing`: customer-specific priority over general price lists, active status and UTC effective-date window validation, and `Decimal` `ROUND_HALF_UP` line calculation.
- `modules/inventory`: sellable stock (`available - reserved`), unit conversion alignment, and freshness threshold validation (`source_unavailable` when missing or stale).
- `modules/orders`: `OrderDraftService` validating structured drafts end-to-end without AI, aggregating item/customer statuses to explicit `WorkflowState` and `ValidationStatus`, plus `/api/v1/orders`, `/api/v1/orders/drafts`, `/api/v1/orders/{id}`, `/api/v1/orders/{id}/draft`, and `/api/v1/orders/{id}/cancel`.

### Technical Decisions
- Separated `order_tasks`, `order_drafts`, and `order_items` from future `sales_orders` per TDD Section 5.5, and used `sqlalchemy.JSON` so ORM models work on both PostgreSQL (`jsonb`) and SQLite test DBs.
- Split RLS write policies into explicit `INSERT`/`UPDATE`/`DELETE` instead of `FOR ALL` alongside `FOR SELECT` to avoid `multiple_permissive_policies` warnings in Supabase Advisors.

### Discoveries
- Supabase Security Advisor returned 0 lints on all 12 tables across Phase 1 and Phase 2.
- `OrderDraftService` cleanly handles ambiguity (`requires_clarification`), insufficient stock (`partially_available`), stale/missing stock (`source_unavailable`), and customer conflict (`requires_human_review`) deterministically.

### Problems and Limitations
- Promotion rules beyond line-item `discount_percent` and tax rates (`tax_amount`) are defaulted to `0.00` until promo/tax configuration is added.
- Pricing/inventory admin CSV import endpoints are not exposed yet (service methods exist for seeding/tests).

### Follow-up
- Phase 3 (AI Interpretation) will wrap `AIProvider` adapter, intent classification, structured Pydantic order extraction, and clarification generation around `CustomerService`, `ProductService`, and `OrderDraftService`.
