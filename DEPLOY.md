# InkCap — 5-Minute Production Deploy & 14-Day Launch Checklist

## 1. AGPLv3 Compliance (Mandatory Before Taking Paid Traffic)
Ghostscript and PyMuPDF are licensed under **AGPLv3**. To legally charge `$9` via Creem:
1. Push this repository (including `preflight_engine.py`, `app/`, and the included AGPLv3 `LICENSE` file) and flip the GitHub repository visibility to **Public** before taking paid public traffic.
2. Set `AGPL_SOURCE_URL` in your production environment to that public repo URL (linked automatically in every page footer).

## 2. Creem Setup (3 Minutes)
1. In Creem Dashboard, create a **One-Time Payment** product priced at **`$9.00 USD`** (name: `InkCap — Print-Ready PDF/X-1a:2001 Fix`), copy its `product_id` (`prod_...`).
2. Under **Developers → Webhooks**, add webhook URL:
   `https://<your-domain>/api/webhooks/creem`
   Subscribe to event: `checkout.completed`. Copy the signing secret (`whsec_...`).
3. Create an API key under **Developers → API Keys** (`creem_...`).

## 3. Deploy Container (Fly.io / Railway / Any `$5` Docker VPS)
> **Reverse proxy requirement**: Configure your reverse proxy (Caddy / Nginx / Fly / Cloudflare) with a **52 MB max request body limit** (e.g., Nginx `client_max_body_size 52m;`) so oversized uploads are rejected before touching disk, and set `CLIENT_IP_HEADER` to **only** the single header overwritten by your platform (`x-forwarded-for` for Nginx/Caddy/Railway, `fly-client-ip` for Fly.io, or `cf-connecting-ip` for Cloudflare). Leave `IP_HASH_SALT` blank to auto-persist a unique random salt in `/data/.ip_salt` (or set your own 32+ char secret).

```bash
docker build -t inkcap:latest .
docker run -d --name inkcap --restart unless-stopped \
  -p 8000:8000 \
  -v inkcap_data:/data \
  --env-file .env \
  inkcap:latest
```
Verify cold start:
```bash
curl -s http://127.0.0.1:8000/api/health
# Expect: {"ok":true,"ghostscript_available":true,"icc_profiles_available":true,"creem_configured":true}
```

## 4. Check Live 14-Day Experiment Counters Anytime
```bash
curl -s -H "Authorization: Bearer $ADMIN_METRICS_TOKEN" https://<your-domain>/api/admin/metrics
```
Compare against locked thresholds (`experiment_card_print-preflight-web.md`):
- **Pass**: `inspect_completed >= 30` AND (`payment_completed >= 2` OR `checkout_started >= 8`)
- **Inconclusive (need more distribution)**: `inspect_completed < 15`
- **Stop**: `inspections_with_defects >= 50` AND `checkout_started < 2` AND `payment_completed == 0`
