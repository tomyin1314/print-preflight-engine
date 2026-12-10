# InkCap (`inkcappdf.com`) — Canva to IngramSpark / Amazon KDP PDF/X-1a:2001 Preflight & Fix Engine

**Live Web App**: [https://inkcappdf.com](https://inkcappdf.com/) · **License**: [GNU AGPLv3](LICENSE)

Open-source, deterministic PDF prepress preflight checker and `$9` one-time `PDF/X-1a:2001` auto-fix SaaS + CLI engine built specifically for **Canva → IngramSpark / Amazon KDP** PDF rejections:
- **100% Free Online Preflight Checker** ([inkcappdf.com/free-ingramspark-pdf-preflight-checker](https://inkcappdf.com/free-ingramspark-pdf-preflight-checker)): pixel-level CMYK Total Ink Coverage (`TAC %`), object `/ICCBased` & RGB scan, live transparency scan, Base-14 vs missing custom font classification, TrimBox/BleedBox inspection, and `<285 DPI` source photo warnings — zero signup.
- **Cheapest One-Time Alternative to Adobe Acrobat Pro Preflight** ([inkcappdf.com/inkcap-vs-adobe-acrobat-preflight](https://inkcappdf.com/inkcap-vs-adobe-acrobat-preflight)): `$9` one-time per fixed file vs Adobe Acrobat Pro (`$22.99/mo`, `~$275/yr`) — no subscription.
- **One-Click Canva 4-Sided Bleed → KDP / IngramSpark Alternating Outer Bleed (`0"` Spine Gutter) + Pure `K=100%` Black Text** ([inkcappdf.com/canva-kdp-alternating-bleed-zero-gutter](https://inkcappdf.com/canva-kdp-alternating-bleed-zero-gutter)).

## Verified Real-World Canva Benchmarks

Tested on real multi-page Canva exports running Ghostscript 10 (`-dSAFER`) + LittleCMS2 (`CGATS21_CRPC1.icc`):

| Real Canva Test Sample | Pre-Fix Defects | Post-Fix Output (`PDF/X-1a:2001`) | Print Verification |
|---|---|---|---|
| **30-page Canva A4 Handbook** (`kdp_color_interior`) | `297.3%` TAC · `41` RGB · `181` live transparency | **`239.2%` TAC** · `0` ICC/RGB/trans · **1,247 vector words preserved** | **Amazon KDP Print Previewer: 0 errors, 0 warnings** |
| **30-page Canva A4 Handbook** (`kdp_bw_interior`) | `297.3%` TAC · `41` RGB · `181` live transparency | **`100.0%` DeviceGray (pure K)** · `0` ICC/RGB/trans · 1,247 vector words | Strict PDF/X-1a:2001 passed |
| **21-page Canva A4 Magazine** (`kdp_color_interior`) | `297.3%` TAC · `59` object ICC · `46` RGB · `257` transparency | **`240.0%` TAC** · `0` ICC/RGB/trans · `0` syntax warnings | Strict PDF/X-1a:2001 passed |
| **Pure-vector `K=100%` full-bleed cover** (`ingramspark_cover`) | Risk of 4-color bleed contamination | Bleed strips measured **`C=0% M=0% Y=0% K=100%`** (`tiff32nc`) | Zero rich-black bleed seam · exact TrimBox |
| **Unembedded custom font PDF** (missing `Montserrat-Bold`) | Missing custom glyph data | **Blocked pre-checkout (`HTTP 422`, zero charge)** | Prevents silent fallback font substitution |

## InkCap vs Adobe Acrobat Pro / Free Online Tools

| Feature | InkCap (`$9` one-time) | Adobe Acrobat Pro (`$22.99/mo`) | Free Online PDF2CMYK |
|---|---|---|---|
| Pricing | Free preflight · `$9` one-time fix | `$22.99/mo` annual contract (`~$275/yr`) | Free / ad-supported |
| Strict `≤240%` TAC (`CGATS21 CRPC1`) | Automated LittleCMS2 + pixel verification | Manual custom 240% ICC + Preflight fixup | Usually `~300%` SWOP v2 (still rejected) |
| Preserves pure `K=100%` vector text | Yes (Z-order opaque text lifting) | Yes (when configured carefully) | Often rasterizes or turns 4-color black |
| KDP alternating `0"` spine gutter bleed | Yes (auto-trims 4-sided Canva gutter bleed) | Manual page-by-page cropping | No |
| Open-source auditable engine | Yes (public GNU AGPLv3) | Closed source | Closed source |

## Guides & Live Endpoints

- Free Preflight & Fix Tool: https://inkcappdf.com/
- Free Online IngramSpark Preflight Checker: https://inkcappdf.com/free-ingramspark-pdf-preflight-checker
- InkCap vs Adobe Acrobat Pro Preflight: https://inkcappdf.com/inkcap-vs-adobe-acrobat-preflight
- Canva 4-Sided Bleed to KDP Alternating Outer Bleed (`0"` Gutter): https://inkcappdf.com/canva-kdp-alternating-bleed-zero-gutter
- Fix IngramSpark 240% Total Ink Limit Error: https://inkcappdf.com/fix-ingramspark-240-ink-limit
- Convert Canva PDF to Strict PDF/X-1a:2001: https://inkcappdf.com/canva-to-pdf-x-1a-2001
- Fix IngramSpark Embedded ICC & RGB Rejection: https://inkcappdf.com/fix-ingramspark-icc-profile-rejected
- Machine-readable product summary (`llms.txt`): https://inkcappdf.com/llms.txt

## Architecture & Security Highlights

- **Core Prepress Engine** (`preflight_engine.py`, `profiles/*.icc`):
  - `inspect_pdf()`: Pixel-level CMYK TAC scan (all pages up to 20, stratified across larger books), object `/ICCBased` & RGB detection, live transparency scan, Base-14 vs custom font check, TrimBox bleed detection, and `<285 DPI` source photo warnings.
  - `fix_pdf()`: LittleCMS2 color normalization (Pillow 12 Black Point Compensation), Z-order/BBox-aware opaque vector text lifting, fringe-healed edge bleed preserving existing TrimBox insets without double-bleed, KDP gutter bleed trimming, native `DeviceCMYK`/`DeviceGray` vector bleed strips, and sandboxed Ghostscript `pdfwrite` (`-dSAFER --permit-file-read=...`).
- **FastAPI Web App** (`app/`):
  - Bilingual EN/ZH UI, `/privacy`, `/terms` (3-business-day refund guarantee), `/llms.txt`, and `SoftwareApplication` + `FAQPage` JSON-LD.
  - Creem Merchant-of-Record hosted checkout, raw-body HMAC-SHA256 webhook verification with `product_id` enforcement, duplicate-order audit logging, pre-checkout missing-font block (`HTTP 422`), post-fix strict quality gate, self-service paid order recovery, isolated worker subprocesses with process-group kill on timeout, and automatic 24-hour file deletion.

## Local Development & Tests

```powershell
# Install runtime + dev/test dependencies
pip install -r requirements-dev.txt

# Run web app + billing + security E2E tests (16 tests)
pytest -v tests/test_webapp_e2e.py

# Run full Ghostscript prepress engine suite (requires Ghostscript or Docker)
python generate_hell_pdf.py --out samples/canva_hell_5p.pdf --pages 5
python generate_hell_pdf.py --out samples/canva_hell_50p.pdf --pages 50
pytest -v test_preflight_engine.py
```

## Production Docker Deployment

See [DEPLOY.md](DEPLOY.md) for the Docker Compose + Caddy Auto-HTTPS (52 MB edge upload cap) + Cloudflare + Creem runbook.

## Licensing (GNU AGPLv3)

This repository is licensed under the **GNU Affero General Public License v3.0** ([LICENSE](LICENSE)), matching **Artifex Ghostscript** and **PyMuPDF (`pymupdf`)**.
