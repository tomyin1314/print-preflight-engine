"""Generate realistic 'Canva Rejection Hell' PDF samples for prepress validation.

Deliberately includes the exact failure modes that trigger Amazon KDP & IngramSpark rejections:
1. Missing 0.125" (9pt) bleed + no TrimBox/BleedBox on a 6"x9" trim page
2. Poisoned /Creator (Canva) & /Producer (Canva PDF Engine) metadata
3. Object-level embedded sRGB /ICCBased image profile ("PDF CONTAINS ICC COLOR PROFILES")
4. High-ink 360% rich black DeviceCMYK vector box (0.9, 0.9, 0.9, 0.9) + near-black RGB photo
5. Live PDF 1.4 transparency (alpha-blended shape + RGBA soft-mask PNG shadow over text)
6. Crisp vector black text (both RGB 0,0,0 and CMYK 0,0,0,1) to verify text stays vector & K-only
7. Edge-to-edge saturated artwork touching trim boundaries (tests mirror-edge bleed)
8. Intentional low-DPI image (~140 DPI effective) on page 2 to verify DPI preflight detection
"""

from __future__ import annotations

import argparse
import io
from pathlib import Path

import numpy as np
import pikepdf
from PIL import Image, ImageCms
from reportlab.lib.colors import CMYKColor, Color
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

PAGE_W_PT = 6.0 * 72.0  # 432 pt (6 inches)
PAGE_H_PT = 9.0 * 72.0  # 648 pt (9 inches)


def make_srgb_icc_bytes() -> bytes:
    profile = ImageCms.createProfile("sRGB")
    return ImageCms.ImageCmsProfile(profile).tobytes()


def make_rich_rgb_photo(width_px: int, height_px: int, seed: int = 0) -> bytes:
    """Create a rich, saturated RGB gradient + very dark shadow corner JPEG with embedded sRGB ICC."""
    y = np.linspace(0, 1, height_px, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, width_px, dtype=np.float32)[None, :]
    phase = (seed % 5) * 0.15
    r = np.clip((np.sin((x + phase) * 3.14) * 220 + 25) * (1.0 - 0.85 * y), 0, 255)
    g = np.clip((np.cos((y + phase) * 2.5) * 180 + 40) * (1.0 - 0.85 * x), 0, 255)
    b = np.clip(((x * 0.6 + (1 - y) * 0.4) * 240), 0, 255)
    # Force bottom-left patch to extreme dark RGB (2, 2, 4) which naive SWOP pushes >300% TAC
    r[int(height_px * 0.72) :, : int(width_px * 0.35)] = 2
    g[int(height_px * 0.72) :, : int(width_px * 0.35)] = 2
    b[int(height_px * 0.72) :, : int(width_px * 0.35)] = 4
    arr = np.stack([r, g, b], axis=-1).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92, icc_profile=make_srgb_icc_bytes())
    return buf.getvalue()


def make_rgba_shadow_png(width_px: int = 360, height_px: int = 160) -> bytes:
    """Create a semi-transparent RGBA drop-shadow badge (triggers /SMask live transparency)."""
    y = np.linspace(-1, 1, height_px, dtype=np.float32)[:, None]
    x = np.linspace(-1, 1, width_px, dtype=np.float32)[None, :]
    dist = np.sqrt((x * 1.1) ** 2 + (y * 1.4) ** 2)
    alpha = np.clip((1.0 - dist) * 200, 0, 190).astype(np.uint8)
    arr = np.zeros((height_px, width_px, 4), dtype=np.uint8)
    arr[:, :, 0] = 20
    arr[:, :, 1] = 85
    arr[:, :, 2] = 175
    arr[:, :, 3] = alpha
    img = Image.fromarray(arr, mode="RGBA")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def inject_canva_metadata_and_icc(raw_pdf_bytes: bytes, out_path: Path) -> None:
    """Attach explicit /ICCBased colorspace to first RGB image & poison /Creator as Canva."""
    icc_bytes = make_srgb_icc_bytes()
    with pikepdf.open(io.BytesIO(raw_pdf_bytes)) as pdf:
        # Ensure PDF 1.5 with poisoned Canva creator/producer tags
        pdf.docinfo["/Creator"] = "Canva"
        pdf.docinfo["/Producer"] = "Canva PDF Print Exporter 2.1"
        pdf.docinfo["/Title"] = "Children's Illustrated Storybook (Canva Export)"

        # Attach an explicit object-level /ICCBased sRGB profile to the first RGB image on every page
        icc_stream = pdf.make_stream(icc_bytes)
        icc_stream["/N"] = 3
        icc_stream["/Alternate"] = pikepdf.Name("/DeviceRGB")
        icc_cs = pikepdf.Array([pikepdf.Name("/ICCBased"), icc_stream])

        for page in pdf.pages:
            # Remove TrimBox / BleedBox if present so it mimics a bleed-missing Canva export
            for box_key in ("/TrimBox", "/BleedBox", "/ArtBox"):
                if box_key in page.obj:
                    del page.obj[box_key]
            resources = page.obj.get("/Resources")
            if not resources or "/XObject" not in resources:
                continue
            xobjs = resources["/XObject"]
            for name in list(xobjs.keys()):
                xo = xobjs[name]
                if xo.get("/Subtype") == pikepdf.Name("/Image"):
                    cs = xo.get("/ColorSpace")
                    if cs == pikepdf.Name("/DeviceRGB"):
                        xo["/ColorSpace"] = icc_cs
                        break

        out_path.parent.mkdir(parents=True, exist_ok=True)
        pdf.save(out_path, min_version="1.5")


def build_hell_pdf(out_path: Path, pages: int = 5) -> None:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(PAGE_W_PT, PAGE_H_PT))

    # Pre-generate raster assets once so even 50-page benchmark builds fast
    hi_res_photos = [make_rich_rgb_photo(1200, 900, seed=i) for i in range(3)]  # ~300 DPI at 4"x3"
    low_res_photo = make_rich_rgb_photo(420, 280, seed=4)  # ~140 DPI at 3"x2" (intentional reject!)
    shadow_png = make_rgba_shadow_png(360, 160)

    for page_idx in range(pages):
        pnum = page_idx + 1

        # 1. Edge-to-edge full-bleed colored border touching trim edges (NO bleed!)
        c.setFillColor(Color(0.96, 0.94, 0.90))
        c.rect(0, 0, PAGE_W_PT, PAGE_H_PT, stroke=0, fill=1)
        # Edge-touching header & footer bands (tests mirror bleed visually!)
        c.setFillColor(Color(0.08, 0.42, 0.36))
        c.rect(0, PAGE_H_PT - 86, PAGE_W_PT, 86, stroke=0, fill=1)
        c.setFillColor(Color(0.84, 0.31, 0.16))
        c.rect(0, 0, PAGE_W_PT, 34, stroke=0, fill=1)

        # Header white text
        c.setFillColor(Color(1, 1, 1))
        c.setFont("Helvetica-Bold", 20)
        c.drawString(36, PAGE_H_PT - 48, f"Canva Rejection Hell — Page {pnum}/{pages}")
        c.setFont("Helvetica", 10)
        c.drawString(
            36,
            PAGE_H_PT - 68,
            "6x9 in • Missing 0.125\" bleed • sRGB ICC • 360% Rich Black • Live Alpha Transparency",
        )

        # 2. High-res 300 DPI RGB image (4" x 3" = 288pt x 216pt -> 1200/4 = 300 DPI)
        photo_bytes = hi_res_photos[page_idx % len(hi_res_photos)]
        c.drawImage(
            ImageReader(io.BytesIO(photo_bytes)),
            36,
            325,
            width=288,
            height=216,
        )

        # 3. Deliberate 360% Rich Black CMYK swatch (C=0.90 M=0.90 Y=0.90 K=0.90)
        c.setFillColor(CMYKColor(0.90, 0.90, 0.90, 0.90))
        c.rect(340, 420, 62, 121, stroke=0, fill=1)
        c.setFillColor(Color(1, 1, 1))
        c.setFont("Helvetica-Bold", 7)
        c.drawCentredString(371, 480, "360% TAC")
        c.drawCentredString(371, 469, "Rich Black")

        # 4. Crisp 100% K-only swatch for comparison
        c.setFillColor(CMYKColor(0.0, 0.0, 0.0, 1.0))
        c.rect(340, 325, 62, 82, stroke=0, fill=1)
        c.setFillColor(Color(1, 1, 1))
        c.drawCentredString(371, 366, "K=100%")

        # 5. Live transparency: semi-transparent vector overlay + RGBA soft-mask PNG
        c.saveState()
        c.setFillColor(Color(0.95, 0.20, 0.35, alpha=0.45))
        c.roundRect(140, 290, 220, 64, 12, stroke=0, fill=1)
        c.restoreState()

        c.drawImage(
            ImageReader(io.BytesIO(shadow_png)),
            42,
            215,
            width=180,
            height=80,
            mask="auto",
        )

        # 6. Intentional low-DPI image on page 2 (and every 10th page in 50p file)
        if pnum == 2 or (pnum > 2 and pnum % 10 == 0):
            # 420px / 3.0in = 140 DPI effective
            c.drawImage(
                ImageReader(io.BytesIO(low_res_photo)),
                220,
                160,
                width=216,  # 3.0 inches -> right up to outer right edge!
                height=144,  # 2.0 inches
            )
            c.setFillColor(Color(0.75, 0.05, 0.05))
            c.setFont("Helvetica-Bold", 8)
            c.drawString(224, 148, "INTENTIONAL LOW-RES PHOTO (140 DPI)")

        # 7. Crisp vector black body text (both RGB 0,0,0 and CMYK 0,0,0,1)
        c.setFillColor(Color(0, 0, 0))
        c.setFont("Helvetica", 11)
        c.drawString(36, 118, "RGB(0,0,0) body text: must remain crisp searchable vector text after PDF/X-1a fix.")
        c.setFillColor(CMYKColor(0, 0, 0, 1))
        c.drawString(36, 98, "CMYK(0,0,0,1) body text: must stay pure K-channel black (no 4-color muddy halo).")
        c.setFont("Times-Roman", 10)
        c.drawString(36, 76, "Standard built-in Times-Roman font (intentionally unembedded in raw PDF to verify embedding).")

        # White patch with pure RGB(0,0,0) solid bar for automated K-channel purity sampling
        c.setFillColor(Color(1, 1, 1))
        c.rect(36, 46, 120, 22, stroke=0, fill=1)
        c.setFillColor(Color(0, 0, 0))
        c.setFont("Helvetica-Bold", 11)
        c.drawString(42, 53, "PURE BLACK CHECK")

        c.showPage()

    c.save()
    inject_canva_metadata_and_icc(buf.getvalue(), out_path)
    print(f"Generated {out_path} ({pages} pages, {out_path.stat().st_size / 1024:.1f} KB)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Canva rejection hell PDF sample.")
    parser.add_argument("--out", type=Path, default=Path("samples/canva_hell_5p.pdf"))
    parser.add_argument("--pages", type=int, default=5)
    args = parser.parse_args()
    build_hell_pdf(args.out, pages=args.pages)


if __name__ == "__main__":
    main()
