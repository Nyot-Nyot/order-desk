# Panduan Setup Meta WhatsApp Cloud API / Embedded Signup

Dokumen ini menjelaskan dua jalur menghubungkan OrderDesk ke WhatsApp **resmi**
(Meta Cloud API). Secret/credential spesifik deployment disimpan terpisah di
`docs/deployment/META_SETUP.local.md` (tidak di-commit).

Ringkasan kondisi OrderDesk (per 18 Dec 2026):

- Kode **Embedded Signup sudah jadi & ter-deploy** (Phase 19): backend
  `modules/integrations/meta/` + tombol "Hubungkan WhatsApp Resmi" di
  Settings → WhatsApp (muncul otomatis bila env Meta terisi).
- `WHATSAPP_VERIFY_TOKEN` production **sudah dipasang** (secret).
- Menunggu: `META_APP_ID`, `META_APP_SECRET`, dan (untuk Jalur B)
  `META_EMBEDDED_SIGNUP_CONFIG_ID`.

---

## Jalur A — Cloud API langsung (paling cepat, untuk toko sendiri)

Cocok untuk: menghubungkan **satu nomor bisnis sendiri** secepat mungkin.
Tidak butuh approval Tech Provider. Nomor uji langsung tersedia.

1. **Akun developer**: buat akun di https://developers.facebook.com (butuh akun Facebook).
2. **Buat aplikasi**: *Create App* → tipe **Business**.
3. **Tambah produk WhatsApp**: dashboard app → *Add Product* → **WhatsApp** → *Set Up*.
4. **Dapat nomor + token**:
   - Menu **WhatsApp → API Setup**: ada *test number* + *temporary access token*
     (berlaku ~24 jam) — cukup untuk uji coba hari itu juga.
   - Token permanen: di https://business.facebook.com buat **System User**
     (Admin) → *Generate new token* → centang permission
     `whatsapp_business_messaging` + `whatsapp_business_management` → salin token.
5. **Daftarkan webhook** (WhatsApp → **Configuration**):
   - Callback URL: `https://orderdesk-api-tau.vercel.app/api/v1/webhooks/whatsapp`
   - Verify token: salin dari `META_SETUP.local.md` → klik **Verify and Save**.
     (OrderDesk otomatis menerima challenge dengan token tersebut.)
   - **Callback fields**: subscribe **`messages`**.
6. **Hubungkan di OrderDesk**: dashboard → **Pengaturan → Status WhatsApp Langsung**
   → pilih mode **Meta Cloud API** → isi *Access Token* + *Phone Number ID*
   (keduanya ada di halaman API Setup) → **Simpan**.
7. **Uji**: nomor Anda harus didaftarkan sebagai *recipient* di halaman API Setup
   (mode development hanya melayani nomor yang terdaftar). Kirim
   `pesan beras premium 5 kg 2 karung` → balasan AI harus muncul.

> Mode development hanya melayani nomor yang terdaftar sebagai penerima/tes.
> Agar visitor pameran bisa chat, butuh mode production + verifikasi bisnis
> (lihat catatan di bawah), atau tetap gunakan bridge selama pameran.

---

## Jalur B — Tech Provider Embedded Signup (untuk banyak toko)

Cocok untuk: OrderDesk sebagai platform yang meng-onboarding **banyak bisnis**
setiap pemilik klik satu tombol. Proses approval Meta biasanya hitungan hari–minggu.

1. **Verifikasi bisnis** di https://business.facebook.com (dokumen usaha).
2. **Daftar program Tech Provider** (WhatsApp Business Solutions) untuk app Anda.
3. **Buat Embedded Signup configuration**:
   - Di app dashboard: *Tools / Use cases* → **Embedded Signup** (atau via
     *Facebook Login for Business*) → buat konfigurasi **WhatsApp Embedded Signup**.
   - Salin **config_id**.
4. **Minta app review** untuk permission:
   `whatsapp_business_messaging`, `whatsapp_business_management`,
   `business_management` (dapat akses live ke data semua bisnis yang onboarding).
5. **Isi env Vercel** (production):
   - `META_APP_ID` = App ID
   - `META_APP_SECRET` = App Secret (dashboard → App settings → Basic)
   - `META_EMBEDDED_SIGNUP_CONFIG_ID` = config_id
   - (`WHATSAPP_VERIFY_TOKEN` sudah terpasang; webhook global tetap satu URL +
     satu verify token untuk semua tenant — routing per tenant via `phone_number_id`.)
6. **Redeploy backend** (CLI Vercel) → tombol **"Hubungkan WhatsApp Resmi"**
   muncul di Settings → panel WhatsApp untuk owner/manager.
7. **Alur owner bisnis**: klik tombol → dialog Meta (login Facebook → pilih/buat
   portofolio bisnis → daftarkan nomor) → OrderDesk otomatis menukar kode
   menjadi token + `phone_number_id` per tenant → pesan pelanggan langsung
   masuk ke toko masing-masing.

---

## Catatan penting

- **Mode development vs production**: di mode development hanya nomor terdaftar
  yang bisa kirim/terima pesan. Visitor umum butuh mode production (verifikasi
  bisnis + app review selesai).
- **Harga Meta** (skema per-percakapan): pesan **masuk** dari pelanggan ke toko
  (*service conversation*) **gratis**; pesan **keluar** inisiatif toko (template)
  berbayar sesuai tarif Meta.
- **Versi Graph API**: default `v21.0` (env `META_GRAPH_API_VERSION` bila perlu
  dinaikkan).
- **Keamanan**: app secret per tenant tersimpan di DB (terenkripsi at rest oleh
  Neon); semua webhook ditandatangani HMAC dan diverifikasi; token bridge/Cloud
  tidak pernah dikembalikan oleh API (di-mask `***`).
- **Bridge vs resmi**: selama pameran, bridge demo tetap boleh dipakai untuk
  visitor; nomor resmi Cloud API dipakai untuk jalur bisnis production.
