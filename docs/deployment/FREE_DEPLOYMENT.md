# OrderDesk — Free-Tier Deployment Runbook

This runbook deploys the complete OrderDesk stack (API, worker, scheduler,
frontend, PostgreSQL, Redis, Caddy reverse proxy with automatic TLS) on a
**free** hosting tier, and prepares the product for a **live WhatsApp
demonstration** without paying anything.

> **Cost summary:** every step below uses a free tier. The only thing you need
> to pay for — if you want a real business phone number on the official Meta
> Cloud API — is not required for the demo (see §4).

---

## 1. Architecture in production

```
                    Internet
                       │  HTTPS (Let's Encrypt, automatic)
                       ▼
              ┌──────────────────┐
              │  Caddy (proxy)   │  :80 :443
              └────────┬─────────┘
             ┌─────────┴─────────┐
             ▼                   ▼
      ┌────────────┐      ┌────────────┐
      │ frontend   │      │ api        │  FastAPI + uvicorn
      │ (Next.js)  │      └─────┬──────┘
      └────────────┘            │
                                ├──► PostgreSQL 16 (orders, audit log)
                                └──► Redis 7 ──► worker + scheduler (Celery)
                                                   │
                                                   └──► WhatsApp transport
                                                        (Cloud API or Web bridge)
```

Services, responsibilities, and where they live:

| Service | Image | Purpose | Profile |
|---|---|---|---|
| `api` | `apps/api/Dockerfile` | FastAPI application, webhooks, dashboard API | default |
| `worker` | `apps/worker/Dockerfile` | Celery worker: workflow resumption, outbox dispatch | default |
| `scheduler` | `apps/scheduler/Dockerfile` | Celery Beat: timeout expiry + outbox ticks | default |
| `frontend` | `frontend/Dockerfile` | Next.js standalone dashboard | default |
| `migrate` | `apps/api/Dockerfile` | Applies `supabase/migrations/*.sql` before the app starts | default |
| `postgres` | `postgres:16-alpine` | Primary database | default |
| `redis` | `redis:7-alpine` | Celery broker/result backend | default |
| `caddy` | `caddy:2-alpine` | Reverse proxy + automatic TLS | `vps` |
| `bridge` | `apps/whatsapp-bridge/Dockerfile` | Zero-cost WhatsApp Web bridge for live demos | `whatsapp-bridge` |

---

## 2. Choose a free host

Any of these works. Pick **one**.

| Provider | Free tier | Notes |
|---|---|---|
| **Oracle Cloud Always Free** | 2 VMs, 4 OCPU / 24 GB RAM total | Best option: real VPS, no cold starts, can run everything. Capacity is limited — "Out of capacity" errors are common in some regions; retry or pick another region. |
| **Google Cloud Run** | 2M requests/month | Container-native, but the persistent Postgres + WebSocket-free bridge needs Cloud SQL (also free tier) — more moving parts. |
| **Render** | 1 web service (free, sleeps after 15 min) | **No credit card required.** Free web service sleeps after 15 min idle (~50s wake-up) and excludes Celery workers; ideal for zero-cost API + Demo Booth with `render.yaml`. |
| **Vercel Hobby** | Frontend Next.js (free) | **No credit card required.** Host `frontend/` with `NEXT_PUBLIC_API_BASE_URL` pointing to the public Render API URL (`frontend/vercel.json`). |
| **Koyeb** | 1 web service (free) | Requires payment verification / card hold on new accounts. |

### 2.3 Zero-Credit-Card Demo Split (`Render Free` + `Vercel Free` + `Supabase Free`)

If you do not have a credit card for Oracle Cloud verification, use this completely-free split architecture:

1. **Database & Auth (`Supabase Free`):** Set `DATABASE_URL` to your Supabase Pooler IPv4 URI (or leave empty/SQLite only for disposable single-container testing; Supabase PostgreSQL is recommended for persistent demo state).
2. **Backend API (`Render Free` via [`render.yaml`](../../render.yaml)):**
   - Connects directly to GitHub repo (`Nyot-Nyot/order-desk`), builds `./apps/api/Dockerfile`, runs `scripts.migrate` + `scripts.seed_demo`, and serves FastAPI + `/health/ready` + Demo Booth (`/api/v1/dashboard/demo/*`).
   - Set `APP_ENV=demo`, `AUTH_MODE=local_demo` (or `supabase`), `WHATSAPP_MODE=mock`, and `CORS_ORIGINS=https://<your-frontend>.vercel.app,http://localhost:3000`.
3. **Frontend Dashboard (`Vercel Hobby Free` via `frontend/` + [`frontend/vercel.json`](../../frontend/vercel.json)):**
   - Deploy `frontend/` with Root Directory = `frontend`.
   - Set `NEXT_PUBLIC_API_BASE_URL=https://<your-render-service>.onrender.com/api/v1`.

*(Trade-off: Render Free sleeps after 15 minutes of inactivity and Celery/Baileys bridge containers are not run on Render Free; use the built-in **Mode Demo Booth** button in the dashboard for reliable zero-phone demonstrations.)*

**Recommendation for a serious demo:** Oracle Cloud Always Free VM (Ubuntu 24.04,
4 OCPU / 24 GB) — everything runs on one machine, exactly as in `docker-compose.yml`.

### 2.1 Create the VM (Oracle Cloud)

1. Sign up at <https://www.oracle.com/cloud/free/> (credit card is requested but not charged).
2. **Create → Compute → VM Instance**:
   - Image: Ubuntu 24.04 (or Canonical Ubuntu).
   - Shape: `VM.Standard.A1.Flex`, **2 OCPU / 12 GB RAM** (Always Free).
   - Networking: create a VCN with an auto-assigned public IPv4 address.
   - Add an **Ingress Rule** for TCP **22** (SSH) and TCP **80/443** (HTTP/HTTPS).
3. Connect: `ssh ubuntu@<public-ip>`.

> **Important:** the security list must allow inbound TCP 80 and 443, otherwise
> Caddy cannot obtain a TLS certificate and the demo URL stays on plain HTTP.

### 2.2 Point a domain (optional but recommended)

Caddy obtains a TLS certificate automatically for the hostname you configure.

1. Buy a cheap domain (or use a free one such as `freedns.org` / `eu.org`).
2. Create an **A record** pointing the domain to the VM's public IPv4 address.
3. Wait for DNS to propagate (`dig +short orderdesk.example.com`).
4. Set `PUBLIC_HOSTNAME=orderdesk.example.com` in `.env`.

Without a domain you can still use the IP address over HTTP for a quick check,
but WhatsApp webhooks and browser CORS are much easier with a real hostname.

---

## 3. Bootstrap the server

### 3.1 Install Docker

```bash
ssh ubuntu@<public-ip>
sudo apt-get update && sudo apt-get install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | \
  sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] \
  https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker $USER && newgrp docker
```

Verify:

```bash
docker --version && docker compose version
```

### 3.2 Get the code

```bash
git clone https://github.com/Nyot-Nyot/order-desk.git
cd orderdesk
```

### 3.3 Create the environment file

```bash
cp deploy/env.production.example .env
nano .env
```

At minimum, set:

| Variable | Where to get it |
|---|---|
| `PUBLIC_HOSTNAME` | your domain (e.g. `orderdesk.example.com`) |
| `PUBLIC_EMAIL` | your email (used for the ACME/TLS account) |
| `NEXT_PUBLIC_API_BASE_URL` | `https://<PUBLIC_HOSTNAME>/api/v1` |
| `CORS_ORIGINS` | `https://<PUBLIC_HOSTNAME>` |
| `APP_ENV` | `demo` (free demo) or `production` (real customers) |
| `AUTH_MODE` | `local_demo` for a demo, `supabase` for real accounts |
| `WHATSAPP_MODE` | `web_bridge` (free demo) or `cloud` (official Meta API) |

### 3.4 Start the stack

```bash
./deploy/bootstrap.sh
```

The script performs, in order:

1. `docker compose --profile vps build` — builds the API, worker, scheduler, and frontend images.
2. `docker compose --profile vps run --rm migrate` — applies the SQL migrations.
3. `docker compose --profile vps up -d` — starts every service.
4. `docker compose ps` + `curl -fsS https://$PUBLIC_HOSTNAME/health/ready` — waits for readiness.
5. Prints the dashboard URL, the API health URL, and the demo login.

### 3.5 Verify

```bash
curl -fsS https://$PUBLIC_HOSTNAME/health/ready | jq
# {"success":true,"data":{"status":"ready","service":"OrderDesk","database":"ok"}}

./deploy/healthcheck.sh
```

Open `https://$PUBLIC_HOSTNAME` and sign in with the demo account
(`owner@orderdesk.demo` / `demo123`) unless you provisioned real users.

---

## 4. WhatsApp: two ways, both free for a demo

### 4.1 Option A — WhatsApp Web bridge (recommended for a live demo, zero cost)

The bridge links **your own phone** to WhatsApp through a QR code. No Meta
Business account, no template approval, no review delay — scan and the demo is
live. It uses the open-source `whiskeysockets/baileys` library.

> **Scope note:** this path is intended for **demonstrations** only.
> It is not an official Meta integration and it does not satisfy Meta's
> Business Messaging Policy, so it must not be used for production customer
> traffic. The product's production path remains the official Cloud API (§4.2).

```bash
# 1) Start the bridge
docker compose --profile whatsapp-bridge up -d bridge

# 2) Open the pairing page in a browser and scan the QR code
#    (locally: http://127.0.0.1:8787/pairing — on the server use an SSH tunnel
#     or expose the bridge port)
open http://127.0.0.1:8787/pairing
# WhatsApp → Linked devices → Link a device → scan the code on the page

# 3) Confirm the link
curl -s http://127.0.0.1:8787/health | jq
# {"status":"connected","connected":true,"phone":"62812..."}

# 4) Tell OrderDesk to use the bridge
#    (in .env)
WHATSAPP_MODE=web_bridge
WHATSAPP_BRIDGE_URL=http://bridge:8787
WHATSAPP_BRIDGE_SECRET=<same value as BRIDGE_SECRET>
BRIDGE_SECRET=<random string>
```

Then restart the API and worker so they pick up the new transport:

```bash
docker compose --profile vps up -d api worker scheduler
```

**Restrict who can chat with the bot** (recommended for a public demo):

```bash
WHATSAPP_DEMO_ALLOWED_NUMBERS=6281234567890,6281234567891
```

Numbers outside the list are ignored and counted as `ignored_messages`.

### 4.2 Option B — Official Meta WhatsApp Cloud API (production path, free tier)

Meta offers a **free tier** for the Cloud API (1,000 customer service
conversations per month). You need:

1. A **Meta Business Account** (free).
2. A **WhatsApp Business Account** linked to it.
3. A phone number with WhatsApp installed (a SIM or number you do not use for
   personal chat is recommended; you can move it to the Cloud API).
4. The **WhatsApp API** added in the Meta developer dashboard → *Products*.
5. A **temporary access token** and a **phone number id**.

Then set:

```bash
WHATSAPP_MODE=cloud
WHATSAPP_ACCESS_TOKEN=<permanent token>
WHATSAPP_PHONE_NUMBER_ID=<phone number id>
WHATSAPP_APP_SECRET=<app secret — used to verify X-Hub-Signature-256>
WHATSAPP_VERIFY_TOKEN=<any random string you choose>
```

Register the webhook in the Meta dashboard:

- Callback URL: `https://<PUBLIC_HOSTNAME>/api/v1/webhooks/whatsapp`
- Verify token: the same value as `WHATSAPP_VERIFY_TOKEN`
- Subscribe to the `messages` webhook field.

**Message templates:** outside the 24-hour customer service window Meta only
accepts approved templates. Create two templates in the WhatsApp Manager and
set their names in `.env`:

```bash
WHATSAPP_TEMPLATE_CLARIFICATION=orderdesk_clarification
WHATSAPP_TEMPLATE_QUOTATION=orderdesk_quotation
WHATSAPP_TEMPLATE_DEFAULT_LANGUAGE=id
```

OrderDesk sends free-form messages while the window is open and switches to the
template automatically once it expired.

### 4.3 AI providers (free)

| Purpose | Free option | Configuration |
|---|---|---|
| Order interpretation | Deterministic mock (offline, no key) | `AI_PROVIDER=mock` |
| Order interpretation | NVIDIA NIM free tier | `AI_PROVIDER=nvidia_nim`, `AI_API_KEY=<key>` |
| Voice-note transcription | Mock | `STT_PROVIDER=mock` |
| Voice-note transcription | NVIDIA NIM Whisper | `STT_PROVIDER=http`, `STT_API_KEY=<key>` |

The mock interpreter understands the documented demo phrasings
(`Pesan Beras Premium 5 kg 3 karung`, `YA KONFIRMASI`, …) and is perfectly
adequate for a scripted demo.

---

## 5. Database, backups, and restore

### 5.1 Backups

```bash
./deploy/backup.sh
```

The script runs `pg_dump` (custom format) into `backups/` on the server, keeps
the last **7** daily dumps plus the last **4** weekly dumps, and prints the
file it just created. Schedule it with cron:

```bash
crontab -e
# daily at 02:15
15 2 * * * cd /home/ubuntu/orderdesk && ./deploy/backup.sh >> /home/ubuntu/backup.log 2>&1
```

Download a copy off the machine regularly (free options: `scp`, Backblaze B2,
or an S3-compatible bucket).

### 5.2 Restore

```bash
./deploy/restore.sh backups/orderdesk_20261209_021500.dump
```

The script stops the application services, restores the dump, and restarts
them. **This overwrites the current database** — take a fresh backup first.

### 5.3 Migrations

```bash
docker compose --profile vps run --rm migrate            # apply pending migrations
docker compose --profile vps run --rm migrate --status   # show what is pending
```

Migrations are tracked in `public.schema_migrations` and are idempotent: the
runner only applies files that were never applied before.

---

## 6. Day-2 operations

| Task | Command |
|---|---|
| Update the code | `./deploy/update.sh` |
| Restart one service | `docker compose restart api` |
| View logs | `docker compose logs -f api worker scheduler` |
| Check health | `./deploy/healthcheck.sh` |
| Disk usage | `docker system df` |
| Free disk space | `docker image prune -af && docker builder prune -af` |

`deploy/update.sh` pulls the newest code, rebuilds the images, applies pending
migrations, and restarts the services — a complete, safe update in one command.

---

## 7. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `OrderDesk configuration preflight failed` | Unsafe production configuration | Read the listed variables, fix them, restart. `docker compose run --rm api python -m scripts.preflight` shows the same report. |
| Caddy shows a TLS error | DNS not propagated, or ports 80/443 blocked | `dig +short $PUBLIC_HOSTNAME`; open the ports in the cloud firewall **and** the OS firewall (`sudo ufw allow 80,443`). |
| `migrate` fails | Database unreachable or bad `DATABASE_URL` | `docker compose logs migrate`; check the credentials. |
| WhatsApp replies do not arrive | Wrong transport / bridge not paired | `curl -s http://127.0.0.1:8787/health`; check `WHATSAPP_MODE` and restart the API. |
| Replies stop after 24 hours | Meta requires an approved template | Configure `WHATSAPP_TEMPLATE_*` (§4.2) or use the bridge. |
| Dashboard shows "Network Error" | `NEXT_PUBLIC_API_BASE_URL` points to the wrong host | It is inlined **at build time** — rebuild the frontend: `docker compose --profile vps build frontend && docker compose --profile vps up -d frontend`. |
| Worker never processes anything | Celery cannot reach Redis | `docker compose logs worker`; confirm `CELERY_BROKER_URL=redis://redis:6379/1`. |
| Outbox messages stuck | Scheduler not running | `docker compose ps scheduler`; it must be `Up (healthy)`. |

---

## 8. Cost checklist

| Item | Free tier used | Cost |
|---|---|---|
| VPS | Oracle Cloud Always Free | $0 |
| PostgreSQL | container on the same VPS | $0 |
| Redis | container on the same VPS | $0 |
| TLS certificates | Let's Encrypt via Caddy | $0 |
| Domain | optional free DNS / cheap domain | $0 – few $/year |
| WhatsApp demo | WhatsApp Web bridge (your own phone) | $0 |
| WhatsApp production | Meta Cloud API free tier (1k conversations/mo) | $0 |
| AI interpretation | NVIDIA NIM free tier or the offline mock | $0 |
| Transcription | NVIDIA NIM free tier or the offline mock | $0 |
