# Phase 17: Multi-tenancy + WhatsApp Self-Setup

Sumber rencana: `C:\Users\dzaki\.opencode\plan\phase17.md`

## Keputusan implementasi
- `tenant_id` (nullable FK) ditambahkan pada tabel top-level: customers, products, order_tasks, quotations, sales_orders, approvals, conversations, messages, audit_logs, price_lists. Tabel anak (draft/items/aliases/harga/konfirmasi) mewarisi tenant lewat parent.
- Tenant default (slug `default`, milik owner demo) menampung semua data lama: baris dengan `tenant_id IS NULL` hanya terlihat oleh tenant default. Owner baru dari `/register` mendapat tenant sendiri dan hanya melihat baris miliknya.
- Konfigurasi WhatsApp per tenant di tabel baru `tenant_whatsapp_configs`; policy global lama tetap menjadi fallback untuk tenant default/alur tanpa tenant.
- Scoping dilakukan di lapisan aplikasi (filter query) — RLS per-tenant ditunda (follow-up).
- Meta Embedded Signup (OAuth penuh) = Phase 18; Phase 17 memakai form kredensial per tenant yang sudah ada sejak Phase 16.

## Task Checklist

- [x] Task 17.1: Modul tenants — tabel `tenants` + `tenant_whatsapp_configs`, kolom `tenant_id`, migrasi SQL + backfill, registry skema
- [x] Task 17.2: Tenant context — `AuthenticatedUser.tenant_id` terisi di `get_current_user`; helper resolusi tenant (milik user / default)
- [x] Task 17.3: Scoping API — products, customers, orders, conversations, approvals, dashboard, activity (list/detail/create), + test isolasi (test isolasi penuh di 17.7)
- [x] Task 17.4: Registrasi membuat tenant — `POST /auth/register` buat tenant dari `tenant_name`, respons login memuat `tenant_id`/`tenant_name`, + test
- [x] Task 17.5: WhatsApp per-tenant — resolve settings dari config tenant, status/update endpoint per tenant, webhook routing via `phone_number_id`, masking per tenant, + test
- [x] Task 17.6: Frontend — field nama toko di /register, nama tenant di Pengaturan, kartu onboarding WhatsApp bila belum terhubung
- [x] Task 17.7: Verifikasi penuh + migrasi live Neon + deploy Vercel (backend, lalu frontend) + smoke test 2 owner

## Verifikasi 17.7 (18 Dec 2026)

- `ruff` bersih, `mypy` bersih (206 files), frontend typecheck/lint/test/build bersih, `pytest` hanya menyisakan 3 kegagalan lama yang sudah gagal sebelum Phase 17 (takeover operator, transkripsi STT, formatter pelanggan tak dikenal).
- Migrasi `20261217130000_phase17_tenants.sql` terpasang di Neon live. Blok DO `FOREACH/format('%I')` awalnya ditolak psycopg (placeholder `%`), diganti DDL statis; diverifikasi ulang setelah perbaiki: tenant default ter-seed (owner = owner pertama), seluruh baris legacy ter-backfill (customers 21/21, products 100/100, order_tasks 9/9, conversations 5/5), index `uq_*_per_tenant` terbentuk.
- Deploy Vercel production: backend `orderdesk-api-tau` lalu frontend `orderdesk-web` (keduanya HTTP 200).
- Smoke test live (2 owner baru via `POST /auth/register`): tenant berbeda, SKU identik boleh ada di kedua tenant, list produk terisolasi (masing-masing 1), detail lintas tenant 404, config WhatsApp tenant A tidak bocor ke status tenant B. **Lulus.**
