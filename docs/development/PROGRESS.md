# Development Progress

## Current Milestone

- **Milestone:** Phase 18: Kemampuan AI Agent — Percakapan End-to-End + Gate Intent
- **Status:** Completed (18 Dec 2026)
- **Checklist:** [`docs/development/PHASE18_TASKS.md`](PHASE18_TASKS.md)

### Phase 18 — Completed

- Agent kini memakai LLM asli **Qwen 35B-A3B (`qwen/qwen4-35b-a3b`) via NVIDIA NIM** (sebelumnya mock di production); reasoning token dimatikan untuk klasifikasi terstruktur.
- **Gate intent**: agent hanya membalas pesan dengan intent komersial jelas (pesan/stok/harga/konfirmasi/pengiriman). Chat pribadi, sapaan santai, dan intent low-confidence (<0.5) didiamkan — tidak ada balasan maupun draft.
- **Chat grup/broadcast tidak pernah dibalas** (filter di bridge + guard defensif di backend).
- **Siklus penuh**: chat pertama (onboarding pelanggan baru) → pesan barang (draft+penawaran) → konfirmasi → sales order → tanya pengiriman (status faktual) → "barang sudah diterima" (SO `delivered`, ucapan terima kasih, percakapan ditutup, audit).
- Intent baru `delivery_inquiry`/`delivery_confirmed`; provider OpenAI-compatible generik (`openai_compatible`) supaya gateway lain bisa dicolok via env.
- Verifikasi: **204 test passed, 0 failed** (3 kegagalan lama ikut terselesaikan oleh keputusan gating baru), ruff/mypy bersih, ter-deploy + smoke live lulus.

### Phase 19 (branch `dev`) — WhatsApp Resmi: Meta Embedded Signup + Perbaikan Onboarding

- **Embedded Signup** (kode selesai, menunggu env Meta): tombol "Hubungkan WhatsApp Resmi" + `MetaEmbeddedSignupService` (code → token → WABA → phone_number_id → config tenant). Panduan setup Meta: `docs/development/PHASE19_TASKS.md`.
- **Fix onboarding (lapangan 18 Des)**: balasan gabungan "nama toko\ndetail pesanan" kini diterima — sebelumnya semua balasan yang mengandung jumlah+satuan ditolak sehingga pengunjung terjebak loop pesan onboarding yang sama. Balasan berisi pesanan tanpa nama toko kini dapat nudge yang lebih jelas (bukan pengulangan pesan identik). Test: 2 kasus baru di `test_agent_conversation_gating.py`.
- **Nudge satu kali untuk pengunjung baru (opsi 3)**: pesan mirip pesanan dari nomor baru yang tidak terdaftar mendapat satu nudge klarifikasi deterministik; nomor owner/test di-whitelist via `WHATSAPP_NUDGE_EXCLUDE_NUMBERS`; pelanggan terdaftar & percakapan yang sudah dinudge tetap diam. 3 test baru.
- **Validasi balasan onboarding**: balasan nama toko sekarang divalidasi AI (`parse_registration_reply`) — kata slang/nonsense ("apalah", "wok") tidak lagi tersimpan sebagai nama toko; fallback regex hanya saat AI tidak yakin/tidak tersedia.
- **Pesan produk tak ada di katalog**: interpretasi pesanan dengan produk di luar katalog langsung menjawab "belum tersedia di katalog" alih-alih menanyakan jumlah untuk produk yang tak bisa dipenuhi.
- **Store Q&A fleksibel (18 Des)**: pertanyaan terkait toko — daftar barang, stok tersedia, harga, permintaan diskon — dijawab langsung dari data nyata (katalog aktif, harga berlaku, stok terakhir) tanpa panggilan AI; diskon selalu diarahkan ke pemilik toko dan tidak pernah dikarang; produk tak dikenal dapat fallback katalog. Implementasi: `modules/messaging/application/store_questions.py`. Total **221 test passed**, ruff/mypy bersih, ter-deploy ke production (backend).
- **Manajemen Stok Barang (18 Des)**: API tenant-scoped `/api/v1/inventory` (ringkasan stok selalu seluruh katalog tenant, list/filter, detail, `PUT` set jumlah/opname, `POST` sesuaikan +/− dengan konversi satuan); status stok `available`/`out_of_stock`/`stale`/`unrecorded`; validasi stok tersedia tidak boleh di bawah reserved, perubahan satuan terkunci saat reserved > 0, adjust negatif ditolak bila catatan belum ada; audit `inventory.stock_updated`/`inventory.stock_adjusted`; baca wajib login, tulis wajib `MANAGE_PRODUCTS` (Owner/Manager). Frontend: halaman `/inventory` "Stok Barang" di navigasi Data Toko (kartu ringkasan klik-filter, pencarian + filter status, tabel stok, modal Set Jumlah / Sesuaikan, mode baca-saja untuk staff). Test: `tests/integration/test_inventory_management.py` (5 kasus) + test frontend; ter-deploy ke production.
- **Fix balasan thread +6281365572913 (18 Des)**: pertanyaan toko saat draft pesanan aktif `waiting_for_customer` sebelumnya masuk routing clarification lalu dijawab template "Mohon lengkapi detail pesanan" (`CLARIFICATION_UNRESOLVED`), termasuk "barang apa aja yang ada sekarang?" dan "berikan saya list produk yang tersedia". Sekarang store Q&A grounded dijawab sebelum routing active task tanpa mengubah draft; pola katalog diperluas ("list barangnya", "produknya apa aja", "katalognya", "jual apa aja", "lihat produk") dan pertanyaan kemampuan bot dijawab deterministik. Bridge WhatsApp juga membersihkan `last_error` setelah forward webhook sukses. Verifikasi: **229 test passed**, ruff + mypy (215 file) bersih, backend production ter-deploy (`/health/ready` 200), status bridge live `connected=true` + `last_error=null` setelah `bridge_url` runtime dikoreksi ke tunnel Cloudflare aktif (tunnel Serveo anonim sebelumnya kedaluwarsa 10 menit).

## Previous Milestone

- **Milestone:** Phase 17: Multi-tenancy + WhatsApp Self-Setup
- **Status:** Completed (18 Dec 2026)
- **Checklist:** [`docs/development/PHASE17_TASKS.md`](PHASE17_TASKS.md)

### Phase 17 — Completed

- Setiap pemilik bisnis yang daftar di `/register` langsung mendapat **tenant (toko) sendiri**; seluruh data bisnis (produk, pelanggan, pesanan, kuotasi, percakapan, persetujuan, audit) di-scope per `tenant_id` di lapisan aplikasi. Data lama masuk tenant default (`default`, milik owner pertama).
- Kode unik (SKU produk, kode pelanggan, thread percakapan) menjadi unik **per tenant**, bukan global.
- **Konfigurasi WhatsApp per tenant** (tabel `tenant_whatsapp_configs`): tiap toko menyimpan kredensial Meta Cloud API miliknya sendiri; webhook di-route ke tenant via `phone_number_id`. Config global lama tetap fallback untuk tenant default.
- Frontend: field nama toko saat daftar, nama toko tampil di Pengaturan, kartu onboarding WhatsApp saat belum terhubung.
- Migrasi live Neon terpasang & terverifikasi (backfill lengkap); backend + frontend ter-deploy ke Vercel; smoke test live 2 owner lulus (registrasi, isolasi data, isolasi config WhatsApp).
- Test: `tests/integration/test_tenant_isolation.py` mencakup isolasi penuh dua owner; sisanya hanya 3 kegagalan lama yang sudah gagal sebelum fase ini.

### Phase 17b — Isolasi Settings per Tenant (Completed 18 Dec 2026)

- Perbaikan laporan user: owner baru masih melihat data demo di Settings. Sekarang `users` dan `automation_policies` punya `tenant_id` (migrasi `20261218140000_phase17b_user_policy_tenancy.sql`): manajemen akun hanya menampilkan/mengelola akun bisnis sendiri — owner baru langsung melihat daftar akun yang berisi dirinya sendiri, staff yang dibuat masuk tenant pembuatnya, dan perubahan peran lintas tenant = 404.
- Policy otomasi per tenant; tenant baru yang belum konfigurasi WhatsApp berstatus "belum terhubung" (mock) — bridge/secret demo instance tidak lagi terlihat maupun dipakai tenant lain.
- Demo booth (`simulate`/`reset data`) di-scope tenant: reset milik owner baru tidak menghapus data tenant lain.
- Verifikasi: 4 test isolasi passed, full suite 196 passed (3 gagal lama), migrasi live + deploy Vercel + smoke live lulus.

## Previous Milestone

- **Milestone:** Phase 15: UI Redesign — Libadwaita / GNOME GTK4 Design System
- **Status:** Completed
- **Analysis:** [`docs/development/PHASE15_ANALYSIS.md`](PHASE15_ANALYSIS.md)

### Phase 15 Task Checklist (UI Redesign — Libadwaita / GNOME GTK4)

All 12 locations + shared components redesigned with libadwaita design system (hijau toko `#2E7D32` accent, neutral chrome, 4px grid spacing, 60:30:10 color principle).

#### Phase 15 Task Checklist

- [x] Task 1: Design System Foundation — update `tailwind.config.ts` dengan palet warna libadwaita (aksen hijau toko `#2E7D32`), netral ramp (60:30:10), tipografi, spacing 4px grid, border radius (8px controls, 12px kartu, 16px panel)
- [x] Task 2: Shared Components Redesign — AppShell (sidebar + header), StatusBadge, PageStates (Loading/Empty/Error), ConfirmDialog, DemoBoothModal, WhatsAppLivePanel dengan gaya libadwaita
- [x] Task 3: Login Page — `/login` dengan desain libadwaita (kartu bersih, tidak ada gradasi, netral chrome)
- [x] Task 4: Core Dashboard Pages — `/` Overview, `/orders`, `/orders/[id]` dengan desain libadwaita
- [x] Task 5: Remaining Pages — `/conversations`, `/approvals`, `/exceptions`, `/customers`, `/products`, `/activity`, `/settings`, `/quotations/[id]/print` dengan desain libadwaita
- [x] Task 6: Full Verification — `npm run test`, `npm run typecheck`, `npm run lint`, `npm run build` semua lolos
- [x] Task 7: Browser Verification — semua 12 halaman, 0 error konsol, 0 request gagal
- [x] Task 8: Documentation & Commit — update `PROGRESS.md` & `REFLECTION.md`, commit semua perubahan

#### Phase 15b: Unslop & Accessibility — Completed (17 Dec 2026)

- Badge status non-pill (radius 8px, teks berwarna di atas latar sangat terang) menggantikan HeroUI `Chip` di semua tempat; warna inline hardcoded dipindah ke CSS design tokens di `globals.css`.
- Aksesibilitas: skip link ke `#main-content`, `focus-ring` (focus-visible hijau toko) di semua tombol/input/link, label form terlihat, teks relatif waktu Indonesia penuh ("baru saja", "5 menit lalu").
- Memperbaiki error parsing JSX lama yang memblokir build (`conversations`, `orders/[id]`, `settings`, `products`) dan mengembalikan UI yang sempat hilang saat rewrite awal: modal produk/impor CSV/alias & tester kata kunci di `/products`, tombol Edit + pesan aksi di `/customers`, panel WhatsApp Langsung + modal Buat Pengguna di `/settings`.
- Verifikasi: `lint` bersih (0 error/warning), `typecheck` bersih, `test` 7 passed, `build` OK (12 halaman); ter-deploy ke `https://orderdesk-web.vercel.app` (HTTP 200).
- Checklist detail: [`docs/development/PHASE15B_TASKS.md`](PHASE15B_TASKS.md).

#### Phase 16: Self-Registration Owner + WhatsApp Self-Setup — Completed (17 Dec 2026)

- Pemilik bisnis baru bisa daftar sendiri di `/register` (`POST /api/v1/auth/register`, role owner, langsung dapat sesi login), tanpa dibuatkan admin. Endpoint hanya aktif di luar production; di production akun dibuat admin lewat `POST /api/v1/users`.
- Gateway demo diperbaiki agar akun hasil register benar-benar bisa login: baris `auth.users` (shim Supabase) dibuat saat register di Postgres, dan hash password disimpan di `raw_user_meta_data` agar login tetap jalan setelah cold start serverless. Terverifikasi live: register + login berikutnya HTTP 200.
- WhatsApp tanpa script: kredensial Meta Cloud API (token akses, phone_number_id, app_secret, verify token) bisa diisi pemilik bisnis sendiri di panel WhatsApp Settings, tersimpan sebagai runtime config di DB (ter-mask di API), dan langsung dipakai gateway. Jalur web-bridge QR tetap tersedia untuk demo booth.
- Verifikasi: backend `pytest` 189 passed + 3 failed yang **sudah gagal sebelum fase ini** (terbukti di baseline `origin/main`: test formatter percakapan santai, takeover operator, transkripsi gagal STT); `ruff` bersih, `mypy` bersih (201 files), frontend lint/typecheck bersih, test 8 passed, build OK termasuk route `/register`.
- Ter-deploy ke Vercel: backend `orderdesk-api-tau` + frontend `orderdesk-web`.
- Checklist detail: [`docs/development/PHASE16_TASKS.md`](PHASE16_TASKS.md).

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
- Phase 14: Dashboard UI/UX Polish (`unslop`) — human-friendly Indonesian dashboard UX across all 12 pages, neutral chrome (single accent, no gradients/glows), consistent lucide icon set, 4px grid spacing, tabular-nums, 9-pass unslop methodology; verified live on `https://orderdesk-web.vercel.app` (0 console errors, 0 failed requests)
- Phase 15: UI Redesign — Libadwaita / GNOME GTK4 Design System — human-friendly Indonesian dashboard UX with libadwaita design system (hijau toko `#2E7D32` accent, neutral chrome, 4px grid spacing, 60:30:10 color principle), all 12 pages + shared components redesigned; verified live on `https://orderdesk-web.vercel.app` (0 console errors, 0 failed requests)

## Pending Milestones

- [ ] Phase 13: Live Real WhatsApp Demo Readiness — in progress (Tasks 1–6 done; Task 7 pending real-phone scan), see `docs/development/PHASE13_ANALYSIS.md`

## Known Blockers

- **WhatsApp real belum tervalidasi end-to-end.** Bridge butuh pairing HP nyata; Cloud API butuh kredensial Meta. Mode paling aman untuk booth: simulasi pesan WhatsApp (Demo Booth modal) di dashboard + (opsional) bridge. Langkah satu-satunya yang tersisa untuk Phase 13 adalah scan QR pairing oleh presenter (`scripts/whatsapp_live.ps1 -AutoConfigure`) lalu kirim pesan uji dari HP kedua — lihat `docs/deployment/DEMO_GUIDE.md` §0.5.
- **Secret bridge sempat terekspos di UI Settings (sudah diperbaiki & terdeploy 16 Dec 2026).** Tabel Automation Policies menampilkan `bridge_secret` mentah; sekarang API mengembalikannya sebagai `***` dan nilai tersimpan tidak tertimpa saat UI menyimpan ulang nilai yang sudah di-mask (`fix(settings)` + regression test). Karena akun demo Owner bersifat publik, presenter tetap harus menjalankan `whatsapp_live.ps1 -AutoConfigure` pada hari demo — skrip itu membuat secret baru secara otomatis sehingga secret lama tidak lagi berlaku. Jangan bagikan URL tunnel (`trycloudflare.com`): halaman `/pairing` pada URL tersebut menampilkan QR pairing.
- Live external verification masih terbatas environment: Docker lokal, Redis, Meta Cloud API, dan NVIDIA NIM nyata belum diuji end-to-end di deploy demo (mode `mock` aktif untuk stabilitas demo booth); `supabase_mcp` ke `jznbhhajjsdprkgtyuih` mengalami connection timeout sehingga deploy live menggunakan Neon Postgres Free.
- Commit Phase 12–13 masih berada di local `main` (belum di-push ke `origin/main` sebelum diminta eksplisit oleh user). Pengecualian: perbaikan masking `bridge_secret` sudah terdeploy ke backend Vercel live melalui Vercel CLI (`orderdesk-api`) dan terverifikasi di URL publik.
- **Vercel frontend deployment teratasi (17 Dec 2026).** Penyebab `TEAM_ACCESS_REQUIRED` adalah email author commit (`Nyot-Nyot@users.noreply.github.com`) tidak cocok dengan akun Vercel pemilik project. Setelah `git config user.email dzakisultan012@gmail.com` + amend author commit, `vercel deploy --prod` dari `frontend/` berhasil; URL produksi `https://orderdesk-web.vercel.app` terverifikasi HTTP 200.

## Notes

- Supabase MCP connected to project `order-desk` (`jznbhhajjsdprkgtyuih`, `ap-southeast-1`).
- TDD migration/seed paths are intentionally mapped to Supabase SQL migrations (not Alembic).
- HeroUI docs were fetched via Context7 (`/websites/heroui`) because local HeroUI MCP toolset was not available in this session.
- Readiness report: `docs/development/READINESS_REPORT.md`.
- WhatsApp Web bridge is **demo-only** (not official Meta integration / not for production traffic).
