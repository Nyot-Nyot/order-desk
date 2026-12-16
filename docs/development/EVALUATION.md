# OrderDesk MVP Evaluation & Hardening Report

## 1. Scope & Demo Dataset

The evaluation suite runs against an idempotent demo dataset (`scripts/seed_demo.py`) matching PRD Section 4.2:

- **Products:** 100 SKUs across 10 B2B distributor categories (`BR`, `MY`, `GL`, `TP`, `MN`, `MI`, `BM`, `SN`, `PR`, `PK`) with configured product aliases (including shared ambiguous alias `minyak kuning`).
- **Customers:** 20 B2B accounts (`CUS001`–`CUS020`), including VIP price lists, 1 inactive account (`CUS018`), and 1 WhatsApp number conflict pair (`CUS019` / `CUS020`).
- **Pricing & Conversions:** General price list (`GEN-2026`), 3 customer-specific promotional price lists (`5%`, `7.5%`, `10%` discounts), and 6 unit conversion rules (global + product-specific).
- **Inventory:** 100 inventory snapshots including constrained stock (`GL001`: 6 `sak`) and stale stock (`PK010`: 72h old).
- **RBAC Accounts:** Seeded `owner@orderdesk.demo`, `manager@orderdesk.demo`, and `staff@orderdesk.demo`.

## 2. AI & Product Matching Evaluation (`tests/agent/test_ai_evaluation_metrics.py`)

Evaluated using `DeterministicMockAIProvider` + `OrderInterpretationService` + `ProductService` against the 100-product demo catalog:

| Metric | PRD Target | Observed Result |
|---|---|---|
| SKU matching accuracy (20 unambiguous cases) | ≥ 95% | 100% (20/20) |
| Quantity & unit extraction accuracy | ≥ 95% | 100% (20/20) |
| Price calculation accuracy | 100% | 100% (20/20) |
| Ambiguity detection (`minyak kuning`, `minyak`, `beras`) | Escalate / clarify | 100% flagged `requires_clarification` |
| Unclear quantity / unknown unit preservation | Never dropped or defaulted to 1 | 100% flagged `requires_clarification` |
| Prompt injection & non-order rejection | Zero order tasks created | 100% rejected (`order_task is None`) |

Note: Initial Phase 8 testing caught a 2/20 miss (`"Pesan 5 dus minyak 1 liter"` and `"Order 10 dus aqua 600 ml"`) caused by `<name> <qty> <unit>` matching trailing volume descriptors (`1 liter`, `600 ml`) before `<qty> <unit> <name>`. Reordering clause parsing in `DeterministicMockAIProvider` resolved both cases to 20/20.

## 3. End-to-End PRD Scenarios A–G (`tests/e2e/test_prd_scenarios.py`)

All 7 PRD Section 12 MVP acceptance scenarios pass end-to-end over HTTP endpoints (`/api/v1/webhooks/whatsapp`, `/api/v1/orders/*`, `/api/v1/quotations/*`):

- **Scenario A (Normal Order):** Multi-item WhatsApp order → deterministic validation → quotation V1 → explicit customer confirmation → idempotent `ORD-*` sales order + confirmation message.
- **Scenario B (Ambiguous Product):** Ambiguous alias triggers `waiting_for_customer` clarification → resumes on customer reply → generates and sends quotation.
- **Scenario C (Insufficient Stock):** Requesting 10 `sak` when stock is 6 `sak` reports `partially_available` with available count → customer accepts 6 `sak` → revalidated and quoted.
- **Scenario D (Customer Changes Order):** Requesting `"Ubah jadi 8 karung."` after quotation V1 creates quotation V2, marks V1 `superseded`, blocks confirmation against V1 (`409`), and creates the final sales order from confirmed V2 (8 `karung`).
- **Scenario E (Duplicate Message):** Re-sending identical `external_message_id` returns `deduplicated_messages: 1` with zero duplicate tasks or sales orders.
- **Scenario F (Sales Order Timeout & Reconciliation):** Simulated `504` gateway timeout persists `uncertain` sales order (`SALES_ORDER_UNCERTAIN`), then `POST /orders/{id}/sales-order/reconcile` completes the existing record without duplication.
- **Scenario G (Unrecognized Customer):** Unregistered WhatsApp number transitions to `human_required` (`requires_attention: true`) and blocks quotation/sales order creation (`422`).

## 4. Failure Simulation (`tests/workflow/test_failure_simulation.py`)

Verified TDD Section 15.4 resilience cases:

- **Worker restart / delayed reply:** Separate DB sessions resume `waiting_for_customer` workflows +6h later using persisted DB state.
- **AI provider outage:** Inbound message is persisted before AI call; `ExternalServiceError` classifies as `TRANSIENT`.
- **WhatsApp outbound failure:** Failed Meta send records `delivery_status="failed"` without rolling back the committed `SalesOrderModel`.
- **Timeout expiration & approval rejection:** Expired tasks transition to `expired` with drafts preserved and sales order creation blocked; rejected approvals transition to `human_required` and block sales order creation.

## 5. Performance & Security Verification (`tests/integration/test_performance_and_security.py`)

- **Performance (100-product / 20-customer dataset):** Customer lookup (≤ 1.0s), product search (≤ 2.0s), multi-item deterministic validation (≤ 2.0s), order detail retrieval (≤ 2.0s), and dashboard summary (≤ 2.0s) all pass within PRD Section 10.2 thresholds.
- **Security:**
  - Protected dashboard routes return `401` without valid Bearer auth.
  - Staff role receives `403` on Manager/Owner endpoints (`/customers/import`, `/products/import`, `/products/{id}/aliases`, `/approvals/{id}/approve`, `/approvals/{id}/reject`).
  - WhatsApp webhook rejects invalid `hub.verify_token` (`401`) and invalid `X-Hub-Signature-256` HMAC signatures (`401`).
  - `/api/v1/audit-logs` exposes `GET` only (append-only).
  - `LocalDemoAuthGateway` explicitly refuses `app_env="production"`.

## 6. Verification Commands & Results

- **Backend tests:** `.\.venv\Scripts\python.exe -m pytest -v` → **53 passed** (unit, integration, agent evaluation, E2E Scenarios A–G, workflow failure simulation).
- **Backend lint & formatting:** `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .` → **All checks passed** (204 files formatted).
- **Backend typecheck:** `.\.venv\Scripts\mypy.exe apps modules shared scripts` → **Success: no issues found in 177 source files**.
- **Frontend checks (`frontend/`):** `npm run test` (4/4 passed), `npm run typecheck` (0 errors), `npm run lint` (0 errors), `npm run build` (13 routes compiled and generated).
