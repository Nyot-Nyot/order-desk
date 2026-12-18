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

---

## Milestone: Phase 3 — AI Interpretation

Status: Completed

### Implemented
- `modules/agent/domain/schemas.py` & `application/validation.py`: Pydantic output schemas (`OrderExtractionOutput`, `IntentClassificationOutput`, `ProductCandidateChoiceOutput`, `ClarificationMessageOutput`, `AgentContext`) with markdown-fence stripping, bounded retry loop (`run_with_schema_retry`), and explicit `quantity_unclear`/`unit_unclear` flags so incomplete items are never dropped or defaulted.
- `modules/agent/infrastructure/nvidia_nim.py`: `NvidiaNimAIProvider` targeting NVIDIA NIM `nvidia/nemotron-3.5-lightning-30b-a3b` with `chat_template_kwargs: {"enable_thinking": False}`, `<untrusted_customer_message>` prompt-injection isolation, and `TokenUsage` tracking.
- `modules/agent/infrastructure/mock_provider.py`: `DeterministicMockAIProvider` for fast offline unit/integration evaluation.
- `modules/agent/application/services.py` & `api/routes.py`: `OrderInterpretationService` + `POST /api/v1/orders/interpret` bridging AI extraction, catalog-constrained disambiguation, deterministic `OrderDraftService` validation, and targeted Indonesian clarification generation.
- `tests/integration/test_ai_interpretation_eval.py`: Automated evaluation suite covering all 10 TDD Section 15.3 test cases.

### Technical Decisions
- Selected `nvidia/nemotron-3.5-lightning-30b-a3b` with `enable_thinking: False` after benchmarking live NVIDIA NIM endpoints (`google/gemma-3-12b-it` returned 404, `kimi-k3.1-pro` returned 503 queue wait, `mistral-large` timed out, while Nemotron 3.5 Lightning responded in ~1.6s with clean JSON).
- Kept NVIDIA NIM API key strictly in local gitignored `.env` (`AI_API_KEY`) and defaulted `AI_PROVIDER=mock` in `.env.example` and `tests/conftest.py`.
- Handled unclear quantities/units (`create_pending_clarification_draft` / `attach_unclear_items`) separately from `OrderItemModel.requested_quantity > 0` so missing quantities never trigger hallucinated `1` values.

### Discoveries
- Live NVIDIA NIM prompt testing revealed that `"minyak 1 liter 2 dus"` initially split `"1 liter"` into an extra item until the system prompt explicitly instructed the model to keep size/volume descriptors inside `mentioned_name` / `attributes`.

### Problems and Limitations
- Multi-turn clarification reply merging (`CLARIFICATION_REPLY` updating an existing `waiting_for_customer` draft) and persistent workflow event/timeout tracking require the durable workflow engine in Phase 4.

### Follow-up
- Phase 4 (Durable Workflow) will add `conversations`, `messages`, `workflow_events`, `tool_executions`, and `outbox_events` tables, workflow state machine transitions, Celery + Redis task stubs, retry/timeout handling, and multi-turn workflow resumption.

---

## Milestone: Phase 4 — Durable Workflow

Status: Completed

### Implemented
- Supabase SQL migration (`supabase/migrations/20261208113800_phase4_durable_workflow.sql`) applied via MCP: extended `order_tasks` (`current_step`, `last_processed_event_id`, `retry_count`, `expires_at`) and added `workflow_events`, `tool_executions`, `outbox_events`, and append-only `audit_logs` with RLS enabled (`0` security lints).
- `modules/audit`: append-only `AuditRepository`/`AuditService` (no update or delete endpoints) and `GET /api/v1/audit-logs`.
- `modules/workflows/domain`: explicit `WorkflowStateMachine` (`validate_transition`) and transient-vs-permanent error classifier with exponential backoff.
- `modules/workflows/application`: `WorkflowService` supporting atomic state transitions, idempotency key deduplication, stateless worker resumption from persisted DB drafts (`handle_customer_reply`), transactional outbox publishing (`publish_pending_outbox`), clarification timeout expiration (`expire_timed_out_workflows`), `GET /api/v1/orders/{id}/timeline`, and `POST /api/v1/orders/{id}/reply`.
- `shared/queue`, `apps/worker`, `apps/scheduler`: Celery + Redis configuration and beat schedule for outbox publishing and timeout expiration.

### Technical Decisions
- Merged clarified items in `handle_customer_reply` while preserving previously `valid` draft items per PRD FR-CLAR-02 so valid items are never lost or needlessly re-extracted.
- Stored all workflow states, events, retries, and outbox rows in PostgreSQL/Supabase rather than Celery/Redis memory so workflows survive worker restarts.

### Discoveries
- Separating `audit_logs` write policies (`SELECT` and `INSERT` only, no `UPDATE`/`DELETE` policies) enforces append-only auditability at both the application and RLS layers.

### Problems and Limitations
- Celery worker and Beat scheduler were verified structurally and via typechecks/imports, while live Redis broker execution is deferred because Docker/Redis is not installed on this workstation.

### Follow-up
- Phase 5 (Transaction Lifecycle) will build versioned `quotations`, `customer_confirmations`, policy-enforced `approvals`, idempotent `sales_orders` creation, and timeout reconciliation.

---

## Milestone: Phase 5 — Transaction Lifecycle

Status: Completed

### Implemented
- Supabase SQL migration (`supabase/migrations/20261208114900_phase5_transaction_lifecycle.sql`) applied via MCP: `quotations`, `customer_confirmations`, `approvals`, `sales_orders`, `sales_order_items` with RLS enabled (`0` security lints).
- `modules/quotations`: versioned quotation generation from valid drafts (`QT-<task>-V<n>`), automatic superseding of prior versions, outbox-driven sending, and explicit confirmation recording (`confirmed`, `rejected`, `change_requested`, `ambiguous`) via `/api/v1/quotations/*` and `/api/v1/orders/{id}/quotation`.
- `modules/approvals`: policy evaluation (`auto_approve_max_total`, unverified/conflicting customer), invalidation of approvals tied to older quotation versions, RBAC-enforced `approve`/`reject` (`/api/v1/approvals/*`).
- `modules/orders`: `SalesOrderGateway` port + `InternalDatabaseSalesOrderGateway`, atomic idempotent `SalesOrderService.create_sales_order` enforcing all FR-SO-01 preconditions, `uncertain` timeout capture, and `reconcile_sales_order` (`/api/v1/orders/{id}/sales-order*`).

### Technical Decisions
- Defaulted sales order idempotency keys to `create-sales-order:{order_task_id}:{quotation_version}` per TDD Section 12.1 and enforced unique constraints on both `sales_orders.idempotency_key` and `sales_orders.order_task_id`.
- Stored `items_snapshot` on `quotations` so sales order items reflect the exact prices and quantities confirmed by the customer even if the catalog or draft later changes.

### Discoveries
- Gateway timeout tests verified that `uncertain` sales orders remain reconcilable without creating duplicate transactions when `SalesOrderGateway.get_sales_order_status` confirms prior creation.

### Problems and Limitations
- External ERP connectors remain deferred behind `SalesOrderGateway` per TDD Section 10.6; only `InternalDatabaseSalesOrderGateway` is implemented for MVP.

### Follow-up
- Phase 6 (Messaging Integration) will implement WhatsApp Business Platform webhook verification/signature validation, `conversations`/`messages` persistence, duplicate `external_message_id` filtering, and outbound delivery status handling.


---

## Milestone: Phase 6 — Messaging Integration

Status: Completed

### Implemented
- `supabase/migrations/20261208115700_phase6_messaging_integration.sql` (`conversations`, `messages`, `order_tasks.conversation_id` FK, RLS verified with 0 security lints).
- `modules/integrations/whatsapp/` (`WhatsAppGateway`, `WhatsAppCloudAdapter`, `MockWhatsAppGateway`, HMAC-SHA256 `X-Hub-Signature-256` validation, Meta webhook parser).
- `modules/conversations/` (`ConversationModel`, `MessageModel`, thread listing, detail view, `human_takeover`, manual operator replies with `sender_type="operator"`).
- `modules/messaging/` (`MessageIntakeService` persisting inbound messages first, filtering duplicate `external_message_id`, routing into order interpretation/clarification/quotation confirmation/cancellation, and updating Meta delivery status callbacks).
- `modules/dashboard/` (`GET /api/v1/dashboard/summary`, `/dashboard/exceptions`, `/dashboard/activity` computed from `order_tasks`, `approvals`, `sales_orders`, `conversations`, and `audit_logs`).
- `apps/api/routes/__init__.py` & `tests/integration/test_messaging_and_whatsapp.py` (3 integration tests covering webhook verification/HMAC signature, deduplication, status callbacks, end-to-end WhatsApp order-to-sales-order flow, and operator takeover).

### Technical Decisions
- Kept `MockWhatsAppGateway` sharing the exact `verify_meta_signature` and `parse_whatsapp_webhook` functions with `WhatsAppCloudAdapter` so signature checks and payload parsing are tested uniformly offline without network flakiness.
- Configured `QuotationRepository` read queries with `populate_existing=True` so freshly committed `CustomerConfirmationModel` rows are immediately visible to subsequent `SalesOrderService` checks within the same request/webhook session.
- Mapped `DashboardService` attention/completion filters strictly to `WorkflowState` enum values (`completed`, `human_required`, `waiting_for_customer`, `blocked`, `failed`).

### Discoveries
- SQLAlchemy sessions configured with `expire_on_commit=False` keep `selectinload` collections stale across commits in the same session unless `populate_existing=True` or explicit expiration is applied.

### Problems and Limitations
- Outbound media/template attachments and multi-turn image OCR are out of scope for MVP (text/interactive messages handled; unsupported media types receive a polite Indonesian text fallback).

### Follow-up
- Phase 7 (Dashboard) will build the Next.js + TypeScript + HeroUI web application (`frontend/`) consuming `/api/v1/*` and add FastAPI CORS configuration.

---

## Milestone: Phase 7 — Dashboard

Status: Completed

### Implemented
- Backend API readiness (`apps/api/main.py`, `shared/config.py`, `apps/api/dependencies.py`): added configurable `CORSMiddleware`, `LocalDemoAuthGateway` (strictly blocked when `app_env == "production"`), `GET /api/v1/orders/{order_id}/quotations`, and additive optional enrichment fields (`customer_name`, `customer_code`, `conversation_id`, `product_sku`, `product_name`) on order, conversation, and approval responses.
- Next.js 15 + TypeScript + HeroUI (`@heroui/react@2.8.10` + Tailwind CSS) application under `frontend/` with typed API client (`src/lib/api.ts`), session auth provider (`src/lib/auth.tsx`), RBAC capability map (`src/lib/rbac.ts`), and responsive `AppShell`.
- P0 operational screens: Overview (`/`), Live Orders (`/orders`), Order Detail (`/orders/[id]` with visual separation of mutable Draft vs verified Sales Order, draft editor modal, quotation lifecycle actions, and chronological workflow/audit timeline), 3-panel Conversations (`/conversations` with takeover and manual operator replies), Approval Queue (`/approvals`), and Exceptions (`/exceptions`).
- P1/P2 screens: Customers (`/customers` + CSV import), Products (`/products` + match tester + alias/unit conversion inspection + CSV import), Activity Logs (`/activity`), and Settings (`/settings`).
- Frontend unit tests (`frontend/src/__tests__/lib.test.ts`), TypeScript typecheck, ESLint, and production `next build` all passing.

### Technical Decisions
- Used system font stack variables instead of `next/font/google` so `next build` succeeds deterministically in offline/sandboxed CI environments without external Google Fonts requests.
- Enriched list responses using bulk `IN (...)` queries in API route helpers to preserve zero-N+1 query behavior while keeping domain/service contracts intact.
- Kept `LocalDemoAuthGateway` opt-in (`AUTH_MODE=local_demo`) and explicitly disallowed in `production` so local/demo evaluation works without exposing Supabase secrets while production remains strictly Supabase Auth.

### Discoveries
- `@heroui/react@2.8.10` bundles nested Tailwind v4 types inside its package, requiring a narrow plugin type assertion in `tailwind.config.ts` when paired with Tailwind v3.4.
- ESLint flat config needed explicit `.next/**` and `next-env.d.ts` ignores so `eslint .` does not lint generated Next.js build output.

### Problems and Limitations
- Live browser Playwright E2E against a running Next.js + FastAPI pair is not bundled in Phase 7; frontend verification currently covers TypeScript compilation, ESLint, production build, and Node unit tests alongside backend `TestClient` integration tests.

### Follow-up
- Phase 8 (Evaluation and Hardening) will deliver the 100-product / 20-customer demo dataset seeder, quantitative AI & product-matching evaluation suite, PRD Scenarios A–G E2E tests, failure simulation tests, performance benchmarks, and security review.

---

## Milestone: Phase 8 — Evaluation and Hardening

Status: Completed

### Implemented
- `scripts/seed_demo.py` & `tests/integration/test_seed_demo.py`: idempotent PRD Section 4.2 demo seeder (3 RBAC users, 100 SKUs across 10 categories with aliases, 20 customers including VIP/inactive/conflict cases, 4 price lists with promo discounts, 6 unit conversion rules, 100 inventory snapshots, and sample order workflows).
- `tests/agent/test_ai_evaluation_metrics.py`: quantitative evaluation suite achieving 100% (20/20) SKU matching, 100% quantity/unit extraction, 100% deterministic pricing, 100% ambiguity escalation, and 100% prompt injection rejection.
- `tests/e2e/test_prd_scenarios.py`: full end-to-end verification of all 7 PRD Section 12 acceptance scenarios (A–G), including quotation change-request revision (`MessageIntent.REQUEST_CHANGE`) superseding old quotations and blocking confirmation of superseded versions.
- `tests/workflow/test_failure_simulation.py`: verified worker restart resumption across DB sessions, AI provider outage durability, outbound WhatsApp delivery failure isolation, clarification timeout expiration, and approval rejection blocking.
- `tests/integration/test_performance_and_security.py` & `docs/development/EVALUATION.md`: verified PRD Section 10.2 latency targets and TDD Section 13 security/RBAC/webhook-signature/append-only audit guarantees.

### Technical Decisions
- Wired `MessageIntent.REQUEST_CHANGE` end-to-end across `DeterministicMockAIProvider`, `MessageIntakeService`, and `WorkflowService.handle_customer_reply` so post-quotation quantity revisions replace the matching draft line item cleanly instead of duplicating line items.
- Kept `tests/e2e`, `tests/agent`, and `tests/workflow` runnable offline with `MockWhatsAppGateway` and `DeterministicMockAIProvider` while testing exact HTTP/webhook/DB contracts.

### Discoveries
- Quantitative evaluation caught a clause-parsing precedence bug where `<name> <qty> <unit>` matched trailing size descriptors (`"5 dus minyak 1 liter"` -> `1 liter`) ahead of `<qty> <unit> <name>`; reversing precedence and excluding bare `<qty> <known_unit>` from product-name extraction fixed both evaluation and Scenario C/D replies.
- On Windows, `TestClient` (AnyIO `BlockingPortal`) requires running outside the restricted sandbox (`BypassSandbox: true`) due to loopback socketpair restrictions inside the sandbox.

### Problems and Limitations
- Live external NVIDIA NIM, Meta Cloud WhatsApp API, Redis/Celery worker execution, and live Supabase Auth/PostgreSQL runtime connections require real environment credentials and Docker/Redis services not provisioned locally on this workstation.

### Follow-up
- MVP implementation and Phase 1–8 verification are complete. Provision `.env` with Supabase Auth/Postgres, Redis, WhatsApp Cloud API, and NVIDIA NIM keys when deploying to staging/demo.

---

## Milestone: Phase 9 — UI Polish & Operator Completeness (Tahap 1)

Status: Completed

### Implemented
- Task 1–3 (previously committed): HeroUI/Tailwind theme compilation fix, visual hierarchy polish across all dashboard pages, release-to-AI endpoint (`POST /api/v1/conversations/{id}/release`) and live 5s polling/refresh in Conversations & Live Orders.
- Task 4: Manual Order Draft creation modal on `/orders` wired to `POST /api/v1/orders/drafts` with line-item builder; single-record Customer/Product create & edit endpoints (`POST/PATCH /api/v1/customers`, `POST/PATCH /api/v1/products`) with RBAC (owner/manager) and UI forms on `/customers` and `/products`.
- Task 5: Settings & Governance console — persistent `automation_policies` table + migration, `GET/PUT/DELETE /api/v1/settings/policies`, user/role management `GET/PATCH /api/v1/users`, Sales Order CSV export `GET /api/v1/orders/sales-orders/export`, and printable Quotation view at `/quotations/[id]/print`.
- Frontend: API client methods + TypeScript types for all new endpoints; automation policies panel and user/role management added to `/settings`.

### Technical Decisions
- Customer/Product create/update reuse existing deterministic services (normalized WhatsApp, SKU uniqueness, unit normalization) so single-record forms behave identically to CSV import.
- Automation policies stored as `policy_key` + JSON `policy_value` so operators can tune arbitrary rules without schema changes; RLS restricted to owner/manager.
- Users endpoint reuses the existing `users`/`roles` tables; role updates validated against seeded roles and protected by `MANAGE_AUTOMATION_POLICIES`.
- Printable Quotation view uses `@media print` to hide chrome and render a clean receipt-style copy.

### Discoveries
- HeroUI `Button.onPress` expects `PressEvent` while form `onSubmit` passes `FormEvent`; split submit handlers into a submit wrapper and a press handler to satisfy TypeScript.
- `TableColumn.align` accepts `start|center|end` while `TableCell.align` accepts `left|center|right|justify` in HeroUI.

### Problems and Limitations
- Live browser (Playwright) E2E against a running Next.js + FastAPI pair could not be executed locally (no browser/runtime provisioned); verification covered TypeScript typecheck, ESLint, production build, and backend `pytest`.
- Live external services (NVIDIA NIM, WhatsApp Cloud, Redis/Celery, Supabase Auth/Postgres) remain deferred; tests run against SQLite + fakes/mocks.

### Follow-up
- Phase 10: replace no-op outbox publisher with real WhatsApp dispatcher, deterministic inventory reservation on SO creation, auth refresh-token rotation, STT provider, production Dockerfiles, `/health/ready` probe, and full live smoke verification.

---

## Milestone: Phase 10 — Production Readiness & Live Operations (Tahap 2)

Status: Completed

### Implemented
- Task 1: `apps/worker/tasks/workflow_tasks.py` now dispatches due transactional outbox rows through the configured `WhatsAppGateway` (`clarification.requested` / `quotation.ready` become outbound messages; other events are acknowledged without side effects).
- Task 2: deterministic inventory reservation on Sales Order creation (`reserved_quantity` incremented under a `SELECT ... FOR UPDATE` lock, unit conversion via `ProductService.convert_quantity`, explicit `INSUFFICIENT_STOCK` / `INVENTORY_STALE` / `INVENTORY_RECORD_MISSING` / `STOCK_UNIT_CONVERSION_UNSUPPORTED` codes, release on reconcile `not_found`) plus a configurable `WebhookSalesOrderGateway` (HMAC-SHA256 signature + `X-OrderDesk-Idempotency-Key`) selected through `SALES_ORDER_GATEWAY_MODE`.
- Task 3: refresh-token rotation (`POST /api/v1/auth/refresh`, single-use tokens) with automatic frontend retry on `TOKEN_EXPIRED`, user provisioning (`POST /api/v1/users`), identity sync (`POST /api/v1/users/sync-auth`, `POST /api/v1/users/{id}/sync-auth`), and the `MANAGE_USERS` RBAC permission.
- Task 4: `STTProvider` port with `MockSTTProvider` and `OpenAICompatibleSTTProvider`, WhatsApp voice-note download + transcription before order interpretation, and media/transcript metadata persisted inside `messages.content` JSON.
- Task 5: production images (`apps/api/Dockerfile`, `apps/worker/Dockerfile`, `frontend/Dockerfile` with Next.js standalone output), docker-compose services for api/worker/frontend/redis, `shared/logging.py` (JSON formatter + contextvar correlation id), request-logging middleware with `X-Request-ID` propagation, and `GET /health/ready` performing a live `SELECT 1` database check.
- Task 6: full verification pass — backend `ruff`/`mypy`/`pytest` (95 passed), frontend `test`/`typecheck`/`lint`/`build`, static migration security checks, and live browser smoke verification of every dashboard page.

### Technical Decisions
- Stock reservation increments `reserved_quantity` instead of decrementing `available_quantity`, keeping `available_quantity` as the physical snapshot and `sellable = available - reserved` as the derived commitment (TDD Section 5.4).
- The ERP adapter stays behind the `SalesOrderGateway` port with `internal` as the default mode, so MVP behaviour is unchanged until a real endpoint is configured.
- Request correlation uses a `contextvars.ContextVar` rather than thread-local state so worker tasks can bind their own ids (`celery:<task>`) while preserving async context isolation.
- The API logging middleware is registered *before* CORS so CORS stays outermost and decorates error responses; unhandled exceptions are converted into the standard `{success, data, error}` envelope instead of leaking tracebacks.
- Frontend `NEXT_PUBLIC_API_BASE_URL` is injected as a Docker build argument, because `NEXT_PUBLIC_*` values are inlined into the client bundle at build time and cannot be changed at container start.
- `shared/database/schema.py` centralises ORM model registration so `Base.metadata.create_all` always covers every table regardless of which entry point triggered the bootstrap.

### Discoveries
- `LocalDemoAuthGateway` is backed by the same `public.users` table as the dashboard profiles, so `UserProvisioningService.create_user` had to reuse the gateway-created row instead of inserting a second one; the duplicate insert surfaced as a live `UNIQUE constraint failed: users.email` 500.
- Starlette's `BaseHTTPMiddleware` re-raises unhandled exceptions before CORS can decorate the response, so a 500 produced an opaque browser network error rather than the API error envelope.
- The Next.js production build blocks on Windows while the standalone server holds files inside `.next`; the build only completes after the server process is stopped.
- `next start` warns that it is unsupported with `output: "standalone"`; the container entrypoint must run `node .next/standalone/server.js` (with `.next/static` and `public/` copied alongside it).

### Problems and Limitations
- The Supabase Security Advisor could not be executed: no `supabase` CLI/MCP/psql client and no database credentials are available on this workstation. `tests/unit/test_migration_security.py` provides an offline proxy that asserts RLS on every `public` table, per-operation policies (no `for all`), `(select auth.jwt())`-wrapped helpers, and pinned `search_path` on trigger functions.
- Docker, Redis, WhatsApp Cloud API, and NVIDIA NIM are unavailable, so the new container images and the live Celery outbox loop could not be executed end-to-end; verification used SQLite with fake/mock adapters.
- `uv run mypy .` still fails because of a pre-existing duplicate-module configuration in the legacy `tests/` layout; the supported invocation remains `uv run mypy apps modules shared`.

### Follow-up
- Provision the deployment environment (Supabase Auth/Postgres credentials, Redis, WhatsApp Cloud API token, NVIDIA NIM key), then run `docker compose up -d --build api worker frontend` and re-run the live external verification that could not be performed here.

---

## Milestone: Phase 11 — Live Demo & Free Deployment Readiness (Tahap 3)

Status: Completed

### Implemented
- Task 1: WhatsApp reliability layer — `send_template` added to the `WhatsAppGateway` port, the Cloud API adapter, and the mock; `MessagingPolicy` decides between free-form replies and approved templates using the 24-hour customer service window (last inbound timestamp per conversation); Meta Graph API errors are normalised into stable application codes (`modules/integrations/whatsapp/errors.py`); `WHATSAPP_DEMO_ALLOWED_NUMBERS` allowlist ignores unknown senders.
- Task 2: WhatsApp Web bridge (`apps/whatsapp-bridge/`, Node + Baileys) with a pairing QR page (`/pairing`, `/qr.png`), inbound payloads translated into the **Meta Cloud API shape** so the existing webhook parser and order pipeline are reused unchanged, HMAC-signed forwarding, and a Python `WhatsAppWebBridgeGateway` adapter selected through a shared `build_whatsapp_gateway` factory.
- Task 3: PostgreSQL migration runner (`scripts/migrate.py`) applying `supabase/migrations/*.sql` in order, tracked in `public.schema_migrations` with SHA-256 checksums, plus a **Supabase compatibility shim** (`auth.users`, `auth.uid()`, `auth.jwt()`, `anon`/`authenticated`/`service_role`) so plain PostgreSQL can run the Supabase-flavoured migrations unchanged; `scripts/seed_demo.py --skip-schema-create` for deployed environments.
- Task 4: complete production stack — `migrate` service (runs before api/worker/scheduler), Celery Beat `scheduler` image, Caddy reverse proxy with automatic TLS (`deploy/caddy/Caddyfile`), healthchecks for every long-running service, and a static configuration preflight (`shared/preflight.py`, `scripts/preflight.py`) that refuses to start a production deployment using demo auth, SQLite, debug mode, or an empty CORS list.
- Task 5: free-tier deployment runbook (`docs/deployment/FREE_DEPLOYMENT.md`) and operational scripts (`deploy/bootstrap.sh`, `update.sh`, `backup.sh`, `restore.sh`, `healthcheck.sh`) with a complete `deploy/env.production.example` and an expanded `.env.example`.
- Task 6: one-command demo runner (`scripts/demo.py` with `scripts/demo_up.sh` / `scripts/demo_up.ps1` wrappers) that seeds the dataset, starts the API and the dashboard, waits for readiness, and prints the URLs and credentials; presenter script (`docs/deployment/DEMO_GUIDE.md`) plus verification helpers (`scripts/send_demo_message.py`, `scripts/show_conversation.py`).
- Task 7: final verification — backend `ruff`/`mypy`/`pytest` (**172 passed**), frontend `test`/`typecheck`/`lint`/`build`, bridge unit + live HTTP API tests (9 passed), live browser verification of all 11 dashboard pages (0 console errors), and a live end-to-end order → quotation → confirmation → sales order run against the running demo stack.

### Technical Decisions
- **One pipeline, two transports.** The bridge forwards Meta-shaped payloads, so no order, pricing, or workflow code changed to support it; `WhatsAppGateway` remains the only messaging port and the transport is selected in a single factory used by both the API and the Celery worker.
- **Templates only outside the service window.** Inside the window the agent keeps sending free-form messages (best UX); once it expired it switches to the approved template, and falls back to free-form if the template send fails, always recording the failure instead of silently dropping the message.
- **The bridge is explicitly demo-only.** It is documented as not being an official Meta integration and not satisfying Meta's Business Messaging Policy; the production path stays the Cloud API. The runbook and the demo guide both repeat this scope note.
- **Compose is the single deployment path.** `migrate` completes before the application services start (`service_completed_successfully`), so a fresh VPS never serves traffic against a missing schema. `caddy` and `bridge` are opt-in profiles to keep the default stack small.
- **`APP_ENV=demo` is a third environment.** `production` hard-blocks demo auth; `demo` allows it with a loud warning, which keeps the free public demonstration deployable without Supabase credentials.
- **Static preflight instead of runtime probes.** The configuration checks never touch the network, so they can run in a container healthcheck, a CI pipeline, or `scripts/preflight.py` without side effects.

### Discoveries
- A short per-request HTTP timeout breaks the Next.js dev server: the first request triggers a page compilation that takes ~35 s, and aborting it restarts the compilation forever. The demo runner now uses a 60-second request timeout for the dashboard.
- `next dev` binds to `localhost` and can resolve to `::1` only, so readiness checks must target `127.0.0.1` explicitly.
- Baileys reaches the WhatsApp Web servers from a plain workstation and produces a usable pairing QR code without any Meta account — the zero-cost demo path is real, not theoretical.
- The Supabase migrations reference `auth.users`, `auth.uid()`, `auth.jwt()`, and the `authenticated` role. A shim that recreates those objects makes the *same* migration files run on plain PostgreSQL.
- `docker compose` healthchecks for Celery Beat must inspect `/proc/1/cmdline` because a beat container exposes no HTTP port.

### Problems and Limitations
- Docker, PostgreSQL, Redis, and the Meta Cloud API are unavailable on this workstation, so the container images, the Caddy TLS handshake, and the migration runner against a live database were not executed end-to-end. The compose definition, Dockerfiles, Caddyfile, and operational scripts are covered by static assertions, and the migration runner by an in-memory fake engine (ordering, idempotency, checksum drift, shim installation).
- The bridge was verified up to the pairing QR and the forwarded payload shape; it was not paired with a real phone in this environment, so the final WhatsApp delivery through WhatsApp Web remains untested end-to-end.
- The bridge depends on an unofficial WhatsApp Web client and can break when WhatsApp changes its protocol; the Cloud API path is the supported production route.
- `NEXT_PUBLIC_API_BASE_URL` is inlined at build time, so changing the public hostname requires a frontend rebuild (`docker compose build frontend`).

### Follow-up
- Provision the free-tier accounts (Oracle Always Free VM, optional Supabase, optional Meta Business) and run `./deploy/bootstrap.sh` to validate the compose stack and the migration runner against a real PostgreSQL instance.
- Pair a real phone with the bridge and run the full demo script from `docs/deployment/DEMO_GUIDE.md` once, to confirm the WhatsApp Web delivery path end-to-end.
- Replace the WhatsApp Web bridge with the Meta Cloud API before inviting real customers; keep `WHATSAPP_TEMPLATE_*` configured so replies after the 24-hour window still go out.

---

## Milestone: Phase 12 — Booth Demo Readiness, Human-Friendly UX, and Public Deployment (Tahap 4)

Status: Completed

### Implemented
- Tasks 1–3 (`modules/messaging/domain/customer_formatter.py`): Customer-facing Indonesian message formatter that removes internal `SKU` codes, `ORD-TASK-` quotation reference prefixes, and prompt-goal leaks; produces natural product-option clarifications, Rupiah quotations, sales-order confirmations, manager-approval acknowledgments, and warm onboarding prompts for unknown/conflicted numbers.
- Tasks 4–5 (`frontend/src/`): Human-friendly Indonesian dashboard UX across login, overview, orders, order detail (with collapsible `"Detail Teknis"` toggle for SKUs/UUIDs/task codes), conversations, exceptions, approvals, customers, and products, backed by semantic HeroUI `StatusBadge` icons/labels and cleaned avatar initials (`BS`).
- Task 6 (`modules/dashboard/`, `frontend/src/components/DemoBoothModal.tsx`): Demo Booth simulator modal with 4 preset scenarios (`Order Lancar`, `Produk Ambigu`, `Stok Sebagian`, `Konfirmasi Setuju`), safe `demo/reset` endpoint (403-guarded in `production`), and live System Status bar.
- Tasks 7–8 (`pyproject.toml`, `.vercelignore`, `apps/api/main.py`, `shared/database/session.py`, `scripts/seed_demo.py`, `render.yaml`, `frontend/vercel.json`): Zero-credit-card live deployment of **both** FastAPI Backend (`https://orderdesk-api-tau.vercel.app`) and Next.js + HeroUI Frontend (`https://orderdesk-web.vercel.app`) on Vercel Hobby Free backed by shared **Neon Postgres Free** (`orderdesk-db`) with all 6 `supabase/migrations/*.sql` schemas + compatibility shim applied, `postgres://`/`postgresql://` -> `postgresql+psycopg://` driver normalization, `auth.users` FK shim seeding, and serverless cold-start auto-seed guard. Render Free (`render.yaml`) and Oracle Always Free profiles remain ready as documented alternatives.
- Tasks 9–10 (`docs/deployment/DEMO_GUIDE.md`, `docs/deployment/FREE_DEPLOYMENT.md`): Updated presenter guide & free deployment docs; verified live E2E public flow on `https://orderdesk-web.vercel.app` (Owner login, `Reset Data Demo`, `Order Lancar` IDR quotation, `Konfirmasi Setuju` -> Sales Order `ORD-187F79C3`, `/conversations` polling, `/orders` & `/orders/[id]`) with zero 4xx/5xx/CORS errors.

### Technical Decisions
- **Vercel Hobby + Neon Postgres Free over SQLite `/tmp` on serverless.** Initial deployment with `sqlite:////tmp/orderdesk_demo.db` revealed split state across concurrent Vercel Fluid Compute instances (`Order Lancar` landed on instance A while `"Setuju"` and detail fetches hit instance B and returned 404). Provisioning Neon Postgres Free (`orderdesk-db` in `iad1` alongside Vercel Functions) and running `scripts.migrate` resolved split state immediately with zero credit card required.
- **`_normalize_database_url` in `shared/database/session.py`.** Neon injects `postgresql://...` URLs which SQLAlchemy defaults to `psycopg2`, whereas `pyproject.toml` ships `psycopg[binary]` (v3). Normalizing `postgres://` and `postgresql://` to `postgresql+psycopg://` makes standard Postgres env vars work unchanged.
- **Deterministic UUIDv5 for demo users & `auth.users` FK alignment.** `scripts/seed_demo.py` assigns `uuid5(NAMESPACE_DNS, f"orderdesk-demo:{email}")` and inserts/matches `auth.users` on PostgreSQL so `public.users.id -> auth.users(id)` FK passes cleanly under the migration compatibility shim and JWT tokens survive restarts.
- **Customer-safe quotation reference stripping.** `_human_quotation_ref` strips `ORD-TASK-` before rendering `(Ref. Penawaran: ...)` in WhatsApp messages while keeping database identifiers untouched internally.

### Discoveries
- Naive vs UTC-aware `datetime` comparison in `scripts/seed_demo.py` raised `TypeError` when re-seeding SQLite `inventory_records`; normalized to UTC-aware before checking staleness.
- Vercel CLI enforces Hobby team commit-author seat checks (`TEAM_ACCESS_REQUIRED`) once Marketplace integrations (`neon`) are attached; aligning local repo `git config user.email` (with user approval) unblocked clean production builds.
- Latency from Jakarta to `iad1` made local remote seeding slow over hundreds of sequential `db.flush()` calls, whereas `_bootstrap_demo_database` running in-region (`iad1` -> `iad1`) seeded Neon Postgres cleanly on first readiness check.

### Problems and Limitations
- Supabase project `jznbhhajjsdprkgtyuih` experienced connection timeouts via `supabase_mcp` after waking from hibernation and lacked a populated `.env` DB password, so the live public demo uses Neon Postgres (`orderdesk-db`) with the identical `supabase/migrations/*.sql` schema.
- Live demo runs with `AI_PROVIDER=mock` and `WHATSAPP_MODE=mock` (plus the interactive Demo Booth modal) for predictable booth reliability; real WhatsApp Web pairing or Meta Cloud API + NVIDIA NIM still require setting those credentials at runtime.
- `NEXT_PUBLIC_API_BASE_URL` is baked into the Next.js build at deploy time, so changing the backend hostname requires redeploying `orderdesk-web`.

### Follow-up
- Optional next phase (`Phase 13` / UI polish): run `unslop` UI review & visual refinement pass on the dashboard pages as requested after Phase 12.
- Push local `main` commits to `origin/main` when requested by the user.

---

## Milestone: Phase 13 — Live Real WhatsApp Demo Readiness

Status: In Progress (Tasks 1–6 completed; Task 7 verified except the physical-phone step)

### Implemented
- Task 1 (`65eb994`): WhatsApp Web bridge endpoints (`POST /send`, `GET /media/:id`, `POST /relink`, QR endpoints) secured with `X-Bridge-Secret` (timing-safe compare, fail-open only when no secret is configured for local dev); `WhatsAppWebBridgeGateway` sends the header; echo/LID loop guards.
- Task 2 (`b99d711`): runtime WhatsApp config stored in `automation_policies` (`whatsapp_runtime_config`, non-production only) plus RBAC-guarded `GET/PUT /api/v1/dashboard/whatsapp-live` and relink endpoints reporting real bridge reachability, connected phone, `wa.me` link, and QR data URL.
- Task 3 (`da03c2b`): visitor self-onboarding — unknown WhatsApp numbers are warmly asked for their store name and auto-registered on reply; one-click quick-register & process-order from `/conversations`.
- Task 4 (`2f1bab5`): "WhatsApp Langsung" panel in Settings and the Demo Booth modal showing live connection status, presenter pairing QR, and the visitor `wa.me` link/instructions.
- Task 5 (`ebeac59`): one-command launchers `scripts/whatsapp_live.ps1` / `.sh` (bridge + free Cloudflare Quick Tunnel + auto-configure pushing the tunnel URL and a fresh secret into the public Vercel backend).
- Task 6: automated tests for bridge auth, live-status endpoints, and visitor onboarding (backend suite grew 172 → 186 tests).
- Task 7 verification (16 Dec 2026, this session): backend `ruff`/`mypy` clean (208 files) and `pytest` **186 passed**; frontend `test` (7) / `typecheck` / `lint` / `build` clean; bridge unit tests 7 passed plus a local secret-enabled smoke test (`/health` = `awaiting_pairing` with QR, `/send` 401 without secret and 503 with secret while unpaired, `/qr.png` 401 → 200 PNG). Live checks against Vercel + Neon: `/health/ready` OK, Owner login OK, `whatsapp-live` returns 401 without auth and an honest `offline / Connection refused` status with auth, and the dashboard Settings page renders with zero console errors.

### Technical Decisions
- **Customer deletion is guarded, not cascading** (post-Phase-13 booth feedback): `DELETE /api/v1/customers/{id}` (Owner/Manager) permanently deletes only customers with zero transactional references (order tasks/drafts/quotations/sales orders, all FK `RESTRICT`); otherwise it returns `409 CUSTOMER_HAS_HISTORY` with counts and tells the operator to deactivate via Edit. Deletion recomputes the shared-number `whatsapp_conflict` flag for remaining rows and writes a `customer.deleted` audit entry. Dashboard exposes it as a per-row **Hapus** button with a confirmation dialog (`d9290ae`, deployed to Vercel and browser-verified). Follow-up same day: the presenter’s own auto-registered test account (with a leftover clarification draft) could not be removed, so a **demo-only force delete** (`?force=true`, hard-blocked when `APP_ENV=production`) now deletes the customer’s whole transactional tree in FK-safe order (audit rows detached, not deleted) behind a second explicit confirmation dialog; verified end-to-end against the live account (`b76cd18`, `7b883c9`).
- **Runtime bridge config lives in `automation_policies`** so a booth presenter can point the serverless backend at a fresh tunnel URL without redeploying; production hard-blocks runtime overrides.
- **Mask, don't delete, the bridge secret in settings APIs.** Verification on the live site found the raw `bridge_secret` rendered in the Automation Policies table. `_to_policy_out` now masks it as `***` (`mask_whatsapp_runtime_policy_value`), `AutomationPolicyService.upsert_policy` restores the stored secret when a masked value is saved back (`restore_masked_bridge_secret`), and `resolve_whatsapp_settings` ignores a literal `***`. The fix was deployed to the live Vercel backend via CLI and re-verified (`bridge_secret: "***"`, `has_bridge_secret: true` preserved). Regression test: `test_whatsapp_runtime_bridge_secret_is_masked_and_preserved`.
- **A new bridge secret per demo session** is generated by `whatsapp_live.ps1 -AutoConfigure`, which also neutralises the previously exposed live secret.

### Discoveries
- Vercel serverless functions cannot reach `http://localhost:8787` — before `-AutoConfigure` runs, `whatsapp-live` correctly reports `offline / Connection refused` with the localhost placeholder URL. This is expected behaviour, now documented in `DEMO_GUIDE.md` §0.4.
- **Booth dry-run failure (16 Dec 2026, presenter laptop):** the presenter ran the launcher and typed only the bridge secret into Settings, leaving `bridge_url=http://localhost:8787` — hence the raw `[Errno 111] Connection refused`. Worse, three consecutive Cloudflare Quick Tunnels from this network registered exactly one `connIndex=0` connection and their `*.trycloudflare.com` hostnames stayed **NXDOMAIN** (verified via DNS-over-HTTPS), so no public URL ever existed. Fixes shipped and deployed same-day (`31dd2fc`): `friendly_bridge_error` maps localhost/DNS failures to actionable Indonesian messages, the Settings panel warns when the URL is still localhost, and `whatsapp_live.ps1` now health-polls the tunnel before registering it and automatically falls back to a free Serveo SSH tunnel (verified end-to-end: backend reports `bridge_reachable=true`, `awaiting_pairing`, QR fetched through the backend). PowerShell 5.1 also requires the `.ps1` to stay pure ASCII (UTF-8 em-dashes corrupted parsing).
- The bridge connect sequence against real WhatsApp Web works from a plain workstation (Baileys `connected to WA`, `qr_ready` emitted within seconds), so the remaining pairing step is purely the physical QR scan.
- **Random-chat gate (16 Dec 2026 live dry-run #2):** with a real phone paired, a single random word ("Pantek") from an unknown number produced an onboarding auto-reply and a clarification draft, because the mock interpreter's fallback turns any short phrase (≤5 words) into a product-like unclear item. `MessageIntakeService` now gates brand-new conversations with `_looks_like_order_intent` (quantity+unit, order verbs incl. stock/price, or a strict store-registration pattern): casual/personal chatter with no active task gets **no reply and no draft**, and unsupported media / failed voice-note replies are likewise suppressed without an active task. Continuation messages on active tasks bypass the gate by design. Regression test: `test_random_chat_without_order_intent_gets_no_reply_or_draft`. Residual risk note: an active-task hijack is still possible if the same number is mid-order, and `WHATSAPP_DEMO_ALLOWED_NUMBERS` remains the hard boundary for pairing a personal number.
- **Baileys 7 LID addressing:** replies built as `<number>@s.whatsapp.net` failed delivery (HTTP 502) for `@lid`-addressed peers; the bridge now replies to the exact JID the peer messaged from (fallback: constructed PN JID), logs `send_failed` events, and the Python error normalizer preserves the real Baileys error text instead of collapsing string bridge errors to a bare HTTP status (`fcea84c`).
- PowerShell mangles inline JSON passed to `curl.exe` (quotes stripped → bridge 400 `SyntaxError`, a false alarm); smoke tests must use `--data-binary @file`.
- Reading UTF-8 markdown with PowerShell `Get-Content`/`Set-Content` without `-Encoding utf8` corrupts em-dashes/arrows (mojibake + BOM) — use the edit tool for docs.

### Problems and Limitations
- The final acceptance step — scan QR with the presenter's phone, send a real WhatsApp order from a second phone, receive the quotation over WhatsApp, reply `Setuju`, and see the Sales Order — was **not** executed in this session because it requires physical phones. Everything up to the pairing QR and on the server side is verified.
- The live `bridge_secret` had been visible to anyone logged in with the public demo Owner account before the masking fix; it is mitigated by per-session rotation in the launcher script, and the tunnel URL itself must be treated as sensitive because the bridge `/pairing` page embeds the QR publicly within that URL.
- `cloudflared` may not be installed on the presenter laptop; `whatsapp_live.ps1` degrades with a clear message, and the `.sh`/Meta Cloud API paths remain as alternatives.

### Follow-up
- Presenter: run `.\scripts\whatsapp_live.ps1 -AutoConfigure`, scan the QR, run the 4-step real-phone check in `DEMO_GUIDE.md` §0.5, then mark Phase 13 Task 7 complete and flip this milestone to Completed.
- Push local `main` (Phase 12–14 commits) to `origin/main` when requested by the user.

---

## Milestone: Phase 14 — Dashboard UI/UX Polish (`unslop`)

Status: Completed

### Implemented
- All 12 dashboard locations went through the 9-pass `unslop` methodology (Spacing → Color → Icons → Copy → Type → Layout → Details → Visuals → Motion), each pass finishing everywhere before the next starts:
  - Pages: `/` (Overview), `/login`, `/activity`, `/approvals`, `/conversations`, `/customers`, `/exceptions`, `/orders`, `/orders/[id]`, `/products`, `/quotations/[id]/print`, `/settings`
  - Components: `AppShell`, `PageStates`, `StatusBadge`, `ConfirmDialog`, `DemoBoothModal`, `WhatsAppLivePanel`
- Copy fully Indonesian (no English leakage): login "Masuk ke Dashboard", navigation "Ringkasan/Pesanan Masuk/Percakapan WA/Persetujuan/Perlu Perhatian/Pelanggan/Produk/Riwayat Aktivitas/Pengaturan", table headers, modal labels, button text, empty states, error messages
- Chrome neutralised: single accent color, no gradients/glows/neon borders, quiet borders (6–10% opacity), neutral surfaces
- Icons: single lucide set, uniform 16/18px with 1.5 stroke, no per-icon colors
- Copy: sentence case, no exclamation marks, no "AI-powered" hype, headlines name the context
- Type: font-semibold (500) max, tabular-nums for figures, no 700–900 headings, no gradient text
- Layout: sidebar 240–280px, fluid content, single primary action per page, app proportions preserved
- Details: nested radius (controls 8–10, cards 12–16, panels 14–20), quiet counts/meta, no pills/glows
- Visuals: no decorative filler (blobs, orbs, holographic brains), moments from product itself (quotation as receipt, order items as line items)
- Motion: no looping animations, no `transition-all`, no `hover:scale` on cards, quick hover/press feedback

### Technical Decisions
- **Direction derived from product, not trend:** Character `calm, exact, a little warm`; world = B2B distributor cashier desk (receipt paper, stamp, ledger); signature = live status dot next to active WhatsApp number.
- **`formatHumanStatus` in `frontend/src/lib/format.ts`** maps internal enums (e.g. `waiting_for_customer` → "Menunggu Pelanggan") so internal enums never leak to the surface.
- **Vercel Hobby + Neon Postgres** deployment retained; all 12 pages verified live on `https://orderdesk-web.vercel.app` with 0 console errors and 0 failed requests.

### Discoveries
- PowerShell 5.1 mangles inline JSON passed to `curl.exe` (quotes stripped → bridge 400 `SyntaxError`); smoke tests must use `--data-binary @file`.
- Reading UTF-8 markdown with PowerShell `Get-Content`/`Set-Content` without `-Encoding utf8` corrupts em-dashes/arrows — use the edit tool for docs.
- `react/no-unescaped-entities` ESLint rule requires `&quot;` instead of raw `"` in JSX text — fixed in quotation print page.

### Problems and Limitations
- None for Phase 14. Phase 13 still awaits physical-phone QR scan for real-phone WhatsApp verification.

### Follow-up
- Push local `main` (Phase 12–14 commits) to `origin/main` when requested by the user.

---

## Milestone: Phase 15 — Dashboard UI/UX Polish (`unslop`)

Status: Completed

### Implemented
- All 12 dashboard locations redesigned with `unslop` methodology (9 passes: Spacing → Color → Icons → Copy → Type → Layout → Details → Visuals → Motion), each pass finishing everywhere before the next starts:
  - Pages: `/` (Overview), `/login`, `/activity`, `/approvals`, `/conversations`, `/customers`, `/exceptions`, `/orders`, `/orders/[id]`, `/products`, `/quotations/[id]/print`, `/settings`
  - Components: `AppShell`, `PageStates`, `StatusBadge`, `ConfirmDialog`, `DemoBoothModal`, `WhatsAppLivePanel`
- Design system foundation (`tailwind.config.ts`): Libadwaita color palette with hijau toko `#2E7D32` accent (10%), neutral ramp `#FAFAFA`/`#FFFFFF`/`#E5E5E5` (60%), secondary neutrals `#F8FAFC` (30%); 4px grid spacing; border radius 8px/12px/16px; typography with `Inter` system font
- Copy fully Indonesian: login "Masuk ke Dashboard", navigation "Ringkasan/Pesanan Masuk/Percakapan WA/Persetujuan/Perlu Perhatian/Pelanggan/Produk/Riwayat Aktivitas/Pengaturan", table headers, modal labels, button text, empty states, error messages
- Chrome neutralised: single accent color (`#2E7D32`), no gradients/glows/neon borders, quiet borders (6–10% opacity), neutral surfaces
- Icons: single lucide set, uniform size/stroke, no per-icon colors
- Status badges: subtle badges with colored text on very light background (e.g. `#388E3C` on `#E8F5E9` for success, `#F57C00` on `#FFF3E0` for warning, `#D32F2F` on `#FFEBEE` for danger)
- Type: font-semibold (500) max, tabular-nums for figures, sentence case, no gradient text
- Layout: sidebar 240–280px, fluid content, single primary action per page, app proportions preserved
- Motion: no looping animations, no `transition-all`, no `hover:scale` on cards, quick hover/press feedback

### Technical Decisions
- **Direction derived from product, not trend:** Character `calm, exact, a little warm`; world = B2B distributor cashier desk (receipt paper, stamp, ledger); signature = live status dot next to active WhatsApp number.
- **Color palette:** Hijau toko `#2E7D32` as primary accent; semantic colors for status (success `#4CAF50`, warning `#F57C00`, danger `#D32F2F`)
- **`formatHumanStatus` in `frontend/src/lib/format.ts`** maps internal enums (e.g. `waiting_for_customer` → "Menunggu Pelanggan") so internal enums never leak to the surface.
- **Vercel Hobby + Neon Postgres** deployment retained; all 12 pages verified live on `https://orderdesk-web.vercel.app` with 0 console errors and 0 failed requests.

### Discoveries
- PowerShell 5.1 mangles inline JSON passed to `curl.exe` (quotes stripped → bridge 400 `SyntaxError`); smoke tests must use `--data-binary @file`.
- Reading UTF-8 markdown with PowerShell `Get-Content`/`Set-Content` without `-Encoding utf8` corrupts em-dashes/arrows — use the edit tool for docs.
- `react/no-unescaped-entities` ESLint rule requires `&quot;` instead of raw `"` in JSX text — fixed in quotation print page.

### Problems and Limitations
- None for Phase 15. Phase 13 still awaits physical-phone QR scan for real-phone WhatsApp verification.

### Follow-up
- Push local `main` (Phase 12–15 commits) to `origin/main` when requested by the user.

---

## Milestone: Phase 15b — Unslop & Accessibility

Status: Completed

### Implemented
- Design tokens di `globals.css` (radius sm/md/lg 8/12/16px, palet netral + hijau toko `#2E7D32`, warna status, focus ring) + `borderRadius` di `tailwind.config.ts`.
- `StatusBadge` non-pill (span 8px radius, specialist success/warning/danger/muted) menggantikan HeroUI `Chip`; `TimelineList`, `ChatBubble`, `WhatsAppLivePanel` juga bebas pill.
- Aksesibilitas: skip link di `AppShell` (`#main-content`), kelas `focus-ring` pada kontrol interaktif, label form `field-label`, `role` alert/status/region pada PageStates.
- Bahasa Indonesia penuh di permukaan yang tersisa: `formatRelativeTime` ("baru saja", "menit lalu", "jam lalu", "hari lalu"), TimelineList, ChatBubble delivery labels.
- Perbaikan build lama: parsing JSX di `conversations`, `orders/[id]`, `settings`, `products`; `onPress` pada `<button>` polos dihapus/diganti `onClick` memakai parser TypeScript (bukan regex).
- Fitur yang hilang saat rewrite awal dikembalikan: modal produk + impor CSV + alias & konversi satuan + uji kata kunci (`/products`), tombol Edit pelanggan + pesan aksi (`/customers`), panel WhatsApp Langsung + modal Buat Pengguna dengan sandi sementara (`/settings`).
- Verifikasi penuh hijau: lint 0 warning, typecheck bersih, test 7 passed, build 12 halaman OK; deploy produksi berhasil ke `https://orderdesk-web.vercel.app`.

### Technical Decisions
- Mobbin MCP tidak dipakai: butuh langganan Pro/Team berbayar + OAuth browser. Redesign manual mengikuti prinsip libadwaita yang sudah ditetapkan di Phase 15 (tanpa pill/gradien/glow, satu aksen, sentence case).
- Penghapusan `onPress` dari `<button>` polos dilakukan dengan AST (TypeScript compiler API) agar handler multi-line dengan kurung kurawal bersarang tidak rusak — regex terbukti merusak JSX.
- Modal dibuat sebagai div `fixed inset-0` + `role=dialog` mengikuti pola yang sama di semua halaman, konsisten dan tidak bergantung pada HeroUI Modal.

### Discoveries
- Skrip berbasis regex untuk menghapus atribut JSX merusak file (handler multi-line, kurung tak berpasangan). Selalu pakai parser untuk edit struktural massal.
- Penyebab `TEAM_ACCESS_REQUIRED` di Vercel CLI adalah email author commit, bukan kepemilikan project: samakan `git user.email` dengan akun Vercel, amend author, lalu deploy berhasil.

### Problems and Limitations
- Verifikasi browser untuk semua 12 halaman pada URL live baru sebatas smoke-check HTTP 200 di lima route utama; pemeriksaan interaksi visual per halaman tidak dilakukan di sesi ini.
- Phase 13 tetap menunggu scan QR dengan HP fisik untuk verifikasi WhatsApp nyata end-to-end.

### Follow-up
- Push local `main` (Phase 12–15b commits) to `origin/main` when requested by the user.
- Opsional: jalankan `vercel git connect` agar push ke GitHub otomatis ter-deploy.

---

## Milestone: Phase 16 — Self-Registration Owner + WhatsApp Self-Setup

Status: Completed

### Implemented
- `POST /api/v1/auth/register`: pemilik bisnis mendaftar sendiri (role owner dipaksa server), langsung menerima sesi login. Dibatasi di luar `production` (konsisten dengan larangan demo-auth di production); production tetap lewat provisioning admin.
- Halaman `/register` + tautan dari `/login`; setelah daftar diarahkan ke Pengaturan untuk setup WhatsApp.
- Kredensial Meta Cloud API bisa diisi dari panel WhatsApp Settings (token, phone_number_id, app_secret, verify token), tersimpan di policy `whatsapp_runtime_config`, ter-mask (`***`) di semua API settings, dan dipakai gateway lewat `resolve_whatsapp_settings` — tanpa script dan tanpa redeploy env.
- Status live Cloud API: `cloud_configured`, `has_access_token`, `has_app_secret`, `phone_number_id` terekspos aman (secret tidak pernah dikembalikan).

### Technical Decisions
- Jalur WhatsApp mandiri = Meta Cloud API resmi. Bridge QR tetap jalur demo karena Vercel serverless tidak bisa menjalankan proses bridge; tunnel/script hanya untuk booth demo.
- Gateway demo menyimpan hash password akun hasil register di `auth.users.raw_user_meta_data` (kolom shim yang sudah ada). Tanpa ini, login setelah cold start serverless gagal karena registry in-memory hilang, dan insert `public.users` melanggar FK `users_id_fkey` ke `auth.users`.
- Multi-tenancy penuh (isolasi data per owner) belum dikerjakan: akun owner baru saat ini berbagi data toko yang sama seperti akun demo. Dicatat sebagai follow-up, bukan dikerjakan diam-diam setengah jalan.

### Discoveries
- 3 test backend sudah gagal sebelum fase ini (terverifikasi di worktree baseline `origin/main`): `test_unknown_customer_and_non_order_replies_are_warm_and_friendly`, `test_operator_takeover_pauses_ai_and_dashboard_summary`, `test_failed_transcription_is_recorded_and_customer_is_asked_to_repeat`. Semuanya terkait perilaku tidak membalas pesan santai/gagal transkripsi — perlu keputusan produk terpisah, bukan regresi Phase 16.
- PowerShell memotong JSON inline untuk `curl.exe`; smoke test API live harus memakai `--data-binary @file`.

### Problems and Limitations
- Akun smoke `smoke.phase16@example.com` yang dibuat saat uji pertama masih ada di DB demo tanpa hash tersimpan (metadata ditulis mulai deploy perbaikan); akun uji kedua `smoke2.phase16@example.com` berfungsi penuh.
- Setup Cloud API tetap butuh langkah sekali di Meta (buat aplikasi, daftar nomor, verifikasi webhook) — itu syarat platform Meta, tidak bisa dihindari dari sisi OrderDesk.

### Follow-up
- Perbaiki 3 test gagal lama (keputusan produk: apakah pesan santai dari pelanggan terdaftar harus dibalas).
- Multi-tenancy per owner bila jumlah pemilik bisnis nyata bertambah.
- Push sudah dilakukan setelah author commit ditulis ulang ke noreply GitHub (GH007); deploy CLI berikutnya butuh author gmail atau `vercel git connect`.

---

## Milestone: Phase 17 — Multi-tenancy + WhatsApp Self-Setup

Status: Completed (18 Dec 2026)

### Implemented
- Modul `modules/tenants`: tabel `tenants` + `tenant_whatsapp_configs`, resolusi tenant per user (milik user, fallback tenant default), `tenant_id_filter()` untuk scoping query, upsert config WA per tenant.
- Kolom `tenant_id` (nullable FK) di 10 tabel top-level (customers, products, order_tasks, quotations, sales_orders, approvals, conversations, messages, audit_logs, price_lists); tabel anak mewarisi via parent. Backfill baris legacy ke tenant default.
- `AuthenticatedUser.tenant_id/tenant_name` diisi di `get_current_user` dan respons login/register; `POST /auth/register` membuat tenant baru dari `tenant_name`.
- Scoping API di products, customers, orders, quotations, conversations, approvals, dashboard, audit — list & detail (lintas tenant = 404).
- Konfigurasi WhatsApp per tenant mendahului policy global; webhook di-route ke tenant via `phone_number_id` dengan verify token per tenant.
- Frontend: field nama toko di `/register`, "Toko Anda" di Pengaturan, kartu onboarding WA saat mode mock.
- Migrasi live Neon terpasang + backfill terverifikasi; backend & frontend ter-deploy Vercel; smoke test live 2 owner lulus (tenant terpisah, SKU sama boleh, list terisolasi, config WA tidak bocor).

### Technical Decisions
- Scoping di lapisan aplikasi (filter query eksplisit), bukan RLS per-tenant — lebih sederhana, dapat diuji tanpa DB Postgres; RLS per-tenant jadi follow-up.
- `tenant_id` nullable: `NULL` = data legacy, hanya tenant default yang melihatnya; owner baru hanya melihat baris dengan `tenant_id` = tenantnya.
- Keunikan SKU/kode pelanggan/thread percakapan berubah menjadi per-tenant (unique index `(tenant_id, kolom)`), constraint global lama di-drop.
- DDL migrasi ditulis statis (bukan plpgsql `FOREACH/format('%I')`) agar file yang sama jalan di psycopg dan psql.

### Discoveries
- psycopg menolak `%I`/`%s` di dalam SQL (dianggap placeholder) meski tanpa parameter — migrasi dengan `format()` dinamis gagal saat apply live. DDL statis 30 statement solves both paths.
- `APP_ENV` di Vercel production bernilai `demo` (bukan `production`), jadi register mandiri tetap aktif di deploy live — konsisten dengan `AUTH_MODE=local_demo`.
- Test keamanan migrasi memindai frasa "for all" termasuk di komentar SQL — tulis komentar migrasi tanpa frasa itu.
- `vercel env pull` tanpa flag menarik environment `development` (hanya `VERCEL_OIDC_TOKEN`); wajib `--environment=production`.

### Problems and Limitations
- Isolasi masih di lapisan aplikasi: bug filter di satu query bisa membocorkan lintas tenant; RLS per-tenant belum ada.
- Webhook dengan `phone_number_id` yang tidak terdaftar jatuh ke tenant default (perilaku lama dipertahankan).
- 3 test gagal lama tetap ada (bukan regresi fase ini).

### Follow-up
- Phase 18: Meta Embedded Signup (OAuth) agar koneksi WhatsApp cukup beberapa klik tanpa salin-tempel kredensial.
- RLS per-tenant sebagai hardening kedua.
- User yang dibuat admin (staff/manager) belum bisa ditugaskan ke tenant tertentu — mereka fallback ke tenant default. Butuh kolom `users.tenant_id` + pilihan tenant saat provisioning sebelum multi-owner sungguhan.

---

## Milestone: Phase 17b — Isolasi Settings per Tenant

Status: Completed (18 Dec 2026)

### Implemented
- `users.tenant_id` dan `automation_policies.tenant_id` (migrasi 20261218140000): backfill owner -> tenantnya, sisanya -> tenant default; policy key unik per tenant.
- Resolusi tenant: `users.tenant_id` -> tenant milik user -> default. Register mengaitkan akun owner ke tenantnya; provisioning admin assign tenant pembuat.
- Users API per tenant: list ter-scope, create masuk tenant pembuat, role-change/sync lintas tenant 404.
- `resolve_whatsapp_settings`: tenant non-default tanpa config = mock bersih (tanpa url/secret instance); fallback policy global hanya tenant default/anonymous.
- Gateway outbound tenant-aware (auth opsional di dependency); simulate/reset demo booth di-scope tenant.

### Technical Decisions
- Tenant non-default tanpa config WhatsApp sengaja "dibekukan" ke mock, bukan env instance — mencegah tenant meminjam bridge demo dan membocorkan url/secret instance.
- `get_whatsapp_gateway` tetap bisa dipanggil anonim (webhook Meta) lewat auth best-effort; gagal auth = anonymous, bukan 401.

### Discoveries
- Data inti (produk/pelanggan/pesanan) sudah terisolasi sejak Phase 17; kebocoran yang dilaporkan user seluruhnya berasal dari halaman Settings (users global, policies global, fallback WA global).
- Bridge demo stuck "starting" tanpa QR karena creds.json lama (16 Des) dibaug resume; solusi: hapus folder `apps/whatsapp-bridge/session` lalu jalankan ulang `scripts/whatsapp_live.ps1 -AutoConfigure`.

### Problems and Limitations
- Email tetap unik global (belum per-tenant); dua toko tidak bisa punya akun dengan email sama.
- User yang dibuat admin selalu masuk tenant pembuatnya; belum ada pemilihan tenant eksplisit saat provisioning.

### Follow-up
- Phase 18: Meta Embedded Signup; RLS per-tenant; pemilihan tenant saat provisioning user.

---

## Milestone: Phase 18 — Kemampuan AI Agent (Gate Intent + Siklus Pengiriman + Qwen via NIM)

Status: Completed (18 Dec 2026)

### Implemented
- Intent baru `delivery_inquiry` / `delivery_confirmed` di schemas + prompt + mock provider.
- Gate intent di intake percakapan baru: pre-filter regex -> klasifikasi AI; non_order / confidence < 0.5 = diam total; inquiry = panduan katalog tetap; confirm/cancel tanpa penawaran aktif = informasi; hanya intent pesanan masuk pipeline draft.
- Guard grup/broadcast/channel di backend (bridge sudah filter di hulu).
- Siklus pasca-pesanan: status pengiriman faktual (formatter deterministic) + konfirmasi terima barang (SO status `delivered`, percakapan ditutup, audit `order.delivery_confirmed`).
- Provider `openai_compatible` generik; production memakai NVIDIA NIM `qwen/qwen4-35b-a3b` (keputusan user; Neon AI Gateway ditolak plan-nya).

### Technical Decisions
- Chat santai/tidak jelas DIDIAMKAN (keputusan produk user 18 Des 2026) — menggantikan perilaku lama "balas sopan" untuk non_order; ini sekaligus menyelesaikan 3 test yang dulu gagal.
- `chat_template_kwargs.enable_thinking=false` untuk model Qwen/Nemotron: hemat token & latensi untuk klasifikasi JSON terstruktur ( diverifikasi: 36 -> 2 completion tokens).
- Balasan inquiry/panduan dibuat deterministic (bukan AI) supaya tidak halusin harga/kebijakan toko.
- Percakapan dengan draft aktif tetap dibalas apa pun isinya (resume workflow) — gate hanya untuk percakapan tanpa konteks pesanan.

### Discoveries
- Production sebelumnya `AI_PROVIDER=mock` — "AI agent" live selama ini deterministik, bukan LLM.
- `vercel env rm` butuh konfirmasi `--confirm-name` (CLI baru); env add via pipe stdin bekerja non-interaktif.
- Response `content` bisa null pada reasoning model bila `max_tokens` habis di reasoning token.

### Problems and Limitations
- Status pengiriman masih manual (`created`/`delivered`); belum ada integrasi kurir/tracking nyata.
- Intent gating memakai 1 panggilan klasifikasi AI per kandidat pesan (biaya token kecil, thinking off).

### Follow-up
- Tracking pengiriman nyata (webhook kurir) bila toko butuh.
- Evaluasi kualitas jawaban Qwen 35B-A3B dengan eval harness yang ada (phase 8) pada data percakapan nyata.

## Milestone: Phase 19b — Fleksibilitas Store Q&A + Validasi Onboarding (18 Dec 2026)

Status: Completed

### Implemented
- Store Q&A grounded: daftar barang, stok, harga, dan permintaan diskon dijawab dari tabel katalog/harga/stok nyata (StoreQuestionService), bypass pemanggilan AI untuk pertanyaan toko yang jelas.
- Permintaan diskon: harga resmi + arahan ke pemilik toko, tidak pernah mengarang diskon.
- Validasi balasan pendaftaran via AI (parse_registration_reply) supaya slang/nonsense tidak menjadi nama toko.
- Produk di luar katalog langsung dijawab belum tersedia, bukan ditanya jumlah.
- Nudge satu kali untuk pengunjung baru (opsi 3) dengan whitelist nomor owner/test.

### Technical Decisions
- Jawaban store Q&A bersifat deterministik dan grounded (bukan generasi LLM) untuk mencegah halusinasi harga/stok/diskon.
- Matching produk pada pesan bebas memakai token overlap terhadap nama/SKU/alias setelah stopword Indonesia, karena search_products didesain untuk query pendek.
- Pesan dengan kata kunci toko (harga/stok/diskon/ready/tersedia/katalog/daftar barang) tanpa aksi pesan (pesan/order/beli/kirim/tambah) dijawab langsung; pesan dengan aksi pesan tetap masuk pipeline order/AI.
- Balasan onboarding gabungan tetap mendukung nama toko + pesanan; validasi AI menolak balasan tidak masuk akal sebelum fallback regex.

### Verification
- 221 test passed, ruff + mypy (212 file) bersih; backend production ter-deploy dan /health ok.
- Laporan thread +6281365572913: nama toko 'apalah' dicegah, produk 'babi panggang' tidak lagi ditanya jumlah.

---

## Milestone: Manajemen Stok Barang + Store Q&A saat Klarifikasi Aktif (18 Dec 2026)

Status: Completed

### Implemented
- API stok tenant-scoped `/api/v1/inventory`: `GET /inventory` (ringkasan seluruh katalog tenant + daftar produk dengan status stok), `GET /inventory/{product_id}`, `PUT /inventory/{product_id}` (set jumlah/opname), `POST /inventory/{product_id}/adjust` (penyesuaian +/− dengan konversi satuan).
- Status stok baru `InventoryStockStatus`: `available`, `out_of_stock`, `stale`, `unrecorded`; stok tidak diketahui tidak pernah dianggap tersedia.
- Validasi: `available` tidak boleh di bawah `reserved` (`INVENTORY_BELOW_RESERVED`); perubahan satuan ditolak saat `reserved > 0` (`INVENTORY_UNIT_LOCKED`); adjust negatif pada catatan yang belum ada ditolak (`INVENTORY_RECORD_MISSING`); audit `inventory.stock_updated` dan `inventory.stock_adjusted`; baca wajib autentikasi, tulis wajib `MANAGE_PRODUCTS` (Owner/Manager).
- Dashboard `/inventory` ("Stok Barang" di Data Toko): kartu ringkasan dapat diklik untuk filter status, pencarian + filter status, tabel stok, modal dua mode (Set Jumlah / Sesuaikan +/−), staff hanya bisa membaca.
- Store Q&A saat draft pesanan aktif: pertanyaan toko (katalog/harga/stok/diskon/kemampuan bot) dijawab grounded sebelum routing active task dan tidak mengubah draft `waiting_for_customer`.
- Pola katalog diperluas untuk variasi umum Indonesia: "berikan saya list barangnya", "produknya apa aja?", "katalognya", "jual apa aja", "mau lihat produk", "apa saja yang bisa kamu lakukan?".
- Bridge WhatsApp membersihkan `state.lastError` setelah forward webhook berhasil (sebelumnya error 401 lama menempel di `/health` walau pesan berikutnya sudah masuk).

### Technical Decisions
- Store Q&A tetap deterministik dan grounded; saat ada active task, jawaban tidak boleh memicu `handle_customer_reply` karena pertanyaan non-pesanan akan berujung `CLARIFICATION_UNRESOLVED` dan template retry generik.
- Draft pesanan yang menunggu klarifikasi dibiarkan utuh saat pelanggan menanyakan katalog/harga/stok; pesan yang memuat aksi pesan + jumlah/satuan tetap masuk workflow order.
- Ringkasan stok selalu menghitung seluruh katalog tenant agar kartu ringkasan tidak berubah mengikuti filter pencarian/status.

### Discoveries
- Root cause thread +6281365572913: draft `ORD-TASK-A84490DC` (produk ambigu "beras") berstatus `waiting_for_customer`; semua pesan berikutnya masuk `_route_to_active_task` sebelum gate Store Q&A. "barang apa aja yang ada sekarang?" dan "berikan saya list produk yang tersedia" diproses `handle_customer_reply` -> tidak ada item lengkap -> `CLARIFICATION_UNRESOLVED` -> dibalas "Mohon lengkapi detail pesanan dalam satu pesan...".
- `state.lastError` bridge tidak pernah di-reset saat forward sukses sehingga `/health` dan dashboard bisa menampilkan "OrderDesk webhook responded with HTTP 401" basi; pesan masuk terbaru tetap tersimpan.
- Secret bridge di `tenant_whatsapp_configs` tenant default cocok dengan bridge aktif (request ber-autoritas ke `/qr` lokal memakai secret tersebut mengembalikan `404 no_active_qr`, bukan 401), jadi 401 bukan lagi masalah secret aktif dan tidak perlu rotasi.
- Tunnel Serveo anonim (`ab50841...serveousercontent.com`) kedaluwarsa setelah 10 menit sehingga dashboard produksi sempat menampilkan `Bridge returned HTTP 502`; tunnel Cloudflare quick (`doubt-...trycloudflare.com`) yang sudah berjalan di proses cloudflared lokal masih sehat, sehingga `bridge_url` runtime produksi diperbarui via API dashboard dengan secret yang sama (tanpa menjalankan bridge kedua).

### Problems and Limitations
- Proses bridge Node yang sedang berjalan dimulai sebelum perubahan `client.js`, jadi pembersihan `lastError` otomatis saat forward sukses baru aktif setelah restart bridge berikutnya (tidak di-restart agar sesi WhatsApp live tidak terputus; `/health` saat ini sudah `last_error=null`).
- Tunnel anonim (Serveo 10 menit; Cloudflare quick berganti URL saat proses restart) tidak stabil untuk operasional jangka panjang; `bridge_url` produksi harus diperbarui di dashboard bila URL tunnel berubah.
- Pelanggan pada thread lama masih memiliki draft klarifikasi "beras" yang menggantung; balasan katalog baru sudah benar, tetapi draft perlu dilengkapi pelanggan atau ditutup operator.

### Follow-up
- Gunakan tunnel bernama/persisten (atau perbaiki `scripts/whatsapp_live.ps1` agar hanya AutoConfigure setelah URL quick tunnel benar-benar terverifikasi dan tidak jatuh ke Serveo anonim) untuk booth live.
- Pertimbangkan balasan klarifikasi yang menyebut unit spesifik produk agar jawaban seperti "Beras premium 5 kg, 2" bisa langsung diproses tanpa retry.
- Pastikan dashboard WhatsApp Langsung menampilkan status error yang bersih setelah restart bridge berikutnya.

### Verification
- `uv run pytest -q`: **229 passed** (18 warnings); test regresi baru di `tests/integration/test_agent_conversation_gating.py` lulus 20/20 untuk file tersebut.
- `uv run ruff check .`: bersih; `uv run mypy apps modules shared`: bersih (215 file).
- Bridge `npm test`: 9 passed.
- Frontend `npm test` (9 passed), `typecheck`, `lint`, `build`: bersih.
- Deploy backend Vercel production selesai (`/health/ready` HTTP 200); `/api/v1/dashboard/whatsapp-live?include_qr=true` melaporkan `whatsapp_mode=web_bridge`, `bridge_reachable=true`, `bridge_status=connected`, `connected=true`, `connected_phone=+6285169172562`, `last_error=null`; frontend `/inventory` HTTP 200.
