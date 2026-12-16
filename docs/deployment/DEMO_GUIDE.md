# OrderDesk — Demo Guide

A 10-minute, scripted walkthrough of OrderDesk using **real WhatsApp messages**
on a phone. Follow the steps in order; every step states what you type, what
you click, and what the audience should see.

---

## 0. Before the demo (5 minutes)

### 0.1 Start the stack

On the demo laptop:

```bash
cd orderdesk
./scripts/demo_up.sh          # Windows: .\scripts\demo_up.ps1
```

Expected output ends with:

```
  Dashboard : http://127.0.0.1:3000
  API       : http://127.0.0.1:8000/api/v1
  Login     : owner@orderdesk.demo / demo123
```

Open <http://127.0.0.1:3000> in Chrome and sign in with
`owner@orderdesk.demo` / `demo123`.

### 0.2 Pair the phone (optional but recommended)

The offline mock already shows the full conversation flow in the dashboard.
To demo with a **real phone**, start the bridge and open the pairing page:

```bash
docker compose --profile whatsapp-bridge up -d bridge
```

Open <http://127.0.0.1:8787/pairing> in a browser — it shows a scannable QR
code — then on the phone go to **WhatsApp → Linked devices → Link a device** and
scan it. Confirm the link:

```bash
curl -s http://127.0.0.1:8787/health
# {"status":"connected","connected":true,"phone":"62812..."}
```

Restart the demo with the bridge transport:

```bash
./scripts/demo_up.sh --down
./scripts/demo_up.sh --bridge
```

> **Tip:** send the demo messages from a *different* phone (a colleague's or a
> spare SIM) so the audience sees both sides of the conversation.

### 0.3 Optional: open the dashboard in a second window

Open these in two browser windows side by side:

- <http://127.0.0.1:3000/conversations> — the WhatsApp inbox
- <http://127.0.0.1:3000/orders> — the order pipeline

### 0.4 Built-in Mode Demo Booth & WhatsApp Nyata (Live Public URL)

Di dashboard live (<https://orderdesk-web.vercel.app>), presenter dapat memilih dua mode demo:

1. **Simulasi Cepat (Tanpa HP / Saat Sinyal Bermasalah):**
   - Klik tombol **Simulasi Chat WA** di halaman **Ringkasan Operasional** (`/`) atau **Percakapan WA** (`/conversations`).
   - Pilih pengirim preset (**Toko Makmur**, **Toko Jaya**, **Toko Sinar**, atau **Nomor Baru**), klik skenario cepat atau ketik pesan order bebas, lalu klik **Kirim Simulasi WhatsApp**.
   - Gunakan tombol **Reset Data Demo** kapan saja untuk mengembalikan dataset demo ke kondisi awal.

2. **WhatsApp Nyata Langsung dari HP Pengunjung (Live Bridge + Vercel):**
   - Jalankan skrip 1-perintah di laptop demo:
     ```powershell
     .\scripts\whatsapp_live.ps1 -AutoConfigure
     # Linux/macOS: AUTO_CONFIGURE=1 ./scripts/whatsapp_live.sh
     ```
   - Skrip menyalakan `apps/whatsapp-bridge` (dilindungi `X-Bridge-Secret`) + Cloudflare Quick Tunnel HTTPS dan otomatis menghubungkannya ke `https://orderdesk-api-tau.vercel.app`.
   - Buka **Pengaturan** (`/settings`) → **WhatsApp Langsung (Live Demo Bridge)** (atau tab **WhatsApp Nyata (HP)** di modal **Simulasi Chat WA**), lalu scan **QR Code** dengan HP WhatsApp demo (`WhatsApp → Perangkat Tertaut → Tautkan Perangkat`).
   - Pengunjung booth dapat langsung memindai / klik tautan `wa.me` dan mengirim pesan seperti:
     - `"Halo, pesan Beras Premium 5 kg 2 karung"` → jika nomor baru, balas `"Nama Toko: Toko Uji"` → penawaran Rupiah otomatis dikirim ke WhatsApp mereka → balas `"Setuju"` untuk langsung menerbitkan Sales Order.
   - Admin juga bisa mengklik **Daftarkan & Proses Order** langsung di panel kanan `/conversations` untuk mendaftarkan pengunjung baru dalam 1 klik.
   - **Normal sebelum skrip dijalankan:** panel WhatsApp Langsung menampilkan status **offline** dan `bridge_url` masih `http://localhost:8787`, dengan pesan penjelasan bahwa URL localhost tidak bisa dijangkau backend cloud. Itu wajar — Vercel (cloud) tidak bisa menjangkau `localhost` laptop Anda. Status baru berubah jadi **terhubung** setelah `whatsapp_live.ps1 -AutoConfigure` berjalan dan HP demo selesai di-scan.
   - **Fallback tunnel otomatis:** di jaringan tertentu hostname Cloudflare Quick Tunnel tidak pernah terbit di DNS (NXDOMAIN berulang, hanya 1 koneksi tunnel terdaftar). Dalam kasus itu skrip otomatis beralih ke tunnel SSH gratis Serveo (`…serveousercontent.com`), menunggu sampai URL publiknya benar-benar terjangkau, baru mendaftarkannya ke backend — lalu memverifikasi `bridge_reachable=true` dari backend. Mengisi secret saja **tidak cukup**: URL publik dan secret harus sama-sama berasal dari sesi skrip yang sama (panel Settings sekarang memberi peringatan bila URL masih localhost).
   - **Keamanan sesi demo:** setiap menjalankan skrip, secret bridge baru dibuat otomatis dan dikirim ke backend — secret lama (termasuk yang sempat tampil di tabel Settings sebelum diperbaiki) otomatis tidak berlaku lagi. Halaman Settings sekarang hanya menampilkan `bridge_secret: "***"`. **Jangan bagikan URL tunnel** (`trycloudflare.com`) ke publik: halaman `/pairing` di URL itu menampilkan QR yang bisa di-scan siapa pun yang tahu URL-nya.

### 0.5 Status verifikasi terakhir (16 Desember 2026)

Sudah terverifikasi otomatis & live (tanpa HP):

- Backend: `ruff` bersih, `mypy` bersih (208 file), `pytest` **186 passed** (termasuk test masking secret bridge).
- Frontend: `npm test` 7 passed, `typecheck` + `lint` + `build` bersih.
- Bridge: `npm test` 7 passed; smoke-test lokal dengan secret aktif — `GET /health` → `awaiting_pairing` + QR tersedia, `POST /send` tanpa secret → **401**, dengan secret tapi belum pairing → **503**, `GET /qr.png` tanpa secret → **401**, dengan secret → **200 image/png**.
- Live (Vercel + Neon): `/health/ready` → `database: ok`, login Owner di <https://orderdesk-web.vercel.app> berhasil, panel **WhatsApp Langsung** di `/settings` tampil tanpa error konsol, endpoint `whatsapp-live` menolak request tanpa login (**401**), dan **perbaikan masking secret sudah terdeploy** (`bridge_secret` tampil `***`, secret tersimpan tetap utuh).

**Tersisa satu langkah yang hanya bisa dilakukan manusia** (butuh HP fisik Anda):

1. Di laptop demo jalankan `.\scripts\whatsapp_live.ps1 -AutoConfigure`.
2. Scan QR pairing dengan HP demo (WhatsApp → Perangkat Tertaut → Tautkan Perangkat), tunggu panel WhatsApp Langsung berubah jadi **terhubung**.
3. Dari HP **lain** (nomor pengunjung), kirim `Pesan Beras Premium 5 kg 2 karung` ke nomor HP demo, balas `Nama Toko: Toko Uji` bila diminta, lalu balas `Setuju`.
4. Pastikan quotation masuk ke WhatsApp pengunjung dan Sales Order muncul di `/orders`. Setelah itu Phase 13 Task 7 boleh ditandai selesai.

---

## 1. The 10-minute script

### Act 1 — A customer orders by WhatsApp (3 minutes)

**You (on WhatsApp or Demo Booth) send:**

```
Pesan Beras Premium 5 kg 3 karung
```

**What happens (narrate it):**

1. The webhook lands, the message is persisted, and the AI interpreter resolves
   *"Beras Premium 5 kg"* to the product catalog and *"3 karung"* to the selling
   unit.
2. The stock is checked against live inventory — stale or insufficient stock
   raises a friendly Indonesian clarification asking by product name (without exposing internal SKU codes).
3. A human-friendly quotation is generated and sent back **as a WhatsApp message**.

**You receive:**

```
Halo Toko Makmur,
Berikut ringkasan penawaran pesanan Anda:

1. Beras Premium 5 kg — 3 karung (× Rp 125.000) = Rp 375.000

Total Pesanan: Rp 375.000
Apakah rincian ini sudah sesuai?
Balas 'Setuju' untuk langsung memproses pesanan, atau beri tahu jika ingin mengubah jumlah/produk.
(Ref. Penawaran: QT-ORD-...)
```

**Show in the dashboard (window 2):** the conversation appears in
`/conversations` (*Percakapan WA*), the order in `/orders` shows status *Menunggu Balasan Pelanggan*.

### Act 2 — The customer confirms (1 minute)

**You send:**

```
YA KONFIRMASI
```

**What happens:** the quotation is confirmed, a sales order is created, stock is
reserved, and an order confirmation is sent back.

**Show in the dashboard:** the order moves to *approved / sales order created*;
open the order detail to show the line items, the reservation, and the audit
trail.

### Act 3 — The customer changes their mind (2 minutes)

**You send:**

```
Ubah jadi 5 karung ya
```

**What happens:** the agent asks for confirmation of the changed quantity
instead of silently editing the order.

**You receive:**

```
Baik, jumlah pesanan Beras Premium 5 kg diubah menjadi 5 karung.
Total terbaru: Rp 1.625.000
Balas 'Setuju' untuk mengonfirmasi perubahan ini.
```

**You send:**

```
Setuju
```

**Show:** the quotation is re-issued with a new version; the old one stays in
the audit log. This demonstrates *no silent mutation* of a confirmed order.

### Act 4 — An unclear or ambiguous order becomes a friendly clarification (2 minutes)

**Backup script A (produk ambigu — bebas kode SKU):**
Send `Bang, pesan minyak kuning 2 dus` from **Toko Jaya (`6281234567892`)**.
OrderDesk responds with product names (`1) Minyak Goreng 1 L, 2) Minyak Goreng 2 L`) — never raw SKU codes.

**Backup script B (stok terbatas):**
Send `Pesan gula pasir 10 sak` from **Toko Sinar (`6281234567893`)**.
OrderDesk politely informs available stock (`6 sak`) and asks whether to proceed.

**You send (unclear request):**

```
minta hampir sama kayak kemarin dong, yang lebih banyak dikit
```

**What happens:** the interpreter cannot resolve the intent, so the workflow
parks in *Menunggu Balasan Pelanggan* and asks a polite clarification question.

**Show in the dashboard:** `/exceptions` (*Perlu Perhatian*) lists the open item with a clear suggested next step, and `/approvals` (*Persetujuan*) shows what a manager decides.

### Act 5 — Approval and automation policy (1 minute)

**Show in the dashboard:**

1. `/approvals` — open a pending order. Orders below the auto-approval limit
   (`AUTO_APPROVE_MAX_TOTAL`) are approved automatically; larger ones wait for
   a manager.
2. `/settings` — show the automation policies and the user list. Add a user to
   demonstrate role-based access control.

### Act 6 — Operational overview (1 minute)

**Show in the dashboard:**

1. `/activity` — the append-only audit log: every interpretation, price
   lookup, approval, and outbound message with its timestamp and actor.
2. `/products` and `/customers` — the master data the interpreter relies on.
3. `/customers` — open the customer record to show the identified WhatsApp
   number, price list, and order history.

### Act 7 — The close (30 seconds)

State the three differentiators:

> 1. **Deterministic.** The same message always produces the same order — no
>    free-form guessing about prices or stock.
> 2. **Durable.** Every step is persisted and replayable; the customer can
>    reply hours later and the workflow resumes exactly where it stopped.
> 3. **Auditable.** Every decision is recorded with who did it and why.

---

## 2. Backup plan (when the demo breaks)

| Situation | What to do |
|---|---|
| WhatsApp is not connected | Continue with the dashboard simulation: `/conversations` has a message composer that posts to the same webhook endpoint. |
| The phone has no signal | Use the dashboard composer. |
| The API crashed | `./scripts/demo_up.sh` again (the SQLite demo data is idempotent). |
| The database looks empty | `./scripts/demo_up.sh` re-seeds automatically. |
| The frontend did not start | `cd frontend && npm install && npm run dev` — the API alone still serves the webhook. |

### 2.1 Scripted fallback (no phone needed)

Two helper scripts drive the very same webhook endpoint that the bridge uses, so
the demo can be rehearsed without a phone:

```bash
# Act 1: a customer places an order
uv run python scripts/send_demo_message.py "Pesan Beras Premium 5 kg 3 karung"

# Act 2: the customer confirms
uv run python scripts/send_demo_message.py "YA KONFIRMASI"

# Inspect what the agent replied
uv run python scripts/show_conversation.py 6281234567890
```

`send_demo_message.py` accepts the message text and (optionally) the sender
number as the second argument, so you can act as several different customers.

---

## 3. Reset the demo data

```bash
./scripts/demo_up.sh --down
rm -f orderdesk_demo.db
./scripts/demo_up.sh
```

The seeder is idempotent, so a restart is usually enough — deleting the file is
only needed when the demo data itself should be pristine.

---

## 4. Demo cheat sheet

| Customer message | Expected agent behaviour |
|---|---|
| `Pesan Beras Premium 5 kg 3 karung` | Valid order → quotation with price and total |
| `YA KONFIRMASI` / `Setuju` | Confirms the quotation → creates the sales order |
| `Ubah jadi 5 karung ya` | Requests confirmation of the changed quantity |
| `minta hampir sama kayak kemarin` | Clarification / exception, no order |
| `cek stok minyak goreng` | Stock question, no order |
| `terima kasih` | Closing message, no order |

Dashboard pages worth showing: `/orders`, `/conversations`, `/approvals`,
`/exceptions`, `/activity`, `/products`, `/customers`, `/settings`.
