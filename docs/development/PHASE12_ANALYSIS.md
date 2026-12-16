# Phase 12 — Booth Demo Readiness, Human-Friendly UX, and Public Deployment (Analisis)

Status: Planned (belum diimplementasikan)

Tujuan phase ini: membuat OrderDesk **benar-benar siap dipamerkan di booth** —
bisa dibuka dari internet (bukan laptop lokal), alur WhatsApp-nya terasa nyata,
dan tampilan/copy-nya bisa dipahami pengunjung awam tanpa istilah teknis/kode internal.

Konteks: Phase 1–11 sudah menutup MVP fungsional, hardening, dan jalur deploy.
Namun untuk demo pameran masih ada tiga celah besar: (1) **bahasa/copy produk masih
teknis dan bocor kode internal**, (2) **fitur inti percakapan belum "ramah manusia"**
saat kasus ambigu/gagal match, (3) **belum ada deployment publik yang benar-benar jalan**
dan jalur demo WhatsApp belum dipilih/dioperasionalkan end-to-end.

---

## 1. Gap yang Terlihat Nyata (berdasarkan audit kode)

### 1.1 Copy/UX masih teknis (bukan bahasa pengunjung)

| Bukti kode | Masalah | Dampak booth |
|---|---|---|
| `frontend/src/app/login/page.tsx` ("Operator Sign In", "RBAC", "Staff, Manager & Owner access") | Bahasa operator/sistem, bukan nilai produk | Pengunjung tidak paham ini aplikasi apa |
| `frontend/src/components/StatusBadge.tsx` + `humanizeSnakeCase` menampilkan `waiting_for_customer`, `human_takeover`, `requires_human_review` apa adanya | Status internal diekspos mentah | Tampilan terlihat seperti debug/admin tool |
| `frontend/src/app/orders/[id]/page.tsx` kolom "REQUESTED / MATCHED SKU", label "SKU (optional)", `ORD-TASK-*`, "Unidentified Customer" | Kode internal/SKU tampil ke alur order | Pengunjung bingung; "SKU" tidak dikenal pemilik toko |
| `frontend/src/app/products/page.tsx` "Authoritative SKUs...", "Filter catalog by SKU..." | Istilah katalog teknis | Cocok untuk operator internal, bukan demo |
| `frontend/src/app/conversations/page.tsx` "Take Over", "Human Takeover", menampilkan nomor/ID thread mentah | Bahasa campur & teknis | Cerita demo tidak mulus |
| `frontend/src/app/page.tsx`, `exceptions/page.tsx`, `orders/page.tsx` menampilkan "Unidentified Customer" / ID task | Identitas kosong jadi teknis | Terlihat belum matang |

**Prinsip perbaikan:** tampilan demo/operator memakai Bahasa Indonesia yang jelas;
kode internal (SKU, UUID, `ORD-TASK`, status enum) hanya di tampilan detail "advanced"
/ tooltip / log audit, bukan di permukaan utama.

### 1.2 Fitur inti percakapan belum ramah manusia (paling penting)

| Bukti kode | Masalah | Dampak demo |
|---|---|---|
| `modules/orders/application/services.py` menghasilkan alasan seperti `"Ambiguous product 'beras'; candidates: BR001, BR002, ..."` dan `"SKU '...' was not found"` | Mesin mengirim kode SKU / daftar kode ke logika klarifikasi | Pelanggan WhatsApp tidak tahu BR001 itu apa; diminta konfirmasi yang mustahil dijawab |
| `modules/agent/infrastructure/mock_provider.py` membangun klarifikasi sebagai bullet daftar `issues` mentah (`generate_clarification`) | Template klarifikasi generik + bocor isi issue teknis | Pesan ke customer terasa seperti error log |
| `modules/agent/application/services.py` / `modules/workflows/application/services.py` meneruskan `issues` mentah ke AI clarification | Tidak ada "humanization layer" antara validasi engine dan pesan customer | Semua error engine berisiko bocor ke WhatsApp |
| `modules/messaging/application/services.py` quotation memakai format internal (`quotation_number`, `IDR ...`) dan konfirmasi "Balas 'Setuju'..." sudah oke tapi masih kaku | Format pesan belum dipoles untuk demo | Kurang meyakinkan sebagai produk jadi |
| `scripts/seed_demo.py` seed produk dengan nama generik (`Beras Premium 5 kg` dsb.) tapi juga membuat alias ambigu ("beras premium", "minyak 1 liter" duplikat pola) — bagus untuk test, tapi skenario demo harus dikurasi | Demo bisa jatuh ke kasus ambigu yang justru memperlihatkan kelemahan copy | Risiko demo gagal di depan pengunjung |

**Prinsip perbaikan:** engine tetap deterministik (boleh simpan alasan teknis di audit/log),
tapi **pesan ke pelanggan** harus melalui formatter manusiawi:
- ambigu → tawarkan pilihan nama produk yang bisa dipahami ("Maksud Bapak/Ibu:
  1) Beras Premium 5 kg, 2) Beras Medium 5 kg?") TANPA kode SKU.
- stok kurang → sebutkan nama produk + jumlah tersedia dalam satuan yang dimengerti.
- produk tidak ketemu → minta sebutkan nama/ukuran/kemasan, beri contoh.
- customer tidak dikenal → sapa ramah + minta nama/toko (bukan "Unknown customer WhatsApp number").
- konfirmasi → ringkas jelas, tombol/keyword mudah.

### 1.3 Deployment publik belum real (belum "bisa demo di depan pengunjung")

| Bukti | Masalah |
|---|---|
| Tidak ada `vercel.json` / config deploy frontend-backend terpisah; stack butuh FastAPI + Celery worker + Celery Beat + Redis + Postgres + bridge (`docker-compose.yml`) | **Tidak bisa full-stack di Vercel.** Vercel hanya cocok untuk frontend Next.js |
| `NEXT_PUBLIC_API_BASE_URL` di-inline saat build (`frontend/src/lib/api.ts`, Dockerfile) | Frontend harus di-build ulang saat URL API berubah |
| `docs/deployment/FREE_DEPLOYMENT.md` baru runbook; belum ada bukti deploy aktif | Belum ada URL publik yang bisa dibuka pengunjung |
| WhatsApp bridge = demo-only, belum pernah dipasangkan ke HP nyata di env ini; Cloud API butuh kredensial Meta | Jalur "WhatsApp asli" belum terbukti end-to-end |
| Docker tidak tersedia di workstation ini (dari catatan Phase 11) | Belum ada smoke test stack container nyata |

**Realitas free-tier yang jujur:**
- **Vercel**: bisa host *frontend saja* (gratis). Backend Python + worker + Redis + Postgres + bridge tidak jalan di Vercel.
- **Paling sederhana & gratis untuk full stack**: 1 VM Oracle Cloud Always Free menjalankan `docker compose` (sesuai runbook Phase 11). Ini yang paling bisa diandalkan untuk booth.
- **Alternatif split (lebih rapuh, banyak limit free tier):** Vercel (frontend) + Render/Railway/Fly free (API) + Upstash Redis free + Neon/Supabase Postgres free + bridge di VM kecil. Masalah: free web services tidur/cold start, worker/beat sering tidak tersedia di free tier, bridge butuh proses persisten + storage sesi.
- **Pilihan paling aman untuk booth:** deploy full stack di Oracle VM + siapkan **mode demo simulasi WhatsApp di dashboard** sebagai fallback bila sinyal/HP/bridge bermasalah.

### 1.4 Celah kesiapan demo (operasional)

- Belum ada tombol **"Simulasikan pesan WhatsApp masuk"** di dashboard (demo tetap jalan walau tanpa HP).
- Belum ada **reset/demo data refresh** satu klik yang aman.
- Belum ada **health/status banner** (API/bridge/worker) yang mudah dibaca.
- Seed demo punya kasus "WhatsApp conflict" / stale stock yang bagus untuk QA, tapi bisa membingungkan kalau muncul saat demo utama.
- Nomor/order IDs (`ORD-TASK-*`, UUID di URL) masih terlihat; untuk demo boleh tetap di URL tapi label utama harus nama/nomor yang ramah.

---

## 2. Keputusan yang Disarankan

1. **Pisahkan "alasan mesin" dari "pesan pelanggan".** Simpan reason teknis di
   `validation_reasons`/audit; buat formatter pesan customer-facing (Bahasa Indonesia,
   tanpa SKU/kode enum). Engine deterministik tidak berubah.
2. **Satu skenario demo utama yang dikurasi.** Skenario happy-path harus memakai data
   yang pasti match (nama produk jelas, stok aman, nomor dikenal). Kasus ambigu/stok habis
   jadi skenario cadangan yang juga punya copy yang manusiawi.
3. **Deploy target utama: Oracle Cloud Always Free VM + Docker Compose.** Ini satu-satunya
   jalur gratis yang menampung seluruh stack (API, worker, scheduler, Postgres, Redis,
   Caddy TLS, bridge) dengan perilaku sama seperti lokal.
4. **Frontend boleh ke Vercel hanya jika backend publik sudah stabil.** Vercel dipakai
   sebagai opsi tampilan depan; bukan solusi full-stack. Jangan menjanjikan "full stack di Vercel".
5. **Fallback demo wajib ada:** panel simulasi WhatsApp di dashboard (memanggil endpoint intake
   internal/demo) supaya demo tetap jalan tanpa HP/Meta/bridge.
6. **Jangan pakai bridge untuk klaim produksi.** Tetap label "jalur demo". Produksi = Meta Cloud API.

---

## 3. Task Checklist (Phase 12)

### A. Human-friendly conversation (inti)
- [ ] Task 1: Tambah layer "customer message formatter" — ubah alasan validasi teknis
  (ambiguous candidates/SKU/not found/stock source unavailable) menjadi pesan Bahasa Indonesia
  yang menyebut **nama produk** dan pilihan yang bisa dibalas; tanpa kode SKU/enum.
- [ ] Task 2: Rapikan pesan quotation/konfirmasi/clarification di WhatsApp (sapaan nama toko,
  format rupiah, instruksi balas yang jelas, tanpa ID internal yang tidak perlu).
- [ ] Task 3: Perbaiki alur "nomor tidak dikenal / konflik customer" menjadi pesan ramah
  (minta identitas toko) + tampilkan status ramah di dashboard.

### B. Human-friendly dashboard copy
- [ ] Task 4: Audit & ganti copy teknis di halaman utama (login, overview, orders, order detail,
  conversations, exceptions, products, customers, settings) ke Bahasa Indonesia yang ramah.
  Sembunyikan SKU/UUID/ORD-TASK dari tampilan utama; pindah ke detail teknis yang bisa dibuka.
- [ ] Task 5: Peta status internal → label manusia (mis. "Menunggu balasan pelanggan",
  "Butuh persetujuan", "Ditangani admin") dengan warna/ikon konsisten.
- [ ] Task 6: Tambah mode "Demo Booth" di dashboard: tombol simulasi pesan WhatsApp masuk,
  reset data demo aman, dan indikator status sistem (API/worker/bridge).

### C. Public deployment (gratis, langsung dideploy ke URL publik)
- [ ] Task 7: Siapkan konfigurasi deploy backend gratis untuk demo (`render.yaml` / Docker profile Render Free + Supabase Postgres pooler, serta profil Oracle Always Free Docker Compose), lalu **deploy Backend FastAPI ke hosting gratis** (Render Free tanpa kartu kredit atau VPS gratis) + set env vars & DB migration hingga `/health/ready` aktif di URL publik.
- [ ] Task 8: Konfigurasikan dan **deploy Frontend Next.js + HeroUI ke Vercel Hobby Free (atau Netlify Free)** yang terhubung ke URL Backend publik (`NEXT_PUBLIC_API_BASE_URL` + `CORS_ORIGINS`), tanpa meminta user men-deploy manual.
- [ ] Task 9: Verifikasi end-to-end di URL publik live (frontend + backend): login, dashboard, simulasi WhatsApp masuk, order → quotation → konfirmasi → sales order; (opsional) WhatsApp bridge pairing bila dijalankan di VPS.

### D. Demo packaging
- [ ] Task 10: Kurasi seed/demo script "happy path" + skrip cadangan (ambigu/stok kurang)
  dengan pesan yang sudah manusiawi; update `DEMO_GUIDE.md`.
- [ ] Task 11: Final verification + update `PROGRESS.md` / `REFLECTION.md`.

---

## 4. Yang Tetap Butuh Tindakan User (tidak bisa diotomasi kode)

1. **Akun Oracle Cloud Always Free** (atau VPS gratis lain) + buka port 80/443.
2. **Domain/subdomain** (opsional tapi disarankan untuk HTTPS/Caddy; bisa pakai IP publik dulu).
3. **Akun Vercel** (gratis) jika ingin frontend di Vercel.
4. **Nomor WhatsApp** untuk pairing bridge (demo-only) atau **Meta Cloud API** credentials
   (token/phone_number_id/app_secret/verify_token) untuk jalur produksi.
5. Keputusan: demo booth pakai **simulasi dashboard** saja, **bridge + HP**, atau **Meta Cloud API**.

---

## 5. Definition of Done (Phase 12)

- Pengunjung bisa membuka URL publik dan memahami alur tanpa penjelasan istilah teknis.
- Pesan WhatsApp ke pelanggan tidak mengandung SKU/kode internal/enum.
- Skenario demo utama (pesan order → quotation → konfirmasi) berhasil di environment publik.
- Ada fallback demo yang tetap jalan tanpa WhatsApp eksternal.
- `PROGRESS.md` / `REFLECTION.md` / runbook diperbarui dengan URL & langkah aktual.
