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
- [ ] Task 17.5: WhatsApp per-tenant — resolve settings dari config tenant, status/update endpoint per tenant, webhook routing via `phone_number_id`, masking per tenant, + test
- [ ] Task 17.6: Frontend — field nama toko di /register, nama tenant di Pengaturan, kartu onboarding WhatsApp bila belum terhubung
- [ ] Task 17.7: Verifikasi penuh + migrasi live Neon + deploy Vercel (backend, lalu frontend) + smoke test 2 owner
