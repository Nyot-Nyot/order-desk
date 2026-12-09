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

---

## 1. The 10-minute script

### Act 1 — A customer orders by WhatsApp (3 minutes)

**You (on WhatsApp) send:**

```
Pesan Beras Premium 5 kg 3 karung
```

**What happens (narrate it):**

1. The webhook lands, the message is persisted, and the AI interpreter resolves
   *"Beras Premium 5 kg"* to the product catalog and *"3 karung"* to the selling
   unit.
2. The stock is checked against live inventory — stale or insufficient stock
   raises a clarification instead of an order.
3. A quotation is generated and sent back **as a WhatsApp message**.

**You receive:**

```
Berikut ringkasan pesanan Anda (QT-2026-0001):

1. Beras Premium 5 kg, 3 karung (Subtotal: IDR 975000.00)

Total: IDR 975000.00

Apakah pesanan ini sudah benar? Balas 'Setuju' untuk mengonfirmasi.
```

**Show in the dashboard (window 2):** the conversation appears in
`/conversations`, the draft in `/orders` is in state *waiting for customer*.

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
Total terbaru: IDR 1625000.00
Balas 'Setuju' untuk mengonfirmasi perubahan ini.
```

**You send:**

```
Setuju
```

**Show:** the quotation is re-issued with a new version; the old one stays in
the audit log. This demonstrates *no silent mutation* of a confirmed order.

### Act 4 — An unclear order becomes an exception (2 minutes)

**You send:**

```
minta hampir sama kayak kemarin dong, yang lebih banyak dikit
```

**What happens:** the interpreter cannot resolve the intent, so the workflow
parks in *awaiting clarification* and the agent asks a targeted question.

**Show in the dashboard:** `/exceptions` lists the open exception with the
reason, and `/approvals` shows what a manager would have to decide.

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
