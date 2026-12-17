# Phase 16: Self-Registration Owner + WhatsApp Self-Setup

## Masalah yang Diperbaiki
- Hanya ada satu akun pemilik bisnis (demo). Pemilik bisnis baru tidak bisa daftar sendiri.
- WhatsApp nyata butuh script (`whatsapp_live.ps1` + tunnel) — tidak layak untuk pemilik bisnis biasa.

## Task Checklist

- [x] Task 1: Backend `POST /api/v1/auth/register` — buat akun owner baru + auto-login (non-production), + test
- [x] Task 2: Frontend halaman `/register` + `api.register` + `auth.register` + tautan dari login
- [ ] Task 3: Backend runtime WhatsApp — simpan kredensial Meta Cloud (token, phone_number_id, app_secret, verify_token) dengan masking, + test
- [ ] Task 4: Frontend panel WhatsApp mode Cloud — form kredensial Meta + panduan webhook, tanpa script
- [ ] Task 5: Verifikasi penuh — pytest terkait, lint, typecheck, test, build frontend
- [ ] Task 6: Deploy frontend + backend ke Vercel, commit, update PROGRESS/REFLECTION

## Keputusan
- Jalur WhatsApp mandiri tanpa script = **Meta Cloud API resmi** (kredensial dimasukkan pemilik bisnis sendiri di Settings). Jalur web-bridge QR tetap ada untuk demo booth.
- Register publik dibatasi di luar `production` (konsisten dengan batasan demo yang sudah ada); di production pendaftaran dilakukan admin.
- Multi-tenancy penuh (isolasi data per owner) di luar scope fase ini: semua owner saat ini berbagi data toko yang sama seperti akun demo. Dicatat sebagai follow-up.
