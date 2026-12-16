# Phase 14 — Dashboard UI/UX Polish (`unslop`) (Analisis & Rencana)

Status: Planning — audit selesai, direction dituliskan, menunggu persetujuan sebelum edit

Tujuan phase ini: mengubah semua halaman dashboard dari UI yang tampak "AI-generated / vibecoded" menjadi antarmuka yang sengaja dirancang (designed interface), sesuai metode `unslop` (heydamir/unslop). Fitur, konten, dan urutan section tetap sama — yang berubah adalah setiap ukuran, warna, kata, dan gambar menjadi disengaja.

Metode: 9 pass dalam urutan — Spacing → Color → Icons → Copy → Type → Layout → Details → Visuals → Motion. Setiap pass selesai di seluruh layar sebelum pass berikutnya dimulai. Arahan (direction) diturunkan dari produk itu sendiri, bukan dari tren.

Halaman yang akan di-unslop (12 file page.tsx + komponen shared):

1. `/` — Activity & Audit Logs (activity/page.tsx)
2. `/approvals` — Persetujuan (approvals/page.tsx)
3. `/conversations` — Percakapan WhatsApp (conversations/page.tsx)
4. `/customers` — Pelanggan (customers/page.tsx)
5. `/exceptions` — Perlu Perhatian (exceptions/page.tsx)
6. `/login` — Masuk (login/page.tsx)
7. `/orders` — Pesanan Masuk (orders/page.tsx)
8. `/orders/[id]` — Detail Pesanan (orders/[id]/page.tsx)
9. `/products` — Produk (products/page.tsx)
10. `/quotations/[id]/print` — Cetak Penawaran (quotations/[id]/print/page.tsx)
11. `/settings` — Pengaturan (settings/page.tsx)
12. Komponen shared: AppShell, PageStates, StatusBadge, ConfirmDialog, DemoBoothModal, WhatsAppLivePanel

---

## 1. Audit — Tanda-tanda Slop yang Ditemukan (references/signs.md)

Satu baris per temuan dengan lokasinya.

### Copy & Type (slop paling banyak)

| # | Temuan | Lokasi |
|---|--------|--------|
| C1 | Judul halaman dan subtitle masih berbahasa Inggris di beberapa halaman ("Activity & Audit Logs", "Append-only traceability...") | activity/page.tsx |
| C2 | Teks modal detail pelanggan masih Inggris ("Not configured", "No orders recorded for this customer.", "Close", "Create Customer", "Save Changes", "Upload & Import", "Import Customers CSV", "Customer Code", "Customer Name", "WhatsApp Number", "Default Delivery Address", "Cancel") | customers/page.tsx |
| C3 | Banner sukses/gagal masih Inggris ("Approval granted and recorded in audit logs.", "Approval rejected and recorded in audit logs.") | approvals/page.tsx |
| C4 | Label modal setting masih campur bahasa Inggris ("Create Customer", "Edit Customer", "Customer Code", "Status", "Customer Name", "WhatsApp Number", "Default Delivery Address") | settings/page.tsx |
| C5 | Kata "AI assistant resumed" dalam chat terlihat seperti label sistem, bukan sapaan pelanggan | conversations/page.tsx |
| C6 | Beberapa label HeroUI tetap baku ("Search anything..." placeholder, "Close", "Close" tombol) | berbagai halaman |

### Warna (slop warna)

| # | Temuan | Lokasi |
|---|--------|--------|
| W1 | KPI cards di halaman Overview memakai bg-primary-50/bg-success-50/bg-warning-50/bg-danger-50 dengan ikon berwarna penuh — chrome terlalu berwarna, bersaing dengan konten | page.tsx (Overview) |
| W2 | Setiap kartu status pakai warna beda-beda (primary/success/warning/danger) dengan latar lembut — efek "glow chip" berlebihan | berbagai halaman via StatusBadge |
| W3 | Tombol aksi primer di setiap kartu pakai `border-primary/40 group-hover:shadow-md` — bayangan hover yang membingungkan | page.tsx (Overview) |

### Ikon (slop ikon)

| # | Temuan | Lokasi |
|---|--------|--------|
| I1 | Setiap kartu Overview pakai ikon berbeda (Inbox, CheckCircle2, Clock, AlertTriangle) dengan warna kartu masing-masing — ikon bertarif sendiri | page.tsx (Overview) |
| I2 | Avatar inisial "BS" sudah baik, tapi logo sidebar "OD" dalam lingkaran gradasi primer — logo mungkin perlu simplifikasi | AppShell.tsx |

### Layout

| # | Temuan | Lokasi |
|---|--------|--------|
| L1 | Halaman Overview punya 4 KPI cards sama lebar di satu baris — terlihat template statistik generik | page.tsx (Overview) |
| L2 | Banyak halaman menggunakan pola yang sama: Card + Tabel + Modal — konsisten, tapi padding card bervariasi (p-5, p-3.5, p-4) | berbagai halaman |
| L3 | Panel kanan "Order Context" di conversations terlalu padat dan bersaing dengan chat | conversations/page.tsx |

### Details

| # | Temuan | Lokasi |
|---|--------|--------|
| D1 | `humanizeSnakeCase` menampilkan status mentah seperti "waiting_for_customer" → "Waiting For Customer" di beberapa tempat — label sistem bocor ke permukaan | StatusBadge.tsx, berbagai halaman |
| D2 | Kode `ORD-TASK-*` dan UUID masih terlihat di beberapa lokasi detail | orders/[id]/page.tsx |
| D3 | QR data URL dan "bridge_secret" masih terlihat di Settings (sudah difix di API, tapi UI perlu pengecekan ulang) | settings/page.tsx, WhatsAppLivePanel.tsx |

### Motion

| # | Temuan | Lokasi |
|---|--------|--------|
| M1 | `group-hover:border-primary/40 group-hover:shadow-md` di KPI cards — efek hover yang berlebihan | page.tsx (Overview) |
| M2 | Polling otomatis 5 detik di conversations — baik, tapi indikatornya ("Otomatis 5 dtk") bisa lebih diam | conversations/page.tsx |

---

## 2. Direction (5 baris, diturunkan dari produk)

- **Product.** OrderDesk adalah sistem operasional order B2B untuk toko dan distributor: obrolan WhatsApp pelanggan berubah menjadi draft pesanan, penawaran Rupiah, dan faktur penjualan, dengan catatan setiap langkah untukOperator toko.
- **Character.** `calm, exact, a little warm` — tenang, tepat, sedikit hangat. Tidak ada kata seperti clean, modern, sleek, minimal, premium.
- **World.** Meja kasir toko grosir: kertas terima, stempel, buku besar (ledger), dan mesin hitung. Neutran berbahan kertas, aksen dari tinta hitam dan merah toko, bukan warna neon perangkat lunak.
- **Moments.** (1) Kartu statistik utama di Overview yang menunjukkan satu angka toko dengan jelas, (2) pratinjau pesanan di detail yang terlihat seperti struk pesanan asli (baris item, jumlah, total), bukan kartu statistik generik.
- **Signature.** Titik status kecil (live dot) di samping nomor WhatsApp aktif dan label "terhubung" — satu detail konsisten di semua halaman, tidak ada lain.

---

## 3. Task Checklist (9 pass, per halaman)

Semua task dilakukan menurut urutan pass di bawah. Setiap pass selesai di semua 12 lokasi sebelum pass berikutnya.

### Pass 1 — Spacing (4px grid, grouping, alignment)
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

### Pass 2 — Color (satu ramuan netral, satu aksen, tanpa gradasi/glow)
- [ ] Task P2.1–P2.12: Sama seperti P1, untuk warna

### Pass 3 — Icons (satu set lucide, ukuran & stroke seragam, tidak ada ikon sendiri berwarna)
- [ ] Task P3.1–P3.12: Sama seperti P1, untuk ikon

### Pass 4 — Copy (Bahasa Indonesia, judul yang hanya cocok untuk produk ini, tanpa seru, tanpa kata kido)
- [ ] Task P4.1–P4.12: Sama seperti P1, untuk copy

### Pass 5 — Type (satu family, dua bobot, huruf pertama besar saja, tabular-nums)
- [ ] Task P5.1–P5.12: Sama seperti P1, untuk tipografi

### Pass 6 — Layout (proporsi aplikasi, sidebar 240–280, konten fluid, satu aksi primer)
- [ ] Task P6.1–P6.12: Sama seperti P1, untuk layout

### Pass 7 — Details (radius bersarang, teks hitungan netral, keycaps, tidak ada glows/pills)
- [ ] Task P7.1–P7.12: Sama seperti P1, untuk detail

### Pass 8 — Visuals (dekorasi hilang, momen dari produk sendiri, tidak ada gambaran hias)
- [ ] Task P8.1–P8.12: Sama seperti P1, untuk visual

### Pass 9 — Motion (hilangkan animasi loop, hover cepat, satu easing)
- [ ] Task P9.1–P9.12: Sama seperti P1, untuk gerakan

### Paket akhir
- [ ] Task P10: Uji `npm run test`, `npm run typecheck`, `npm run lint`, `npm run build` di frontend
- [ ] Task P11: Verifikasi browser semua 12 halaman (0 error konsol, 0 request gagal)
- [ ] Task P12: Commit semua perubahan, update `PROGRESS.md` & `REFLECTION.md`

---

## 4. Definisi Selesai (Definition of Done)

- Pengunjung booth dapat menyebut dalam satu kalimat apa yang ditampilkan setiap layar, tanpa istilah teknis (tidak ada `ORD-TASK`, UUID, atau `waiting_for_customer` di permukaan utama).
- Setiap ukuran jarak ada pada skala 4px; hal yang sama berukuran sama.
- Chrome (navigasi, tombol, teks) netral dengan satu aksen; tidak ada gradasi, teks gradasi, glow, atau neon border.
- Setiap ikon berasal dari satu set (lucide), ukuran & stroke seragam.
- Semua copy Bahasa Indonesia, judul hanya cocok untuk OrderDesk, tidak ada kata seru.
- Semua 12 halaman + komponen shared telah melalui 9 pass.
- Frontend `test`/`typecheck`/`lint`/`build` lulus; verifikasi browser 0 error konsol.
- `PROGRESS.md` & `REFLECTION.md` diperbarui.

---

## 5. Yang Masih Butuh Tindakan User

- **Persetujuan direction dan audit di atas** sebelum edit dimulai (metode `unslop` langkah 4). Jika arahan disetujui, saya mulai dari Pass 1 (Spacing) halaman `/` (Overview).
- Jika ingin menambahkan atau mengurangi halaman dari daftar 12 di atas, sampaikan sekarang.

---

Catatan: Phase 13 (WhatsApp nyata) masih menunggu scan QR pairing HP fisik oleh presenter — tidak terpengaruh oleh phase ini.
