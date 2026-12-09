# print-preflight-engine (Local PoC)

Deterministic PDF prepress preflight & auto-fix proof-of-concept targeting **Canva → IngramSpark / Amazon KDP / Commercial Offset** PDF rejection reasons (`PDF/X-1a:2001`, `≤240%` Total Ink Coverage, object-level `/ICCBased` stripping, pure `K=100%` black text, transparency flattening with vector text preservation, mirror-edge `0.125"` bleed, font embedding, and metadata sanitization).

Built as a **zero-cost, CLI-only technical feasibility spike** before committing any UI, domain, or launch spend.

## Verified Architecture (`preflight_engine.py`)

1. **Honest Pre-Fix Low-DPI Scan**: Flags genuine `<285 DPI` placed source images (e.g., Page 2 `140.0 DPI` photo) *before* flattening, since rasterization cannot invent real image detail. Thin `≤0.25"` mirror bleed strips are excluded to prevent false positives.
2. **LittleCMS2 Color Pre-Normalization**:
   - Re-separates high-ink `DeviceCMYK` operators & 8-bit CMYK image XObjects (`>240%` TAC, such as `360%` rich black `0.9/0.9/0.9/0.9`) via `GRACoL2006_Coated1v2.icc → CGATS21_CRPC1.icc` while leaving colors `≤240%` (including pure `0/0/0/1` black) untouched.
   - Maps neutral pure/near-black RGB text & strokes (`0 0 0 rg/RG`) to `0 0 0 1 k/K` in CMYK mode, or `0 g/G` in `gray` mode (preventing `87.5%` ICC halftone gray body text in B&W interiors).
3. **Hybrid Z-Order / BBox-Aware Transparency Flattening**:
   - Pages **without** live transparency stay **100% pure vector** with `300 DPI` mirror-edge bleed strips.
   - Pages **with** live transparency lift **only unoccluded, opaque, unclipped `BT ... ET` text blocks** into a crisp vector overlay. Any text underneath a subsequent transparent or opaque painting operation stays in the flattened background for pixel-exact compositing.
   - Background layers render in parallel via Ghostscript (`tiff32nc` / `tiffgray` at `300 DPI`) with identity `DefaultCMYK == OutputICC` so `K=100%` remains `(0, 0, 0, 100)`, apply a numpy mirror-edge bleed pad, and enforce an 8% JPEG DCT headroom cap (in `dct` mode) so even sharp-edge 8×8 DCT Gibbs ringing pixels stay `≤240.0%` TAC.
4. **Ghostscript `PDF/X-1a:2001` Finalization + `pikepdf` Assertion**:
   - Embeds & subsets all fonts (including unembedded Base-14 `Helvetica`, `Helvetica-Bold`, `Times-Roman`).
   - Removes object-level `/ICCBased` and RGB color spaces while embedding a compliant file-level `/OutputIntents` (`/S /GTS_PDFX`).
   - Enforces exact `MediaBox` / `BleedBox` / `TrimBox` (including KDP interior alternating odd/even outer-edge bleed with `0pt` spine gutter) and strips `Canva` creator/producer/XMP strings.

## CLI Usage

```powershell
# Generate test PDFs (5-page & 50-page Canva Rejection Hell samples)
python generate_hell_pdf.py --out samples/canva_hell_5p.pdf --pages 5
python generate_hell_pdf.py --out samples/canva_hell_50p.pdf --pages 50

# Inspect a PDF (pixel-level TAC measured via Ghostscript tiff32nc)
python preflight_engine.py inspect samples/canva_hell_5p.pdf

# Auto-fix cover (all 4 sides +0.125" mirror bleed, NO crop marks, 240% TAC PDF/X-1a:2001)
python preflight_engine.py fix samples/canva_hell_5p.pdf out/fixed_cover_all4.pdf `
  --icc profiles/CGATS21_CRPC1.icc --src-cmyk-icc profiles/GRACoL2006_Coated1v2.icc --bleed all4

# Auto-fix KDP interior (0.125" outer/top/bottom alternating odd/even, 0pt gutter)
python preflight_engine.py fix samples/canva_hell_5p.pdf out/fixed_kdp_interior.pdf `
  --icc profiles/CGATS21_CRPC1.icc --src-cmyk-icc profiles/GRACoL2006_Coated1v2.icc --bleed kdp_interior

# Auto-fix B&W interior (solid K=100% vector text, DeviceGray + PDF/X-1a OutputIntent)
python preflight_engine.py fix samples/canva_hell_5p.pdf out/fixed_bw_gray.pdf `
  --icc profiles/CGATS21_CRPC1.icc --src-cmyk-icc profiles/GRACoL2006_Coated1v2.icc --bleed kdp_interior --color-mode gray

# Commercial offset mode with vector K100 crop marks (do NOT use for KDP/IngramSpark)
python preflight_engine.py fix samples/canva_hell_5p.pdf out/fixed_commercial_crops.pdf `
  --icc profiles/CGATS21_CRPC1.icc --src-cmyk-icc profiles/GRACoL2006_Coated1v2.icc --bleed all4 --crop-marks

# Run automated verification suite (7 end-to-end tests)
python -m pytest -v test_preflight_engine.py
```

## Verified Benchmark Results (2026-12-07, Ghostscript 10.08.0, Python 3.14)

| Sample / Mode | Strict Pass | Time | Output Size | Vector Words | Unembedded Fonts | Obj ICC / RGB / Trans | Max TAC (`>240%`) | Black Text (C/M/Y/K) | 360% Swatch |
| :--- | :---: | ---: | ---: | ---: | ---: | :---: | ---: | :---: | ---: |
| `canva_hell_5p.pdf` (input) | FAIL | — | 190.7 KB | 340 | 3 | 4 / 6 / 6 | 359.2% (7.20%) | 72.2/67.8/67.1/88.6 | 359.2% |
| `fixed_cover_all4.pdf` | PASS | 3.69s | 4,774.2 KB | 340 | 0 | 0 / 0 / 0 | 238.4% (0.0%) | 0/0/0/100 | 231.4% |
| `fixed_kdp_interior.pdf` | PASS | 6.26s | 4,748.4 KB | 340 | 0 | 0 / 0 / 0 | 234.9% (0.0%) | 0/0/0/100 | 231.4% |
| `fixed_commercial_crops.pdf` | PASS | 7.03s | 5,207.8 KB | 340 | 0 | 0 / 0 / 0 | 238.0% (0.0%) | 0/0/0/100 | 231.4% |
| `fixed_bw_gray.pdf` | PASS | 1.63s | 3,103.3 KB | 340 | 0 | 0 / 0 / 0 | 100.0% (0.0%) | 0/0/0/100 | 99.6% |
| `fixed_cover_snap2007.pdf` | PASS | 4.67s | 2,777.3 KB | 340 | 0 | 0 / 0 / 0 | 237.3% (0.0%) | 0/0/0/100 | 231.4% |
| `fixed_cover_50p.pdf` (50p dedup) | PASS | 17.87s | 5,367.0 KB | 3,380 | 0 | 0 / 0 / 0 | 238.4% (0.0%) | 0/0/0/100 | 231.4% |
| **REAL** `canva_1_flyer_wikeys.pdf` (Pro CMYK 2p) | FAIL→**PASS** | 5.18s | 4,255.4 KB | 110/163 | 0 | 0 / 0 / 0 | 326.7%→**240.0%** (0.0%) | — | — |
| **REAL** `canva_2_Booklet_...WISE.pdf` (Std RGB 8p) | FAIL→**PASS** | 7.64s | 8,011.7 KB | 1,594/1,593 | 0 | 23→0 / 8→0 / 18→0 | 295.7%→**237.6%** (0.0%) | — | — |

*(All 8 outputs pass ISO 15930-1 `PDF/X-1a:2001` clause checks, `pikepdf.check_pdf_syntax()` = `[]`, intact JPEG `FFD8..FFD9` markers, and `8/8` pytest. Real Canva `canva_2` luma correlation vs input inside `TrimBox`: `0.9879–0.9985`.)*

*(Note: `CGATS21_CRPC1.icc` adds a fixed one-time ~2.5 MB compressed `/OutputIntents` payload per PDF regardless of page count; `SNAP2007.icc` adds ~0.35 MB.)*

## Known Technical Limitations & Real-World Validation Needed

- **Real Canva samples tested (2/2 pass)**: Verified on 1 Canva Pro CMYK flyer (`326.7%` TAC) and 1 Canva Standard RGB 8-page booklet (non-zero `MediaBox y0=7.83pt`, full-page `re W* n` clips, 23 `/ICCBased`, 18 transparencies). Still worth testing curved/non-rectangular clip paths, rotated CJK text, and wraparound spine covers before launch.
- **Non-rectangular clip / Form-wrapped text fallback**: Axis-aligned rectangular `re W/W* n` clips are replayed cleanly on the lifted vector text overlay; curved polygon clips or Form XObject-wrapped text conservatively stay in the `300 DPI` CMYK flattened layer.
- **Independent cross-check**: Validate `out/fixed_cover_all4.pdf` or `out/fixed_canva_2_Booklet_of_recommendations-WISE.pdf` in Adobe Acrobat Preflight (`PDF/X-1a:2001`) or IngramSpark/KDP upload previewer before shipping.

## Licensing Notice (IMPORTANT Before Commercial Launch)

Both **Artifex Ghostscript** (`tools/gs`) and **PyMuPDF (`fitz`)** are licensed under **AGPLv3**. Running them inside a closed-source hosted SaaS triggers AGPLv3 Section 13 network-copyleft requirements. Before taking paid traffic, choose one compliant path:
1. Open-source the server application under AGPLv3 (you may still legally charge for hosted processing via Creem).
2. Purchase commercial licenses from Artifex.
3. Replace Ghostscript + PyMuPDF with a permissive/MPL stack (`pikepdf` MPL-2.0, `LittleCMS2` MIT, `PDFium` Apache-2.0/BSD, `fontTools` MIT).
