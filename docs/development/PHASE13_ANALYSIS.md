# Phase 13 — Live Real WhatsApp Demo Readiness (Analisis & Rencana)

Status: In Progress — Tasks 1–6 implemented & tested; Task 7 verification passed for all non-phone checks on 16 Dec 2026, real-phone pairing is the only remaining step (needs the presenter's physical phone).

Tujuan phase ini: memungkinkan pengguna atau pengunjung booth **chat langsung dari aplikasi WhatsApp nyata di HP mereka** dan langsung mendapatkan balasan otomatis dari AI OrderDesk → quotation Rupiah → konfirmasi `"Setuju"` → Sales Order, dengan dashboard live di https://orderdesk-web.vercel.app memantau percakapan secara real-time.

---

## 1. Kondisi Saat Ini & Celah yang Ditemukan di Kode

1. **`apps/whatsapp-bridge/` (Node + Baileys) sudah ada, tetapi belum siap untuk backend cloud (Vercel) & tunnel:**
   - `POST /send` dan `GET /media/:id` pada `apps/whatsapp-bridge/src/index.js` belum memverifikasi secret/header autentikasi (`BRIDGE_SECRET` saat ini hanya menandatangani webhook keluar ke OrderDesk), sehingga tidak aman jika diekspos lewat tunnel HTTPS publik agar backend Vercel (`https://orderdesk-api-tau.vercel.app`) bisa mengirim balasan ke HP user.
   - `WhatsAppWebBridgeGateway` (`modules/integrations/whatsapp/bridge.py`) belum mengirim header `X-Bridge-Secret` / Bearer token saat memanggil `/send`.
   - `WHATSAPP_BRIDGE_URL` dan `WHATSAPP_MODE` dibaca statis dari env var `Settings` — belum ada manajemen koneksi bridge dinamis / health status bridge di dashboard (status `whatsapp_bridge` baru menampilkan label statis atau probe awal, belum menampilkan QR pairing atau nomor WA aktif yang ter-link).
   - Belum ada skrip starter 1-perintah untuk menjalankan bridge + HTTPS tunnel gratis (`cloudflared`) yang langsung tersambung ke `https://orderdesk-api-tau.vercel.app/api/v1/webhooks/whatsapp`.

2. **Alur pengunjung asing (nomor HP baru yang chat saat demo):**
   - Nomor HP pengunjung booth pasti **belum terdaftar** di seed `CUS001..CUS020`.
   - Saat ini `MessageIntakeService` membalas dengan `format_unknown_customer_message` ("Nomor WhatsApp ini belum terdaftar... balas Nama Toko") dan mengarahkan ke `requires_human_review`, tetapi belum ada jalur cepat demo (baik auto-onboarding dari balasan WA maupun tombol cepat 1-klik "Daftarkan & Proses Ulang" di panel percakapan dashboard) agar pengunjung bisa langsung menerima quotation di HP mereka tanpa admin mengetik form customer dari nol.

3. **Jalur alternatif Meta Cloud API (Sandbox):**
   - Webhook `GET/POST /api/v1/webhooks/whatsapp` di `https://orderdesk-api-tau.vercel.app/api/v1/webhooks/whatsapp` sudah HTTPS publik dan kompatibel dengan Meta Cloud API, tetapi mode sandbox Meta gratis membatasi penerima hanya pada **5 nomor test** yang didaftarkan manual di Meta Developers, kecuali memakai nomor/akun bisnis terverifikasi.

4. **Observability & UI demo WhatsApp nyata di Dashboard:**
   - Belum ada panel/kartu **"Tes WhatsApp Langsung"** di dashboard / Pengaturan / Demo Booth yang menampilkan:
     - Nomor WhatsApp demo aktif + tautan `wa.me/<nomor>` & QR Code untuk discan pengunjung agar langsung membuka chat ke bot.
     - Status bridge real-time (terhubung / menunggu scan QR / offline) + tampilan QR `Link a Device` untuk admin/presenter.
     - Panduan uji cepat 3 langkah untuk pengunjung (`1. Scan QR chat -> 2. Kirim "Pesan Beras Premium 5 kg 2 karung" -> 3. Balas "Setuju"`).

---

## 2. Daftar Task Phase 13 (Draft Awal)

- [x] Task 1: Amankan endpoint `apps/whatsapp-bridge` (`POST /send`, `GET /media/:id`, `POST /relink`) dengan shared secret `X-Bridge-Secret` & sinkronkan `WhatsAppWebBridgeGateway` (`modules/integrations/whatsapp/bridge.py`).
- [x] Task 2: Tambah endpoint dashboard/integrasi untuk cek status bridge real-time, QR pairing proxy (admin-only RBAC), konfigurasi runtime mode/URL bridge pada non-production demo, serta info nomor WA bot (`GET /api/v1/dashboard/whatsapp-live`).
- [x] Task 3: Permudah alur pengunjung baru (nomor WA belum terdaftar) sesuai opsi yang dipilih (auto-onboarding demo dari balasan nama toko / tombol 1-klik daftar & lanjutkan order di `/conversations`).
- [x] Task 4: Tambah panel **"WhatsApp Langsung (Live Demo)"** di Dashboard (`/settings` dan modal `Demo Booth` / `/conversations`): tampilkan status koneksi nyata, QR pairing untuk presenter, serta QR/link `wa.me` + contoh pesan untuk pengunjung booth.
- [x] Task 5: Buat skrip 1-perintah starter bridge + tunnel HTTPS gratis (`scripts/whatsapp_live.ps1` / `.sh` dengan `cloudflared` / Meta Cloud API setup) dan hubungkan ke `https://orderdesk-api-tau.vercel.app`.
- [x] Task 6: Tambah automated tests (unit & integration untuk authenticated bridge send/webhook forwarding, WhatsApp live status endpoint, dan quick-register visitor flow).
- [ ] Task 7 (in progress: automated & live checks passed 16 Dec 2026; pending presenter phone scan + real WhatsApp message): Verifikasi end-to-end dengan HP/WhatsApp nyata (kirim pesan dari WhatsApp asli -> masuk dashboard & Neon Postgres -> quotation terkirim ke WA asli -> balas `"Setuju"` -> Sales Order `ORD-...`), update `DEMO_GUIDE.md`, `PROGRESS.md`, dan `REFLECTION.md`.
