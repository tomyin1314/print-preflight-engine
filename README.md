# InkCap (`print-preflight-engine`)

Deterministic PDF prepress preflight & `PDF/X-1a:2001` auto-fix Web SaaS + CLI engine built for **Canva → IngramSpark / Amazon KDP** PDF rejections (`≤240%` Total Ink Coverage, zero object-level `/ICCBased` or `DeviceRGB`, pure `K=100%` black text, vector-text-preserving transparency flattening, TrimBox-aware bleed preservation/extension, and automated post-fix strict verification).

## Components

- **Core Prepress Engine** (`preflight_engine.py`, `profiles/*.icc`):
  - `inspect_pdf()`: Pixel-level CMYK TAC measurement across the book (all pages up to 20, stratified across larger books), object-level `/ICCBased` & RGB detection, live transparency detection, Base-14 vs missing custom font classification, existing TrimBox bleed detection, and honest `<285 DPI` source photo warnings.
  - `fix_pdf()`: LittleCMS2 color normalization (with Pillow 12 Black Point Compensation), Z-order/BBox-aware opaque vector text lifting clipped strictly to content box, fringe-healed edge bleed extension that **preserves existing TrimBox bleed without double-bleeding**, native `DeviceCMYK`/`DeviceGray` bleed strips for pure-vector pages, sandboxed Ghostscript `pdfwrite` (`-dSAFER --permit-file-read=...`), and font-substitution detection.
- **FastAPI Web App** (`app/`):
  - Bilingual UI (English default for SEO + `EN | 中文` cookie toggle), 3 error-specific SEO landing pages, Privacy Policy (`/privacy`), and Terms & Refund Policy (`/terms`).
  - Creem hosted checkout (`POST /v1/checkouts`), raw-body HMAC-SHA256 webhook verification with `product_id` matching, `?sync=1` fallback polling, anti-double-charge protection, self-service paid order recovery (`POST /api/recover`), and `localStorage` 24h recent checks.
  - Hardened resource controls: isolated subprocess workers (`app/_worker.py`) with POSIX process-group kill on timeout, single-job default serial queue (`MAX_CONCURRENT_JOBS=1`), startup recovery for interrupted `processing` jobs, salted SHA-256 IP rate limiting on all upload attempts, `Content-Length` & 50 MB / 120-page / 24"×15" (320 sq in) guardrails, and automatic 24h file deletion.

## Local Development & Tests

```powershell
# Install runtime + dev/test dependencies
pip install -r requirements-dev.txt

# Run web app + billing + security E2E tests
pytest -v tests/test_webapp_e2e.py

# Run full Ghostscript prepress engine suite (requires Ghostscript or Docker)
python generate_hell_pdf.py --out samples/canva_hell_5p.pdf --pages 5
python generate_hell_pdf.py --out samples/canva_hell_50p.pdf --pages 50
pytest -v test_preflight_engine.py
```

## Production Docker Deployment

See [DEPLOY.md](DEPLOY.md) for the 5-minute Creem + Docker + reverse-proxy checklist.

## Licensing Notice (AGPLv3)

This repository is licensed under the **GNU Affero General Public License v3.0** ([LICENSE](LICENSE)), matching **Artifex Ghostscript** and **PyMuPDF (`pymupdf`)**. Before serving paid public traffic, make the repository public and set `AGPL_SOURCE_URL` in `.env` (or obtain commercial licenses from Artifex).
