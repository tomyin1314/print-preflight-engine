# InkCap — Production Deploy Guide (Overseas VPS + Docker Compose + Caddy + Creem)

## 1. AGPLv3 Compliance (Mandatory Before Taking Paid Traffic)
Ghostscript and PyMuPDF are licensed under **AGPLv3**. To legally charge `$9` via Creem:
1. Ensure the repository (including `preflight_engine.py`, `app/`, and the included AGPLv3 `LICENSE`) is **Public** on GitHub (e.g. `https://github.com/tomyin1314/print-preflight-engine`).
2. Set `AGPL_SOURCE_URL` in `.env` to that public GitHub URL (linked automatically in every page footer).

## 2. Server, Domain & Support Email Prep
- **VPS**: Overseas Linux VPS (e.g. Tencent Cloud / Alibaba Cloud Lighthouse Singapore or Silicon Valley, or Hetzner CX22) with **2 vCPU / 4 GB RAM** (minimum 2 GB RAM), Ubuntu 22.04/24.04 or Debian 12. Open firewall ports **22, 80, 443** (TCP/UDP).
- **Domain**: Point an `A` record for your domain (e.g. `inkcap.yourdomain.com`) to the VPS public IPv4.
  - If using **Cloudflare DNS only (gray cloud)**: set `CLIENT_IP_HEADER=x-forwarded-for` in `.env` (Caddy appends the real client IP).
  - If using **Cloudflare Proxy (orange cloud, SSL mode = Full Strict)**: set `CLIENT_IP_HEADER=cf-connecting-ip` in `.env` (note Cloudflare Free allows up to 100 MB upload body).
- **Support Email ($0)**: Enable **Cloudflare Email Routing** on your domain to forward `support@yourdomain.com` to your personal mailbox, and put `SUPPORT_EMAIL=support@yourdomain.com` in `.env`.

## 3. One-Shot VPS Deployment (Docker Compose + Caddy Auto-HTTPS)
SSH into the VPS and run:

```bash
# Install Docker + Compose plugin (Ubuntu / Debian)
curl -fsSL https://get.docker.com | sh

# Clone repo & prepare .env
git clone https://github.com/tomyin1314/print-preflight-engine.git /opt/inkcap
cd /opt/inkcap
cp .env.example .env
nano .env
```

Fill in `.env`:
- `DOMAIN=yourdomain.com`
- `PUBLIC_BASE_URL=https://yourdomain.com`
- `SUPPORT_EMAIL=support@yourdomain.com`
- `CLIENT_IP_HEADER=x-forwarded-for` (or `cf-connecting-ip` if behind Cloudflare orange cloud)
- `IP_HASH_SALT=` (leave empty to auto-persist a unique random salt in `/data/.ip_salt`, or set a random 32+ char hex string)
- `ADMIN_METRICS_TOKEN=` (generate via `openssl rand -hex 24`)
- Start with `CREEM_TEST_MODE=true` + your Creem **Test** keys first to verify live HTTPS checkout before switching to Live!

Launch both InkCap (internal port 8000, `2g` memory cap) and Caddy (ports 80/443, automatic Let's Encrypt TLS, **52 MB max request body**, 360s proxy timeout):

```bash
docker compose up -d --build
docker compose ps
```

Verify live HTTPS health & headers:

```bash
curl -i https://yourdomain.com/api/health
# Expect HTTP/2 200, Referrer-Policy: no-referrer, X-Frame-Options: DENY
# Body: {"ok":true,"ghostscript_available":true,"icc_profiles_available":true,"creem_configured":true}
```

View live structured logs:
```bash
docker compose logs -f inkcap
```

## 4. Creem Setup (Test First, Then Live)
1. In Creem Dashboard, create a **One-Time Payment** product priced at **`$9.00 USD`** (name: `InkCap — Print-Ready PDF/X-1a:2001 Fix`), copy its `product_id` (`prod_...`).
2. Under **Developers → Webhooks**, add webhook URL:
   `https://yourdomain.com/api/webhooks/creem`
   Subscribe to event: `checkout.completed`. Copy the signing secret (`whsec_...`).
3. Create an API key under **Developers → API Keys** (`creem_...`).
4. Verify a full Test Mode upload → Creem Test Checkout → Webhook unlock → PDF download on `https://yourdomain.com`.
5. Submit Creem Live review (your live domain already serves `/privacy`, `/terms`, `support@`, and AGPLv3 footer). Once approved, swap `.env` to `CREEM_TEST_MODE=false` + Live keys and run `docker compose up -d`.

## 5. Check Live 14-Day Experiment Counters Anytime
```bash
curl -s -H "Authorization: Bearer $ADMIN_METRICS_TOKEN" https://yourdomain.com/api/admin/metrics
```
Compare against locked thresholds (`experiment_card_print-preflight-web.md`):
- **Pass**: `inspect_completed >= 30` AND (`payment_completed >= 2` OR `checkout_started >= 8`)
- **Inconclusive (need more distribution)**: `inspect_completed < 15`
- **Stop**: `inspections_with_defects >= 50` AND `checkout_started < 2` AND `payment_completed == 0`
