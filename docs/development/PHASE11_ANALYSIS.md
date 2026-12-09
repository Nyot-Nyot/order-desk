# Phase 11 — Live Demo & Free Deployment Readiness (Analisis)

Status: In progress

Tujuan phase ini: **menyelesaikan OrderDesk sehingga produk dapat didemokan sungguhan dengan
WhatsApp asli dan dijalankan di hosting gratis, dengan setup yang sesedikit mungkin.**

Konteks: Phase 1–10 sudah menyelesaikan seluruh fitur MVP sesuai PRD/TDD dan seluruh verifikasi
otomatis lolos. Yang belum ada adalah "lapisan operasi": onboarding WhatsApp yang nyata,
target deployment gratis, dan prosedur demo yang bisa diulang presenter mana pun.

---

## 1. Analisis Gap

### 1.1 WhatsApp (jalur demo nyata)

| # | Gap | Dampak nyata | Solusi |
|---|---|---|---|
| G1 | Tidak ada dukungan *message template* maupun penanganan *customer service window* (TDD 10.4 yang eksplisit meminta consideration template + 24h window) | Balasan proaktif / balasan setelah 24 jam ditolak Meta (error `131047` / `470`). Demo yang diulangBesok hari akan gagal diam-diam | Tambah `send_template` ke port + adapter, template per.use-case, dan logika memilih template bila window 24 jam sudah lewat |
| G2 | Error Meta dikembalikan sebagai teks mentah | Troubleshooting demo mustahil; operator tidak tahu harus apa | Normalisasi kode error Graph API → kode error aplikasi stabil + pesan operator |
| G3 | Tidak ada jalur WhatsApp yang **gratis tanpa persetujuan Meta** | Cloud API butuh Meta Business Account, nomor telepon, dan approval → demo tertunda berhari-hari | Tambah **WhatsApp Web bridge** (`whatsapp-web.js`/Baileys): scan QR dari HP yang sudah ada, tanpa akun Meta, tanpa biaya |
| G4 | Webhook butuh URL HTTPS publik | Meta menolak webhook non-HTTPS | Caddy (TLS otomatis) + opsi tunnel gratis (Cloudflare Tunnel) |
| G5 | Inbound bridge harus sampai ke pipeline yang sama | Dua jalur inbound = duaimplementasi | Bridge meneruskan payload **berbentuk Meta Cloud API** ke endpoint webhook yang sudah ada → nol perubahan pada pipeline order |

### 1.2 Deployment (hosting gratis)

| # | Gap | Dampak | Solusi |
|---|---|---|---|
| G6 | Tidak ada migration runner untuk Postgres | `supabase/migrations/*.sql` tidak pernah dieksekusi di self-hosted Postgres | `scripts/migrate.py` (urutan file + tabel `schema_migrations`) + service `migrate` di compose |
| G7 | Service `scheduler` (Celery Beat) tidak ada di compose | Outbox dispatch & timeout expiry tidak pernah jalan di stack ter-deploy | Tambah service `scheduler` + Dockerfile |
| G8 | Tidak ada backup/restore | TDD 16.4 mensyaratkan backup yang **diuji** | `deploy/backup.sh` (pg_dump + retensi), `deploy/restore.sh`, `deploy/healthcheck.sh` |
| G9 | Tidak ada dokumentasi target hosting gratis | Pengguna tidak tahu harus deploy ke mana | `docs/deployment/FREE_DEPLOYMENT.md`: Oracle Cloud Always Free / Fly.io / Render / Koyeb + Supabase free + Upstash Redis, langkah demi langkah |
| G10 | `NEXT_PUBLIC_API_BASE_URL` di-inline saat build | Build di CI tanpa env → frontendunjuk host yang salah | Build arg + preflight check startup API |
| G11 | Tidak ada validasi konfigurasi produksi | `AUTH_MODE=local_demo` atau CORS kosong lolos ke produksi | Preflight check pada startup API (fail fast) |

### 1.3 Demo readiness

| # | Gap | Dampak | Solusi |
|---|---|---|---|
| G12 | Setup demo manual dan rawan salah | Demo gagal di depan penonton | `scripts/demo_up.sh` / `.ps1`: seed → jalankan stack → tunggu health → cetak kredensial, URL, dan QR bridge |
| G13 | Tidak ada naskah demo | Presenter improvisasi | `docs/deployment/DEMO_GUIDE.md`: pesan WhatsApp persis yang diketik, klik dashboard, dan hasil yang diharapkan |
| G14 | Tidak ada allowlist nomor untuk mode demo | Bot membalas nomor asing yang tidak sengaja chat | `WHATSAPP_DEMO_ALLOWED_NUMBERS` (kosong = semua) |

### 1.4 Yang **sudah** lengkap (tidak perlu diulang)

- Pipeline order end-to-end (interpret → draft → quotation → approval → sales order) ter-cover
  `tests/e2e/test_prd_scenarios.py` (Skenario A–G) dan 95 test backend.
- Dashboard 12 halaman + RBAC 3 role + audit log append-only.
- Adapter WhatsApp Cloud API, adapter STT, adapter AI (NVIDIA NIM + mock), `SalesOrderGateway`
  internal/webhook, inventori dengan reservasi stok deterministik.
- Dockerfile produksi untuk api/worker/frontend, structured logging + correlation id,
  `/health` + `/health/ready`.

---

## 2. Keputusan Teknis

1. **Dua jalur WhatsApp, satu pipeline.** `WHATSAPP_MODE` memilih `mock` | `cloud` | `web_bridge`.
   Ketiganya mengimplementasikan port `WhatsAppGateway` yang sama dan menerima payload inbound
   berbentuk Meta Cloud API, sehingga order engine tidak pernah tahu dari mana pesan datang.
2. **Bridge WhatsApp Web = jalur demo gratis.** Dibuat dengan Baileys (`@whiskeysockets/baileys`),
   library open-source tanpa browser headless. Dinyatakan eksplisit sebagai *demo-only* di README
   karena berada di luar kebijakan Meta; jalur produksi tetap Cloud API.
3. **Template hanya dipakai saat jendela 24 jam lewat.** Di dalam jendela, free-form message
   (UX terbaik); di luar jendela, template yang telah disetujui Meta. Bila template gagal,
   sistem jatuh ke free-form dan mencatat kegagalannya (tidak pernah diam-diam gagal).
4. **Compose sebagai satu-satunya jalur deploy.** `docker compose` di VPS gratis menjalankan
   `api`, `worker`, `scheduler`, `frontend`, `bridge`, `caddy`, `redis`, `migrate`.
5. **Gratis bukan tanpa biaya.** Ngrok/Cloudflare Tunnel, Oracle Always Free, Supabase free,
   dan Upstash Redis gratis untuk tahap demo; biaya tetap harus disetujui sebelum produksi nyata.

---

## 3. Task Checklist

- [ ] **Task 1** — WhatsApp reliability layer: template messages, customer-service-window policy,
  dan normalisasi error Meta Graph API.
- [ ] **Task 2** — WhatsApp Web bridge (layanan Node) + adapter Python + allowlist nomor demo.
- [ ] **Task 3** — Migration runner Postgres (`scripts/migrate.py`) + schema seeding di stack
  ter-deploy.
- [ ] **Task 4** — Stack produksi lengkap: service `scheduler`, `caddy` (TLS otomatis),
  `migrate`, `bridge`; healthcheck & preflight konfigurasi.
- [ ] **Task 5** — Runbook gratis: `FREE_DEPLOYMENT.md`, skrip bootstrap/update/backup/restore,
  `.env.example` lengkap.
- [ ] **Task 6** — Demo satu perintah: `demo_up.sh`/`.ps1` + `DEMO_GUIDE.md`.
- [ ] **Task 7** — Verifikasi akhir (backend + frontend + browser + bridge smoke) + `PROGRESS.md`
  & `REFLECTION.md`.

---

## 4. Yang Tetap Memerlukan Tindakan_User

Bagian berikut tidak bisa diselesaikan oleh kode dan tetap butuh kredensial milik pengguna.
Semua langkahnya gratis dan berbasis akun yang sudah mungkin dimiliki:

1. **Nomor WhatsApp** — nomor HP pribadi / SIM sekunder untuk QR pairing (jalur bridge), atau
   nomor Meta Cloud API (jalur produksi).
2. **Akun Meta Developer** (opsional, jalur produksi) — gratis, untuk test number + template.
3. **Akun hosting** — Oracle Cloud Always Free (VPS 4 CPU/24 GB, gratis selamanya) atau
   Render/Koyeb free tier.
4. **Supabase** (database + auth) atau Postgres di VPS yang sama — tier gratis 500 MB.
5. **Redis** — Upstash free tier atau container Redis di VPS yang sama.
