# Development Progress

## Current Milestone

- **Milestone:** Phase 11: Live Demo & Free Deployment Readiness (Tahap 3)
- **Status:** Completed
- **Analysis:** [`docs/development/PHASE11_ANALYSIS.md`](development/PHASE11_ANALYSIS.md)
- **Runbooks:** [`docs/deployment/FREE_DEPLOYMENT.md`](../deployment/FREE_DEPLOYMENT.md) · [`docs/deployment/DEMO_GUIDE.md`](../deployment/DEMO_GUIDE.md)

### Phase 9 Task Checklist (Tahap 1 — UI Polish & Operator Completeness)

- [x] Task 1: Fix HeroUI + Tailwind theme compilation (`@heroui/theme` explicit dependency & `tailwind.config.ts` content glob), define consistent HeroUI design tokens/navigation in `AppShell`, and verify rendered styles in browser
- [x] Task 2: Polish visual hierarchy, spacing, tables, cards, modals, and responsive UX across all dashboard pages (`/login`, `/`, `/orders`, `/orders/[id]`, `/conversations`, `/approvals`, `/exceptions`, `/customers`, `/products`, `/activity`, `/settings`)
- [x] Task 3: Add `human_takeover` release-to-AI endpoint (`POST /api/v1/conversations/{id}/release`) and automatic live polling/refresh controls in Conversations & Live Orders
- [x] Task 4: Add manual Order Draft creation modal (`/orders` wired to `POST /api/v1/orders/drafts`) and single-record Customer/Product create & edit endpoints and UI forms
- [x] Task 5: Upgrade Settings & Governance console (persistent `automation_policies` table + `/api/v1/settings/policies`, user/role management `/api/v1/users`, Sales Order CSV export, and printable Quotation view)
- [x] Task 6: Run frontend (`test`, `typecheck`, `lint`, `build`), backend (`ruff`, `mypy`, `pytest`), and live browser verification, then record Phase 9 reflection

### Phase 10 Task Checklist (Tahap 2 — Production Readiness & Live Operations)

- [x] Task 1: Replace no-op outbox publisher in `apps/worker/tasks/workflow_tasks.py` with real transactional outbox dispatcher routing through `WhatsAppGateway`
- [x] Task 2: Add deterministic inventory deduction/reservation on Sales Order creation and configurable external webhook/ERP `SalesOrderGateway` adapter
- [x] Task 3: Implement auth refresh-token rotation (`/api/v1/auth/refresh` + automatic frontend retry on expiry) and user provisioning sync with Supabase Auth
- [x] Task 4: Add Speech-to-Text (`STTProvider`) port/adapter for WhatsApp audio/voice notes and media metadata persistence
- [x] Task 5: Add production Dockerfiles (`api`, `worker`, `frontend`), structured request/correlation logging, and `/health/ready` DB readiness probe
- [x] Task 6: Run full backend + frontend + Supabase security advisor + live browser smoke verification, update `PROGRESS.md` & `REFLECTION.md`

### Phase 11 Task Checklist (Tahap 3 — Live Demo & Free Deployment Readiness)

- [x] Task 1: WhatsApp reliability layer — message templates, customer-service-window policy, and Meta Graph API error normalization
- [x] Task 2: WhatsApp Web bridge (zero-cost, no Meta approval) + Python gateway adapter + demo number allowlist
- [x] Task 3: PostgreSQL migration runner (`scripts/migrate.py`) and schema seeding for the deployed stack
- [x] Task 4: Complete production stack — `scheduler`, `caddy` (auto-TLS), `migrate`, and `bridge` services with healthchecks and config preflight
- [x] Task 5: Free-tier deployment runbooks, bootstrap/update/backup/restore scripts, and a complete `.env.example`
- [x] Task 6: One-command demo runner (`scripts/demo_up.sh` / `.ps1`) and presenter demo guide
- [x] Task 7: Final verification (backend + frontend + browser + bridge smoke) and `PROGRESS.md` / `REFLECTION.md` update

## Completed Milestones

- Project Initialization & Stack Alignment (Git, GitHub `Nyot-Nyot/order-desk`, `uv`, HeroUI + Full Supabase docs)
- Phase 1: Foundation (`roles`, `users`, `customers`, `products`, `product_aliases`, Supabase Auth + RBAC)
- Phase 2: Deterministic Order Engine (`unit_conversions`, `price_lists`, `product_prices`, `inventory_records`, `order_tasks`, `order_drafts`, `order_items`)
- Phase 3: AI Interpretation (`modules/agent`, NVIDIA NIM `nvidia/nemotron-3.5-lightning-30b-a3b`, schema retry validation, `POST /api/v1/orders/interpret`, 10-case eval suite)
- Phase 4: Durable Workflow (`workflow_events`, `tool_executions`, `outbox_events`, `audit_logs`, state machine, resumption, timeout, Celery tasks)
- Phase 5: Transaction Lifecycle (`quotations`, `customer_confirmations`, `approvals`, `sales_orders`, `sales_order_items`)
- Phase 6: Messaging Integration (`conversations`, `messages`, WhatsApp Cloud/Mock adapter, HMAC signature validation, webhook deduplication, operator takeover, `/dashboard/*` summary/exceptions/activity APIs)
- Phase 7: Dashboard (Next.js 15 + TypeScript + HeroUI web console under `frontend/`, FastAPI CORS, non-prod `LocalDemoAuthGateway`, `/orders/{id}/quotations` + enriched responses, Overview, Live Orders, Order Detail, 3-panel Conversations, Approval Queue, Exceptions, Customers, Products, Activity Logs, Settings)
- Phase 8: Evaluation and Hardening (100-product / 20-customer demo seeder, quantitative AI eval metrics, PRD Scenarios A–G E2E suite, failure simulation, performance & security hardening, evaluation report)
- Phase 9: UI Polish & Operator Completeness (Tahap 1) — HeroUI/Tailwind theme fix, visual polish, release-to-AI + live polling, draft/customer/product create-edit UI, settings & governance (automation policies, users, SO CSV export, printable quotation)
- Phase 10: Production Readiness & Live Operations (Tahap 2) — transactional outbox dispatcher, deterministic inventory reservation + ERP webhook gateway, auth refresh rotation + user provisioning sync, STT voice-note transcription, production Dockerfiles, structured correlation logging, `/health/ready` probe
- Phase 11: Live Demo & Free Deployment Readiness (Tahap 3) — WhatsApp templates + 24h service-window policy + Meta error normalization, zero-cost WhatsApp Web bridge, PostgreSQL migration runner with Supabase compatibility shim, complete production stack (migrate/scheduler/caddy/healthchecks) with config preflight, free-tier deployment runbook + operational scripts, one-command demo runner + presenter guide

## Pending Milestones (from TDD Section 20 & Product Completeness Roadmap)

- None — the MVP and the live-demo/free-deployment layers are complete. Remaining work is
  deployment enablement only: provision the free-tier accounts (VPS, Supabase, Meta or the
  bridge phone) and run `./deploy/bootstrap.sh`.

## Known Blockers

- Live external verification still requires environment credentials that are not available on this
  workstation: Supabase Auth/Postgres (no `supabase` CLI/MCP/psql client), Redis/Celery broker and
  Docker (not installed), WhatsApp Cloud API, and NVIDIA NIM. Tests run on SQLite with
  fake/mock adapters; the Supabase security advisor is approximated by
  `tests/unit/test_migration_security.py`, which statically asserts RLS coverage, per-operation
  policies, wrapped `auth.*` helpers, and pinned `search_path`.
- WhatsApp Cloud API onboarding (Meta Business Account, phone number, template approval) needs the
  user's own accounts and cannot be automated. Phase 11 adds a zero-cost WhatsApp Web bridge so a
  real demo remains possible without Meta approval.
- The WhatsApp Web bridge is a **demonstration transport only**: it is not an official Meta
  integration and does not satisfy Meta's Business Messaging Policy. It was verified locally
  (WhatsApp Web connection established, pairing QR rendered, inbound payload forwarded in the
  Meta Cloud API shape) but it was not paired with a real phone in this environment.
- The Docker images (`api`, `worker`, `scheduler`, `frontend`, `bridge`) and the Caddy reverse
  proxy could not be built or started on this workstation because Docker is not installed. The
  compose definition, Dockerfiles, Caddyfile, and operational scripts are covered by static
  assertions in `tests/unit/test_preflight_and_stack.py` and `tests/unit/test_deployment_runbook.py`.
- The PostgreSQL migration runner was verified against an in-memory fake engine (ordering,
  idempotency, checksum drift, shim installation) because no PostgreSQL server is reachable from
  this workstation. The first real run against a live database should be treated as a smoke test.
