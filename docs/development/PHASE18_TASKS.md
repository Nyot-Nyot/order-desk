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

- [x] Task 18.1: Intent baru `delivery_inquiry` + `delivery_confirmed` di schemas, prompt provider NIM/OpenAI-compatible, dan mock provider.
- [x] Task 18.2: Gate intent percakapan baru di intake — pre-filter regex + klasifikasi AI; non_order/low-confidence (<0.5) = diam; inquiry = balasan panduan katalog tetap; confirm/cancel tanpa penawaran aktif = balasan informatif; hanya intent pesanan yang masuk pipeline draft.
- [x] Task 18.3: Guard chat grup di backend (thread `@g.us`/`@broadcast`/`@newsletter` diabaikan; bridge sudah filter di hulu).
- [x] Task 18.4: Siklus pasca-pesanan — tanya pengiriman (formatter status sales order deterministic) dan konfirmasi barang diterima (status `delivered` + ucapan terima kasih + tutup percakapan + audit `order.delivery_confirmed`).
- [x] Task 18.5: Provider OpenAI-compatible generik (`ai_provider` menerima `nvidia_nim`/`openai_compatible`/`openai`; base URL/key/model dari env). Keputusan user (18 Dec): pakai **NVIDIA NIM** — model `qwen/qwen4-35b-a3b` (terverifikasi hidup dengan key user; reasoning dimatikan via `chat_template_kwargs`).
- [x] Task 18.6: Test gating/grup/delivery (5 test baru) + 3 test lama yang dulu gagal kini lulus dengan keputusan produk baru (chat santai = diam).
- [x] Task 18.7: Verifikasi penuh (204 passed, 0 failed — 3 kegagalan lama ikut terselesaikan) + deploy backend + env production (AI_PROVIDER=nvidia_nim, AI_MODEL=qwen/qwen4-35b-a3b, AI_API_KEY) + smoke live lulus: provider aktif `nvidia_nim`, chat pribadi diam, pesan pesanan membuat task via model asli.

## Keputusan produk (18 Dec 2026)
- Agent HANYA membalas pesan dengan intent komersial jelas (pesan/stok/harga/pengiriman/konfirmasi). Chat pribadi, sapaan santai, dan pesan low-confidence **didiamkan** (tersimpan di percakapan, tanpa balasan/draft).
- Chat grup/broadcast/channel tidak pernah diproses (guard di bridge + backend).
- Setelah sales order: pertanyaan pengiriman dijawab dengan status faktual pesanan; "barang sudah diterima" menandai SO `delivered`, ucapan terima kasih, percakapan ditutup, audit tercatat.
