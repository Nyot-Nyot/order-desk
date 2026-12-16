# Development Progress

## Current Milestone

- **Milestone:** Phase 14: Dashboard UI/UX Polish (`unslop`)
- **Status:** In Progress (analysis done, direction drafted — awaiting your approval before editing)
- **Analysis:** [`docs/development/PHASE14_ANALYSIS.md`](PHASE14_ANALYSIS.md)

### Phase 14 Task Checklist (Dashboard UI/UX Polish — `unslop`)

All 12 locations go through the 9 passes in order (Spacing → Color → Icons → Copy → Type → Layout → Details → Visuals → Motion). Each pass finishes everywhere before the next pass starts.

#### Pass 1 — Spacing (4px grid, grouping, alignment)
- [ ] Task P1.1: Halaman `/` (Overview) — kartu KPI, jarak antar section, padding kartu
- [ ] Task P1.2: Halaman `/approvals` — daftar persetujuan, spacing modal, tombol aksi
- [ ] Task P1.3: Halaman `/conversations` — daftar chat, panel kanan, form balas
- [ ] Task P1.4: Halaman `/customers` — tabel pelanggan, modal detail, tombol aksi
- [ ] Task P1.5: Halaman `/exceptions` — daftar exception, card resolusi
- [ ] Task P1.6: Halaman `/login` — kartu masuk, jarak input, tombol
- [ ] Task P1.7: Halaman `/orders` — daftar pesanan, modal draft, tab filter
- [ ] Task P1.8: Halaman `/orders/[id]` — detail pesanan, tabel item, sidebar
- [ ] Task P1.9: Halaman `/products` — tabel produk, modal alias, import CSV
- [ ] Task P1.10: Halaman `/quotations/[id]/print` — tata letak cetak penawaran
- [ ] Task P1.11: Halaman `/settings` — tabel kebijakan, tabel pengguna, panel WhatsApp
- [ ] Task P1.12: Komponen shared (AppShell, PageStates, StatusBadge, ConfirmDialog, DemoBoothModal, WhatsAppLivePanel)

#### Pass 2 — Color (satu ramuan netral, satu aksen, tanpa gradasi/glow)
- [ ] Task P2.1–P2.12: Sama seperti P1, untuk warna

#### Pass 3 — Icons (satu set lucide, ukuran & stroke seragam, tidak ada ikon sendiri berwarna)
- [ ] Task P3.1–P3.12: Sama seperti P1, untuk ikon

#### Pass 4 — Copy (Bahasa Indonesia, judul yang hanya cocok untuk produk ini, tanpa seru, tanpa kata kido)
- [ ] Task P4.1–P4.12: Sama seperti P1, untuk copy

#### Pass 5 — Type (satu family, dua bobot, huruf pertama besar saja, tabular-nums)
- [ ] Task P5.1–P5.12: Sama seperti P1, untuk tipografi

#### Pass 6 — Layout (proporsi aplikasi, sidebar 240–280, konten fluid, satu aksi primer)
- [ ] Task P6.1–P6.12: Sama seperti P1, untuk layout

#### Pass 7 — Details (radius bersarang, teks hitungan netral, keycaps, tidak ada glows/pills)
- [ ] Task P7.1–P7.12: Sama seperti P1, untuk detail

#### Pass 8 — Visuals (dekorasi hilang, momen dari produk sendiri, tidak ada gambaran hias)
- [ ] Task P8.1–P8.12: Sama seperti P1, untuk visual

#### Pass 9 — Motion (hilangkan animasi loop, hover cepat, satu easing)
- [ ] Task P9.1–P9.12: Sama seperti P1, untuk gerakan

#### Paket akhir
- [ ] Task P10: Uji `npm run test`, `npm run typecheck`, `npm run lint`, `npm run build` di frontend
- [ ] Task P11: Verifikasi browser semua 12 halaman (0 error konsol, 0 request gagal)
- [ ] Task P12: Commit semua perubahan, update `PROGRESS.md` & `REFLECTION.md`

## Previous Milestone Checklist (Phase 13 — In Progress, one step remains)

- [x] Task 1: Amankan `apps/whatsapp-bridge` (`POST /send`, `GET /media/:id`, `POST /relink`) dengan `X-Bridge-Secret` & sinkronkan `WhatsAppWebBridgeGateway`.
- [x] Task 2: Tambah API status/QR pairing WhatsApp nyata & konfigurasi demo bridge aman di backend (`GET /api/v1/dashboard/whatsapp-live`, RBAC-guarded).
- [x] Task 3: Perhalus onboarding nomor WA pengunjung baru saat demo (auto-onboarding / quick-register dari `/conversations` tanpa keluar halaman).
- [x] Task 4: Tambah panel **"WhatsApp Langsung"** di Dashboard (status koneksi, QR pairing admin, QR/tautan `wa.me` untuk pengunjung booth).
- [x] Task 5: Siapkan skrip 1-perintah bridge + HTTPS tunnel gratis (`scripts/whatsapp_live.ps1` / `.sh`) atau panduan setup Meta Cloud API Sandbox agar tersambung ke `https://orderdesk-api-tau.vercel.app`.
- [x] Task 6: Tambah automated tests untuk bridge auth, live status API, dan alur onboarding nomor baru.
- [ ] Task 7: Verifikasi end-to-end dengan pesan WhatsApp nyata + update `DEMO_GUIDE.md`, `PROGRESS.md`, dan `REFLECTION.md`. *(16 Dec 2026: all non-phone verification passed — backend `ruff`/`mypy` clean + `pytest` **186 passed**, frontend test/typecheck/lint/build clean, bridge unit tests 7 passed + local smoke (`/health` awaiting pairing, `/send` 401 without secret / 503 with secret-unpaired, `/qr.png` 401→200), live Vercel+Neon checks (login, `/health/ready`, RBAC 401 on `whatsapp-live`, Settings panel no console errors) and a live-deployed security fix masking `bridge_secret` in the policies API. **Remaining: presenter scans the pairing QR with a physical phone and sends a real WhatsApp order → quotation → `Setuju` → Sales Order** — see `DEMO_GUIDE.md` §0.5.)*

## Previous Milestone Checklist (Phase 12 — Completed)

### A. Human-friendly conversation (inti)
- [x] Task 1: Tambah layer "customer message formatter" — ubah alasan validasi teknis
  (ambiguous candidates/SKU/not found/stock source unavailable) menjadi pesan Bahasa Indonesia
  yang menyebut **nama produk** dan pilihan yang bisa dibalas; tanpa kode SKU/enum.
- [x] Task 2: Rapikan pesan quotation/konfirmasi/clarification di WhatsApp (sapaan nama toko,
  format rupiah, instruksi balas yang jelas, tanpa ID internal yang tidak perlu).
- [x] Task 3: Perbaiki alur "nomor tidak dikenal / konflik customer" menjadi pesan ramah
  (minta identitas toko) + tampilkan status ramah di dashboard.

### B. Human-friendly dashboard copy
- [x] Task 4: Audit & ganti copy teknis di halaman utama (login, overview, orders, order detail,
  conversations, exceptions, products, customers, settings) ke Bahasa Indonesia yang ramah.
  Sembunyikan SKU/UUID/ORD-TASK dari tampilan utama; pindah ke detail teknis yang bisa dibuka.
- [x] Task 5: Peta status internal → label manusia (mis. "Menunggu balasan pelanggan",
  "Butuh persetujuan", "Ditangani admin") dengan warna/ikon konsisten.
- [x] Task 6: Tambah mode "Demo Booth" di dashboard: tombol simulasi pesan WhatsApp masuk,
  reset data demo aman, dan indikator status sistem (API/worker/bridge).

### C. Public deployment (gratis, langsung dideploy ke URL publik)
- [x] Task 7: Siapkan konfigurasi deploy backend gratis untuk demo (`render.yaml` / Docker profile Render Free + Supabase Postgres pooler, serta profil Oracle Always Free Docker Compose), lalu **deploy Backend FastAPI ke hosting gratis** (Render Free tanpa kartu kredit atau VPS gratis) + set env vars & DB migration hingga `/health/ready` aktif di URL publik. *(Dideploy langsung tanpa kartu kredit ke Vercel Hobby Functions `https://orderdesk-api-tau.vercel.app` + Neon Postgres Free `orderdesk-db` dengan 6 migrasi PostgreSQL terpasang & `/health/ready` `200 OK`; `render.yaml` juga siap sebagai jalur alternatif.)*
- [x] Task 8: Konfigurasikan dan **deploy Frontend Next.js + HeroUI ke Vercel Hobby Free (atau Netlify Free)** yang terhubung ke URL Backend publik (`NEXT_PUBLIC_API_BASE_URL` + `CORS_ORIGINS`), tanpa meminta user men-deploy manual. *(Live di `https://orderdesk-web.vercel.app` terhubung ke `https://orderdesk-api-tau.vercel.app/api/v1`.)*
- [x] Task 9: Verifikasi end-to-end di URL publik live (frontend + backend): login, dashboard, simulasi WhatsApp masuk, order → quotation → konfirmasi → sales order; (opsional) WhatsApp bridge pairing bila dijalankan di VPS. *(Lulus di browser: login Owner, `Reset Data Demo`, `Order Lancar` bebas SKU/ORD-TASK, `Konfirmasi Setuju` → Sales Order `ORD-187F79C3`, `/conversations`, `/orders`, dan `/orders/[id]` tanpa error 4xx/5xx/CORS.)*

### D. Demo packaging
- [x] Task 10: Kurasi seed/demo script "happy path" + skrip cadangan (ambigu/stok kurang)
  dengan pesan yang sudah manusiawi; update `DEMO_GUIDE.md`.
- [x] Task 11: Final verification + update `PROGRESS.md` / `REFLECTION.md`.

## Completed Milestones

- Project Initialization & Stack Alignment (Git, GitHub `Nyot-Nyot/order-desk`, `uv`, HeroUI + Full Supabase docs)
- Phase 1: Foundation (`roles`, `users`, `customers`, `products`, `product_aliases`, Supabase Auth + RBAC)
- Phase 2: Deterministic Order Engine (`order_tasks`/`order_drafts`/`order_items`, structured draft validation, pricing, inventory checks, full calculation)
- Phase 3: AI Interpretation (NVIDIA NIM adapter, strict JSON schemas/retry, catalog-grounded extraction, safe clarification, simulated conversation E2E test)
- Phase 4: Durable Workflow (Redis/Celery config, `workflow_events` outbox + retries + DLQ, AI agent/tool layer, `waiting_for_customer` resumption, audit timeline)
- Phase 5: Transaction Lifecycle (`quotations`/`quotation_confirmations`/`sales_orders`/`order_approvals`, quotation send/confirm, blocked->approval->sales-order transition, manager approval API)
- Phase 6: Messaging Integration (`conversations`/`messages`, WhatsApp webhook verify+receive, media placeholder, normalized internal message contract, conversation->draft pipeline, quotation send/confirm via WhatsApp, outbox dispatch hook)
- Phase 7: Dashboard (Next.js 16 + React 19 + HeroUI + Tailwind v4 frontend, Supabase Auth login, RBAC session guard, overview/exceptions/conversations/approvals/orders/customers/products/activity read surfaces, live API integration)
- Phase 8: Evaluation and Hardening (append-only audit DB trigger, Supabase RLS/policy hardening migration, PRD scenario E2E suite, AI evaluation harness with reproducible report, idempotent order confirm/reply/AI processing, integration+E2E coverage expansion)
- Phase 9: UI Polish & Operator Completeness (Tahap 1) — HeroUI theme/rendering fixed, all dashboard pages visually polished and verified in browser, live conversation polling + human-takeover release, manual order-draft/customer/product CRUD, automation policy persistence, user provisioning/role management, quotation print view, sales-order CSV export
- Phase 10: Production Readiness & Live Operations (Tahap 2) — transactional outbox dispatcher, deterministic inventory reservation + ERP webhook gateway, auth refresh rotation + user provisioning sync, STT voice-note transcription, production Dockerfiles, structured correlation logging, `/health/ready` probe
- Phase 11: Live Demo & Free Deployment Readiness (Tahap 3) — WhatsApp templates + 24h service-window policy + Meta error normalization, zero-cost WhatsApp Web bridge, PostgreSQL migration runner with Supabase compatibility shim, complete production stack (migrate/scheduler/caddy/healthchecks) with config preflight, free-tier deployment runbook + operational scripts, one-command demo runner + presenter guide
- Phase 12: Booth Demo Readiness, Human-Friendly UX, and Public Deployment (Tahap 4) — human-friendly Indonesian customer & dashboard UX, Demo Booth simulator & reset, free zero-CC deployment on Vercel Hobby + Neon Postgres (`https://orderdesk-web.vercel.app` & `https://orderdesk-api-tau.vercel.app`), live E2E verified

## Pending Milestones

- [ ] Phase 13: Live Real WhatsApp Demo Readiness — in progress (Tasks 1–6 done; Task 7 pending real-phone scan), see `docs/development/PHASE13_ANALYSIS.md`
- [ ] Phase 14: Dashboard UI/UX Polish (`unslop`) — planned after Phase 13 per user request

## Known Blockers

- **WhatsApp real belum tervalidasi end-to-end.** Bridge butuh pairing HP nyata; Cloud API butuh kredensial Meta. Mode paling aman untuk booth: simulasi pesan WhatsApp (Demo Booth modal) di dashboard + (opsional) bridge. Langkah satu-satunya yang tersisa untuk Phase 13 adalah scan QR pairing oleh presenter (`scripts/whatsapp_live.ps1 -AutoConfigure`) lalu kirim pesan uji dari HP kedua — lihat `docs/deployment/DEMO_GUIDE.md` §0.5.
- **Secret bridge sempat terekspos di UI Settings (sudah diperbaiki & terdeploy 16 Dec 2026).** Tabel Automation Policies menampilkan `bridge_secret` mentah; sekarang API mengembalikannya sebagai `***` dan nilai tersimpan tidak tertimpa saat UI menyimpan ulang nilai yang sudah di-mask (`fix(settings)` + regression test). Karena akun demo Owner bersifat publik, presenter tetap harus menjalankan `whatsapp_live.ps1 -AutoConfigure` pada hari demo — skrip itu membuat secret baru secara otomatis sehingga secret lama tidak lagi berlaku. Jangan bagikan URL tunnel (`trycloudflare.com`): halaman `/pairing` pada URL tersebut menampilkan QR pairing.
- Live external verification masih terbatas environment: Docker lokal, Redis, Meta Cloud API, dan NVIDIA NIM nyata belum diuji end-to-end di deploy demo (mode `mock` aktif untuk stabilitas demo booth); `supabase_mcp` ke `jznbhhajjsdprkgtyuih` mengalami connection timeout sehingga deploy live menggunakan Neon Postgres Free.
- Commit Phase 12–13 masih berada di local `main` (belum di-push ke `origin/main` sebelum diminta eksplisit oleh user). Pengecualian: perbaikan masking `bridge_secret` sudah terdeploy ke backend Vercel live melalui Vercel CLI (`orderdesk-api`) dan terverifikasi di URL publik.

## Notes

- Supabase MCP connected to project `order-desk` (`jznbhhajjsdprkgtyuih`, `ap-southeast-1`).
- TDD migration/seed paths are intentionally mapped to Supabase SQL migrations (not Alembic).
- HeroUI docs were fetched via Context7 (`/websites/heroui`) because local HeroUI MCP toolset was not available in this session.
- Readiness report: `docs/development/READINESS_REPORT.md`.
- WhatsApp Web bridge is **demo-only** (not official Meta integration / not for production traffic).
