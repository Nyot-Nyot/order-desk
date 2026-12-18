# Phase 19: WhatsApp Resmi — Meta Embedded Signup (branch `dev`)

Catatan cabang: seluruh pekerjaan Phase 19 ada di branch `dev`. `main` = production (pameran sedang berjalan). Push ke production hanya setelah siap.

## Arsitektur

```
[Dashboard] --klik "Hubungkan WhatsApp Resmi"--> [Facebook JS SDK: requestEmbeddedSignup(config_id)]
     |                                                     |
     |                                                     v
     |                                        [Meta dialog: login FB + daftar bisnis + nomor]
     |                                                     |
     v                                                     v
[POST /integrations/whatsapp/meta/embedded-signup {code}] <-- code + waba_id
     |
     v
[Backend: code -> short token -> long token -> WABA -> phone_number_id]
     |
     v
[tenant_whatsapp_configs: mode=cloud, token, phone_number_id, app_secret]
     |
     v
[Webhook Meta (global callback) -> routing per phone_number_id (Phase 17) -> tenant]
```

Semua komponen routing per-tenant (Phase 17) sudah ada: resolver config per tenant,
webhook routing via `phone_number_id`, dan verify endpoint yang menerima token global.
Phase 19 hanya menambahkan jalur onboarding tanpa salin-tempel kredensial.

## Task Checklist

- [x] 19.1: Config Meta (`META_APP_ID`, `META_APP_SECRET`, `META_EMBEDDED_SIGNUP_CONFIG_ID`, versi Graph API) + property `meta_embedded_signup_enabled`.
- [x] 19.2: `MetaEmbeddedSignupService` — tukar `code` -> token short-lived -> long-lived -> WABA -> nomor telepon; simpan ke `tenant_whatsapp_configs` (mode cloud) + audit.
- [x] 19.3: Endpoint `GET /integrations/whatsapp/meta/config` (non-secret) + `POST /integrations/whatsapp/meta/embedded-signup` (RBAC manage).
- [x] 19.4: Frontend — loader Facebook JS SDK on-demand + tombol "Hubungkan WhatsApp Resmi" di panel WhatsApp (muncul hanya bila terkonfigurasi) + status terhubung.
- [x] 19.5: Test (5): alur exchange penuh (Graph API di-mock), guard konfigurasi, error Graph, endpoint config, route end-to-end.
- [ ] 19.6: Setup sisi Meta (PERLU AKUN USER — lihat panduan di bawah) + set env Vercel + uji end-to-end dengan nomor sungguhan.

## Panduan Setup Meta (untuk mengaktifkan fitur ini)

> Langkah persis di console Meta berubah sewaktu-waktu; ini alur intinya.
> Butuh: akun Facebook + Bisnis Meta (verifikasi bisnis direkomendasikan).

1. **Buat aplikasi** di https://developers.facebook.com/apps — tipe **Business**.
2. Tambahkan produk **WhatsApp** ke aplikasi.
3. **Embedded Signup** membutuhkan aplikasi **Tech Provider** (atau akses ESIM setara):
   - ajukan akses Tech Provider / "WhatsApp Business Solution Embedded Signup" di dashboard app;
   - buat **Embedded Signup configuration** → catat **config_id**.
4. **Webhook aplikasi** (sekali per aplikasi, berlaku semua tenant):
   - Callback URL: `https://orderdesk-api-tau.vercel.app/api/v1/webhooks/whatsapp`
   - Verify token: isi `WHATSAPP_VERIFY_TOKEN` di Vercel dengan token yang sama.
   - Subscribe field: `messages`.
5. **Set env Vercel** (production/preview): `META_APP_ID`, `META_APP_SECRET`,
   `META_EMBEDDED_SIGNUP_CONFIG_ID`, `WHATSAPP_VERIFY_TOKEN`.
6. Deploy → tombol **"Hubungkan WhatsApp Resmi"** muncul di Settings → panel WhatsApp.
   Owner klik → dialog Meta → nomor bisnis terhubung → pesan masuk otomatis.

## Batasan yang Diketahui (follow-up)

- Token yang disimpan adalah **long-lived user token** (~60 hari). Untuk produksi
  Serious: **System User token** permanen via Business Manager (butuh context bisnis
  per tenant) — follow-up setelah alur dasar terbukti end-to-end.
- Subscription webhook adalah level aplikasi (satu callback global) — routing tenant
  sudah ditangani via `phone_number_id`, jadi ini aman secara isolasi.
- Alur dialog Meta bergantung approval Tech Provider Meta; tanpa itu tombol tidak
  muncul (config endpoint melaporkan `enabled=false`).
