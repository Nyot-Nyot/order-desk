# Phase 18: Kemampuan AI Agent — Percakapan End-to-End + Gate Intent

Permintaan user (18 Dec 2026):
1. AI agent menangani pesanan dari chat pertama, pesan barang, pengiriman, sampai barang diterima.
2. Agent HANYA membalas chat dengan intent jelas untuk memesan; chat pribadi dan chat grup tidak dibalas.
3. Gunakan model Qwen 35B-A3B dari API user.

## Temuan pra-implementasi
- Production `AI_PROVIDER="mock"` — agent live memakai provider deterministik, bukan LLM.
- API user = Neon AI Gateway (OpenAI-compatible) di `NEON_AI_GATEWAY_BASE_URL` + `NEON_AI_GATEWAY_TOKEN`.
- **Blocker user**: (a) model "Qwen 35B-A3B" tidak ada di gateway (tersedia: `qwen3-next-80b-a3b-instruct`, `qwen35-122b-a10b`, dll.); (b) chat completion returns 403 "AI Gateway is not enabled on this account's current plan" — perlu aktivasi plan di Neon Billing.
- Bridge sudah memfilter chat grup (`@g.us`/`@broadcast`/`@newsletter` tidak diteruskan); Cloud API Meta tidak mengirim pesan grup. Backend tetap diberi guard defensif.
- Keputusan produk baru (menggantikan perilaku lama "balas sopan untuk non-order"): chat tanpa intent pesan yang jelas = DIDIAMKAN (tanpa balasan, tanpa draft).

## Task Checklist

- [ ] Task 18.1: Intent baru `delivery_inquiry` + `delivery_confirmed` di schemas, prompt provider NIM/OpenAI-compatible, dan mock provider.
- [ ] Task 18.2: Gate intent percakapan baru di intake — pre-filter regex + klasifikasi AI; non_order/low-confidence = diam; inquiry = balasan panduan katalog tetap; hanya intent pesanan yang masuk pipeline draft.
- [ ] Task 18.3: Guard chat grup di backend (thread `@g.us`/`@broadcast`/`@newsletter` diabaikan).
- [ ] Task 18.4: Siklus pasca-pesanan — tanya pengiriman (formatter status sales order) dan konfirmasi barang diterima (status `delivered` + ucapan terima kasih + tutup percakapan + audit).
- [ ] Task 18.5: Provider OpenAI-compatible generik (`ai_provider=openai_compatible` + base URL/key/model dari env) supaya gateway user tinggal colok.
- [ ] Task 18.6: Test gating/grup/delivery + sesuaikan test formatter lama (keputusan: chat santai tidak dibalas).
- [ ] Task 18.7: Verifikasi penuh + deploy + (menunggu keputusan user) set env AI gateway + smoke live + push.
