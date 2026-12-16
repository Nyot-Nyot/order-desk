# Development Progress

## Current Milestone

- **Milestone:** Phase 4: Durable Workflow
- **Status:** In Progress

### Phase 4 Task Checklist

- [x] Task 1: Create Phase 4 Supabase SQL migration (`workflow_events`, `tool_executions`, `outbox_events`, `audit_logs`, durable `order_tasks` columns) and verify via Supabase MCP
- [x] Task 2: Implement append-only Audit module (`modules/audit`) + `GET /api/v1/audit-logs`
- [x] Task 3: Implement workflow state machine and retry policy (`modules/workflows/domain/`) + unit tests
- [ ] Task 4: Implement durable `WorkflowService` (idempotent event processing, transactional outbox, timeout expiration, multi-turn resumption, `GET /api/v1/orders/{id}/timeline`) + workflow tests
- [ ] Task 5: Configure Celery + Redis worker and scheduler entrypoints (`shared/queue/`, `apps/worker/`, `apps/scheduler/`)
- [ ] Task 6: Run full test suite, Ruff lint/format, Mypy typecheck, verify Phase 4 criteria, and record reflection

## Completed Milestones

- Project Initialization & Stack Alignment (Git, GitHub `Nyot-Nyot/order-desk`, `uv`, HeroUI + Full Supabase docs)
- Phase 1: Foundation (`roles`, `users`, `customers`, `products`, `product_aliases`, Supabase Auth + RBAC)
- Phase 2: Deterministic Order Engine (`unit_conversions`, `price_lists`, `product_prices`, `inventory_records`, `order_tasks`, `order_drafts`, `order_items`)
- Phase 3: AI Interpretation (`modules/agent`, NVIDIA NIM `nvidia/nemotron-3.5-lightning-30b-a3b`, schema retry validation, `POST /api/v1/orders/interpret`, 10-case eval suite)

## Pending Milestones (from TDD Section 20)

- [ ] Phase 5: Transaction Lifecycle
- [ ] Phase 6: Messaging Integration
- [ ] Phase 7: Dashboard
- [ ] Phase 8: Evaluation and Hardening

## Known Blockers

- None
