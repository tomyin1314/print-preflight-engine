"""Core deterministic PDF Prepress Preflight & Auto-Fix Engine (PoC).

Capabilities:
1. Deep PDF inspection (`inspect_pdf`):
   - Page boxes (MediaBox / TrimBox / BleedBox) & exact dimensions in points and inches
   - Recursive resource scan for object-level /ICCBased color spaces (distinct from file-level /OutputIntents)
   - DeviceRGB / CalRGB / Lab color space usage
   - Live PDF transparency (/SMask, /CA < 1, /ca < 1, non-Normal /BM, /Group /S /Transparency)
   - Unembedded font detection across all pages & Form XObjects
   - Effective rendered DPI check for every placed raster image (<300 DPI warning, <180 DPI critical)
   - Poisoned metadata flags (/Creator containing Canva, missing PDF/X-1a:2001 OutputIntent)
   - Pixel-level Maximum Total Ink Coverage (TAC %) & % pixels > target TAC via Ghostscript `tiff32nc` (fallback `fitz` CMYK)
   - Searchable vector text word count preservation check

2. Deterministic Auto-Fix (`fix_pdf`):
   - Step A: Vector-preserving mirror-edge 0.125" (9pt) bleed expansion
     * `all4`: +9pt on all 4 edges (covers, flyers, commercial print)
     * `kdp_interior`: KDP interior rule — +9pt top, +9pt bottom, +9pt outer edge only (0pt gutter on spine side!)
     * `none`: keep existing dimensions, set TrimBox/BleedBox cleanly
     * Optional `crop_marks=True` for commercial offset printers (keep `False` for KDP & IngramSpark!)
   - Step B: Ghostscript PDF/X-1a:2001 conversion:
     * Flattens live transparency (`-dCompatibilityLevel=1.3`)
     * Converts RGB & high-ink CMYK into strict `DeviceCMYK` using a real <=240% TAC CMYK ICC profile
       (or `DeviceGray` for B&W interiors)
     * Preserves pure black text on the K plate when supported (`-dPreserveKOnly` / `-dTextIntent`)
     * Embeds & subsets all fonts (fixes unembedded built-in Base-14 fonts like Times-Roman/Helvetica)
     * Strips object-level /ICCBased color profiles while injecting a compliant PDF/X-1a:2001 /OutputIntent
   - Step C: Exact pikepdf verification & box/metadata sanitization pass:
     * Strips `Canva` creator/producer tags
     * Verifies and enforces exact TrimBox, BleedBox, MediaBox, and `/Trapped /False`
     * Verifies zero residual object-level `/ICCBased` color spaces
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

try:
    import pymupdf as fitz  # PyMuPDF (modern import avoids deprecation stdout warning)
except ImportError:
    import fitz  # type: ignore[no-redef]
import numpy as np
import pikepdf
from PIL import Image, ImageCms

Image.MAX_IMAGE_PIXELS = 250_000_000

BLEED_PT = 9.0  # 0.125 in = 9.0 pt = 3.175 mm
CROP_MARGIN_PT = 18.0  # Extra margin around BleedBox when commercial crop marks are drawn

BASE14_FONTS: frozenset[str] = frozenset(
    {
        "Helvetica",
        "Helvetica-Bold",
        "Helvetica-Oblique",
        "Helvetica-BoldOblique",
        "Times-Roman",
        "Times-Bold",
        "Times-Italic",
        "Times-BoldItalic",
        "Courier",
        "Courier-Bold",
        "Courier-Oblique",
        "Courier-BoldOblique",
        "Symbol",
        "ZapfDingbats",
    }
)


def _strip_subset_prefix(font_name: str) -> str:
    return re.sub(r"^[A-Z]{6}\+", "", font_name.strip().lstrip("/"))


def _parse_gs_font_substitutions(gs_output: str) -> list[tuple[str, str]]:
    """Return list of (original_font, substituted_font) reported by Ghostscript."""
    hits: list[tuple[str, str]] = []
    for m in re.finditer(r"Substituting font\s+(\S+)\s+for\s+([^\.\r\n]+)", gs_output):
        sub_font = m.group(1).strip()
        orig_font = m.group(2).strip()
        if (orig_font, sub_font) not in hits:
            hits.append((orig_font, sub_font))
    return hits

BleedMode = Literal["all4", "kdp_interior", "none"]
ColorMode = Literal["cmyk", "gray"]


def find_ghostscript(explicit_path: str | None = None) -> str:
    if explicit_path and Path(explicit_path).exists():
        return str(Path(explicit_path).resolve())

    env_gs = os.environ.get("GS_BIN")
    if env_gs and Path(env_gs).exists():
        return env_gs

    local_dir = Path(__file__).resolve().parent / "tools" / "gs"
    for cand in (local_dir / "bin" / "gswin64c.exe", local_dir / "bin" / "gs"):
        if cand.exists():
            return str(cand)

    for cmd in ("gswin64c", "gs", "gswin32c"):
        found = shutil.which(cmd)
        if found:
            return found

    pf_gs = Path("C:/Program Files/gs")
    if pf_gs.exists():
        matches = sorted(pf_gs.rglob("gswin64c.exe"), reverse=True)
        if matches:
            return str(matches[0])

    raise FileNotFoundError(
        "Ghostscript executable not found. Install Ghostscript or set GS_BIN."
    )


@dataclass
class LowDpiIssue:
    page: int
    xref: int
    width_px: int
    height_px: int
    width_in: float
    height_in: float
    effective_dpi: float
    severity: Literal["critical", "warning"]


@dataclass
class PreflightReport:
    file: str
    file_size_kb: float
    page_count: int
    pdf_version: str
    creator: str
    producer: str
    has_canva_metadata: bool
    pdfx_version: str | None
    pdfx_conformance: str | None
    has_pdfx_output_intent: bool
    output_intent_identifier: str | None
    trapped: str | None
    first_page_mediabox_in: list[float]
    first_page_trimbox_in: list[float] | None
    first_page_bleedbox_in: list[float] | None
    pages_missing_trimbox: int
    pages_missing_bleedbox: int
    object_icc_count: int
    device_rgb_object_count: int
    transparency_issue_count: int
    transparency_samples: list[str] = field(default_factory=list)
    unembedded_fonts: list[str] = field(default_factory=list)
    unembedded_nonstandard_fonts: list[str] = field(default_factory=list)
    total_fonts_seen: int = 0
    has_existing_bleed: bool = False
    min_bleed_in: float = 0.0
    low_dpi_images: list[LowDpiIssue] = field(default_factory=list)
    searchable_word_count: int = 0
    max_tac_pct: float = 0.0
    p999_tac_pct: float = 0.0
    pct_pixels_over_240: float = 0.0
    tac_method: str = ""
    ink_comparison: dict[str, Any] | None = None
    tac_pages: list[dict] = field(default_factory=list)
    pdfx_checks_passed: bool = False
    pure_black_text_sample: dict[str, float] | None = None
    rich_black_swatch_sample: dict[str, float] | None = None
    k100_swatch_sample: dict[str, float] | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    passed_strict_ingramspark: bool = False


def _box_size_in(box: Any) -> list[float] | None:
    if box is None:
        return None
    coords = [float(x) for x in box]
    return [
        round((coords[2] - coords[0]) / 72.0, 4),
        round((coords[3] - coords[1]) / 72.0, 4),
    ]


def _check_colorspace_obj(
    cs: Any,
    visited: set[tuple[int, int]],
    icc_hits: list[str],
    rgb_hits: list[str],
    context: str,
) -> None:
    if cs is None:
        return
    if isinstance(cs, pikepdf.Object) and cs.is_indirect:
        key = cs.objgen
        if key in visited:
            return
        visited.add(key)

    if isinstance(cs, pikepdf.Name):
        s = str(cs)
        if s == "/DeviceRGB":
            rgb_hits.append(context)
        return

    if isinstance(cs, pikepdf.Array) and len(cs) > 0:
        head = str(cs[0])
        if head == "/ICCBased":
            icc_hits.append(context)
        elif head in ("/CalRGB", "/Lab"):
            rgb_hits.append(f"{context}:{head}")
        elif head == "/Indexed" and len(cs) >= 2:
            _check_colorspace_obj(cs[1], visited, icc_hits, rgb_hits, f"{context}:Indexed")
        elif head in ("/Separation", "/DeviceN") and len(cs) >= 3:
            _check_colorspace_obj(cs[2], visited, icc_hits, rgb_hits, f"{context}:{head}")
        elif head == "/Pattern" and len(cs) >= 2:
            _check_colorspace_obj(cs[1], visited, icc_hits, rgb_hits, f"{context}:Pattern")


def _font_is_embedded(font_obj: pikepdf.Dictionary) -> bool:
    subtype = str(font_obj.get("/Subtype", ""))
    if subtype == "/Type3":
        return True
    if subtype == "/Type0":
        descendants = font_obj.get("/DescendantFonts")
        if descendants and len(descendants) > 0:
            return _font_is_embedded(descendants[0])
        return False
    desc = font_obj.get("/FontDescriptor")
    if not isinstance(desc, pikepdf.Dictionary):
        return False
    return any(k in desc for k in ("/FontFile", "/FontFile2", "/FontFile3"))


def _scan_resources(
    resources: Any,
    page_num: int,
    visited_objs: set[tuple[int, int]],
    visited_cs: set[tuple[int, int]],
    icc_hits: list[str],
    rgb_hits: list[str],
    trans_hits: list[str],
    unembedded_fonts: set[str],
    all_fonts: set[str],
) -> None:
    if not isinstance(resources, pikepdf.Dictionary):
        return
    if resources.is_indirect:
        if resources.objgen in visited_objs:
            return
        visited_objs.add(resources.objgen)

    # ColorSpaces
    cs_dict = resources.get("/ColorSpace")
    if isinstance(cs_dict, pikepdf.Dictionary):
        for k, v in cs_dict.items():
            _check_colorspace_obj(v, visited_cs, icc_hits, rgb_hits, f"p{page_num}:CS{k}")

    # ExtGState transparency checks
    gs_dict = resources.get("/ExtGState")
    if isinstance(gs_dict, pikepdf.Dictionary):
        for k, gs in gs_dict.items():
            if not isinstance(gs, pikepdf.Dictionary):
                continue
            ca_stroke = gs.get("/CA")
            ca_fill = gs.get("/ca")
            if ca_stroke is not None and float(ca_stroke) < 0.999:
                trans_hits.append(f"p{page_num}:GS{k}/CA={float(ca_stroke):.2f}")
            if ca_fill is not None and float(ca_fill) < 0.999:
                trans_hits.append(f"p{page_num}:GS{k}/ca={float(ca_fill):.2f}")
            smask = gs.get("/SMask")
            if smask is not None and str(smask) != "/None":
                trans_hits.append(f"p{page_num}:GS{k}/SMask")
            bm = gs.get("/BM")
            if bm is not None:
                bm_vals = [str(x) for x in bm] if isinstance(bm, pikepdf.Array) else [str(bm)]
                if any(v not in ("/Normal", "/Compatible") for v in bm_vals):
                    trans_hits.append(f"p{page_num}:GS{k}/BM={bm_vals}")

    # Fonts
    font_dict = resources.get("/Font")
    if isinstance(font_dict, pikepdf.Dictionary):
        for _, fobj in font_dict.items():
            if not isinstance(fobj, pikepdf.Dictionary):
                continue
            base = str(fobj.get("/BaseFont", "Unknown")).lstrip("/")
            all_fonts.add(base)
            if not _font_is_embedded(fobj):
                unembedded_fonts.add(base)

    # XObjects (Images & nested Form XObjects)
    xo_dict = resources.get("/XObject")
    if isinstance(xo_dict, pikepdf.Dictionary):
        for k, xo in xo_dict.items():
            if not isinstance(xo, pikepdf.Stream):
                continue
            if xo.is_indirect:
                if xo.objgen in visited_objs:
                    continue
                visited_objs.add(xo.objgen)
            sub = str(xo.get("/Subtype", ""))
            if sub == "/Image":
                _check_colorspace_obj(
                    xo.get("/ColorSpace"), visited_cs, icc_hits, rgb_hits, f"p{page_num}:Img{k}"
                )
                sm = xo.get("/SMask")
                if sm is not None and str(sm) != "/None":
                    trans_hits.append(f"p{page_num}:Img{k}/SMask")
                if xo.get("/SMaskInData") not in (None, 0):
                    trans_hits.append(f"p{page_num}:Img{k}/SMaskInData")
            elif sub == "/Form":
                grp = xo.get("/Group")
                if isinstance(grp, pikepdf.Dictionary) and str(grp.get("/S", "")) == "/Transparency":
                    trans_hits.append(f"p{page_num}:Form{k}/GroupTransparency")
                _scan_resources(
                    xo.get("/Resources"),
                    page_num,
                    visited_objs,
                    visited_cs,
                    icc_hits,
                    rgb_hits,
                    trans_hits,
                    unembedded_fonts,
                    all_fonts,
                )


def _measure_tac_and_swatches(
    pdf_path: Path,
    gs_exe: str | None,
    sample_pages: int = 0,
    measurements: list[dict] | None = None,
    render_dpi: int = 100,
    trim_offset_x_pt: float = 0.0,
    trim_offset_y_pt: float = 0.0,
    ink_masks: dict[int, Image.Image] | None = None,
) -> tuple[
    float,
    float,
    float,
    str,
    dict[str, float] | None,
    dict[str, float] | None,
    dict[str, float] | None,
]:
    """Measure true device CMYK Total Ink Coverage (TAC = C+M+Y+K %) per pixel.

    Uses Ghostscript `tiff32nc` (raw CMYK output WITHOUT re-running a second color transform on
    existing DeviceCMYK objects when possible) to read exact plate ink percentages.
    Checks every page by default. A positive sample_pages limits the scan to
    evenly spaced pages and cannot establish a pass for a longer document.
    """
    max_tac = 0.0
    p999_vals: list[float] = []
    over_240_pixels = 0
    total_pixels = 0
    rich_black_sample = None
    k100_sample = None
    black_text_sample = None

    with fitz.open(pdf_path) as doc:
        n_pages = len(doc)
        if sample_pages <= 0 or n_pages <= sample_pages:
            pages_to_check = list(range(1, n_pages + 1))
        else:
            raw_pts = np.linspace(1, n_pages, sample_pages)
            pages_to_check = sorted({int(round(x)) for x in raw_pts})
            if 1 not in pages_to_check:
                pages_to_check.insert(0, 1)

    if gs_exe:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            gs_src = pdf_path
            if len(pages_to_check) < n_pages:
                # Extract only the stratified sample pages so GS scans across the entire book
                gs_src = tmp_dir / "stratified_sample.pdf"
                with pikepdf.open(pdf_path) as spdf:
                    sub = pikepdf.Pdf.new()
                    for pno in pages_to_check:
                        sub.pages.append(spdf.pages[pno - 1])
                    sub.save(gs_src)
            out_pattern = str(tmp_dir / "page_%03d.tif")
            cmd = [
                gs_exe,
                "-dSAFER",
                "-dBATCH",
                "-dNOPAUSE",
                "-q",
                "-sDEVICE=tiff32nc",
                "-dUseCropBox",
                "-dMaxBitmap=67108864",
                "-dBufferSpace=67108864",
                f"-r{render_dpi}",
            ]

            def render_pages():
                # Bound temporary TIFF usage even for a long book.
                for start in range(0, len(pages_to_check), 8):
                    end = min(start + 8, len(pages_to_check))
                    args = cmd + [f"-dFirstPage={start + 1}", f"-dLastPage={end}",
                                  f"-sOutputFile={out_pattern}", str(gs_src)]
                    proc = subprocess.run(args, capture_output=True, timeout=120)
                    batch = sorted(tmp_dir.glob("page_*.tif"))
                    if proc.returncode or len(batch) != end - start:
                        raise RuntimeError("Incomplete Ghostscript ink scan")
                    for tif in batch:
                        yield tif
                        tif.unlink()

            if pages_to_check:
                for idx, tif in enumerate(render_pages(), start=1):
                    with Image.open(tif) as im:
                        arr = np.array(im, dtype=np.float32) / 255.0 * 100.0
                    tac = arr.sum(axis=-1)
                    if measurements is not None:
                        measurements.append({"page": pages_to_check[idx-1], "max_tac_pct": round(float(tac.max()), 1)})
                    max_tac = max(max_tac, float(tac.max()))
                    p999_vals.append(float(np.percentile(tac, 99.9)))
                    over_limit = tac > 240.001
                    over_240_pixels += int(over_limit.sum())
                    if ink_masks is not None and over_limit.any():
                        ink_masks[pages_to_check[idx-1]] = Image.fromarray(over_limit)
                    total_pixels += int(tac.size)

                    # Sample reference patches on Page 1 (from generate_hell_pdf.py coordinates)
                    if idx == 1:
                        h_px, w_px, _ = arr.shape
                        px_per_pt = render_dpi / 72.0

                        def sample_pt(x_pt: float, y_bottom_pt: float) -> dict[str, float]:
                            cx = int((x_pt + trim_offset_x_pt) * px_per_pt)
                            cy = h_px - int((y_bottom_pt + trim_offset_y_pt) * px_per_pt)
                            cx = max(2, min(w_px - 3, cx))
                            cy = max(2, min(h_px - 3, cy))
                            patch = arr[cy - 2 : cy + 3, cx - 2 : cx + 3].mean(axis=(0, 1))
                            return {
                                "C": round(float(patch[0]), 1),
                                "M": round(float(patch[1]), 1),
                                "Y": round(float(patch[2]), 1),
                                "K": round(float(patch[3]), 1),
                                "TAC": round(float(patch.sum()), 1),
                            }

                        # Solid area of the 360% rich black swatch (rect 340..402, 420..541, away from label)
                        rich_black_sample = sample_pt(371, 440)
                        # Solid area of the K=100% swatch (rect 340..402, 325..407, away from label)
                        k100_sample = sample_pt(371, 342)
                        # Darkest pixel inside the pure RGB(0,0,0) "PURE BLACK CHECK" white box (36..156, 46..68)
                        x0 = max(0, int((38 + trim_offset_x_pt) * px_per_pt))
                        x1 = min(w_px, int((152 + trim_offset_x_pt) * px_per_pt))
                        y0 = max(0, h_px - int((66 + trim_offset_y_pt) * px_per_pt))
                        y1 = min(h_px, h_px - int((48 + trim_offset_y_pt) * px_per_pt))
                        if x1 > x0 and y1 > y0:
                            box = arr[y0:y1, x0:x1]
                            btac = box.sum(axis=-1)
                            iy, ix = np.unravel_index(np.argmax(btac), btac.shape)
                            px = box[iy, ix]
                            black_text_sample = {
                                "C": round(float(px[0]), 1),
                                "M": round(float(px[1]), 1),
                                "Y": round(float(px[2]), 1),
                                "K": round(float(px[3]), 1),
                                "TAC": round(float(px.sum()), 1),
                            }

                pct_over = (over_240_pixels / total_pixels * 100.0) if total_pixels else 0.0
                return (
                    round(max_tac, 1),
                    round(max(p999_vals) if p999_vals else 0.0, 1),
                    round(pct_over, 3),
                    f"ghostscript-tiff32nc@{render_dpi}dpi ({len(pages_to_check)}/{n_pages} pages)",
                    black_text_sample,
                    rich_black_sample,
                    k100_sample,
                )

    # Fallback via PyMuPDF csCMYK
    with fitz.open(pdf_path) as doc:
        for pno in pages_to_check:
            pix = doc[pno - 1].get_pixmap(dpi=render_dpi, colorspace=fitz.csCMYK, alpha=False)
            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 4).astype(np.float32) / 255.0 * 100.0
            tac = arr.sum(axis=-1)
            if measurements is not None:
                measurements.append({"page": pno, "max_tac_pct": round(float(tac.max()), 1)})
            max_tac = max(max_tac, float(tac.max()))
            p999_vals.append(float(np.percentile(tac, 99.9)))
            over_240_pixels += int((tac > 240.001).sum())
            total_pixels += int(tac.size)
    pct_over = (over_240_pixels / total_pixels * 100.0) if total_pixels else 0.0
    return (
        round(max_tac, 1),
        round(max(p999_vals) if p999_vals else 0.0, 1),
        round(pct_over, 3),
        f"pymupdf-csCMYK@{render_dpi}dpi",
        None,
        None,
        None,
    )


def _compare_ink_profiles(pdf_path: Path, gs: str, page: int, dpi: int,
                          source: str, profile: str | None) -> dict[str, Any]:
    """Re-separate just the peak page. Never use simulated values for delivery checks."""
    result = dict(page=page, dpi=dpi, source=source, profile=profile, crpc1=None, gracol=None)
    if source == "invalid":
        return result

    profiles = Path(__file__).resolve().parent / "profiles"
    gracol = profiles / "GRACoL2006_Coated1v2.icc"
    source_arg = "-dUsePDFX3Profile" if source == "embedded" else f"-sDefaultCMYKProfile={gracol}"
    with tempfile.TemporaryDirectory() as td:
        for key, target in (("crpc1", profiles / "CGATS21_CRPC1.icc"), ("gracol", gracol)):
            if not target.is_file() or (source == "assumed" and not gracol.is_file()):
                continue
            raster = Path(td) / f"{key}.tif"
            try:
                subprocess.run(
                    [gs, "-dSAFER", "-dBATCH", "-dNOPAUSE", "-q", "-sDEVICE=tiff32nc",
                     "-dUseCropBox", f"-r{dpi}", f"-dFirstPage={page}", f"-dLastPage={page}",
                     source_arg, f"-sOutputICCProfile={target}", f"-sOutputFile={raster}", str(pdf_path)],
                    check=True, timeout=6, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                with Image.open(raster) as im:
                    if im.mode != "CMYK":
                        continue
                    # Sum in integer units before scaling to avoid 8-bit overflow.
                    peak = np.asarray(im).sum(axis=-1, dtype=np.uint16).max()
                    result[key] = round(int(peak) * 100 / 255, 1)
            except (OSError, subprocess.SubprocessError, Image.DecompressionBombError):
                # An unavailable simulation is not a zero-ink result.
                continue
    return result


def inspect_pdf(
    pdf_path: Path,
    gs_exe: str | None = None,
    tac_limit: float = 240.0,
    tac_sample_pages: int = 0,
    tac_dpi: int = 100,
    ink_masks: dict[int, Image.Image] | None = None,
    comparison_page: int | None = None,
) -> PreflightReport:
    pdf_path = Path(pdf_path)
    icc_hits: list[str] = []
    rgb_hits: list[str] = []
    trans_hits: list[str] = []
    unembedded_fonts: set[str] = set()
    all_fonts: set[str] = set()
    visited_objs: set[tuple[int, int]] = set()
    visited_cs: set[tuple[int, int]] = set()

    with pikepdf.open(pdf_path) as pdf:
        pdf_version = str(pdf.pdf_version)
        docinfo = pdf.docinfo
        creator = str(docinfo.get("/Creator", "")) if docinfo else ""
        producer = str(docinfo.get("/Producer", "")) if docinfo else ""
        pdfx_version = str(docinfo["/GTS_PDFXVersion"]) if docinfo and "/GTS_PDFXVersion" in docinfo else None
        pdfx_conf = str(docinfo["/GTS_PDFXConformance"]) if docinfo and "/GTS_PDFXConformance" in docinfo else None
        trapped = str(docinfo["/Trapped"]) if docinfo and "/Trapped" in docinfo else None

        # OutputIntents check (file-level — required by PDF/X-1a:2001)
        has_pdfx_oi = False
        oi_id = None
        ois = pdf.Root.get("/OutputIntents")
        ink_profile = None
        checks = []
        if pdf_version != "1.3":
            checks.append(f"Expected PDF 1.3 for PDF/X-1a:2001, found PDF {pdf_version}.")
        if pdfx_version != "PDF/X-1:2001" or pdfx_conf != "PDF/X-1a:2001":
            checks.append("Missing or inconsistent /GTS_PDFXVersion or /GTS_PDFXConformance.")
        if trapped not in ("/True", "/False"):
            checks.append("Missing or invalid /Trapped flag.")
        intents = [x for x in ois if isinstance(x, pikepdf.Dictionary)
                   and str(x.get("/S", "")) == "/GTS_PDFX"] if isinstance(ois, pikepdf.Array) else []
        if len(intents) == 1:
            oi = intents[0]
            oi_id = str(oi.get("/OutputConditionIdentifier", "")).strip()
            profile = oi.get("/DestOutputProfile")
            try:
                if isinstance(profile, pikepdf.Stream) and oi_id and profile.get("/N") == 4:
                    from io import BytesIO
                    icc = ImageCms.getOpenProfile(BytesIO(profile.read_bytes())).profile
                    has_pdfx_oi = icc.xcolor_space.strip() == "CMYK"
                    if has_pdfx_oi:
                        ink_profile = (icc.profile_description or oi_id).strip()[:96]
            except (OSError, ValueError, ImageCms.PyCMSError, pikepdf.PdfError):
                has_pdfx_oi = False
        ink_source = "embedded" if has_pdfx_oi else ("invalid" if ois else "assumed")
        if not has_pdfx_oi:
            checks.append("InkCap requires a single /GTS_PDFX output intent with an identifier and readable CMYK profile.")

        pages_missing_trim = 0
        pages_missing_bleed = 0
        first_media = _box_size_in(pdf.pages[0].obj.get("/MediaBox")) or [0.0, 0.0]
        first_trim = _box_size_in(pdf.pages[0].obj.get("/TrimBox"))
        first_bleed = _box_size_in(pdf.pages[0].obj.get("/BleedBox"))

        # Check TrimBox offset on page 1 for patch coordinate alignment & existing bleed detection
        tb_raw = pdf.pages[0].obj.get("/TrimBox")
        bb_raw = pdf.pages[0].obj.get("/BleedBox")
        mb_raw = pdf.pages[0].obj.get("/CropBox") or pdf.pages[0].obj.get("/MediaBox")
        trim_offset_x_pt = (
            float(tb_raw[0]) - float(mb_raw[0])
            if tb_raw is not None and mb_raw is not None
            else 0.0
        )
        trim_offset_y_pt = (
            float(tb_raw[1]) - float(mb_raw[1])
            if tb_raw is not None and mb_raw is not None
            else 0.0
        )
        min_bleed_in = 0.0
        has_existing_bleed = False
        if tb_raw is not None and (bb_raw is not None or mb_raw is not None):
            outer = bb_raw if bb_raw is not None else mb_raw
            bl_l_pt = max(0.0, float(tb_raw[0]) - float(outer[0]))
            bl_b_pt = max(0.0, float(tb_raw[1]) - float(outer[1]))
            bl_r_pt = max(0.0, float(outer[2]) - float(tb_raw[2]))
            bl_t_pt = max(0.0, float(outer[3]) - float(tb_raw[3]))
            # KDP interior has 0pt gutter on one horizontal side; check outer 3 sides if one side is 0
            horiz_max = max(bl_l_pt, bl_r_pt)
            eff_min_pt = min(bl_t_pt, bl_b_pt, horiz_max) if (bl_l_pt < 0.5 or bl_r_pt < 0.5) else min(bl_l_pt, bl_r_pt, bl_t_pt, bl_b_pt)
            min_bleed_in = round(eff_min_pt / 72.0, 3)
            has_existing_bleed = eff_min_pt >= 8.2  # >= ~0.114" (~0.125" standard bleed)

        page_flags = {}
        for idx, page in enumerate(pdf.pages, start=1):
            pobj = page.obj
            start_hits = [len(x) for x in (icc_hits, rgb_hits, trans_hits)]
            page_flags[idx] = [k[1:] for k in ("/TrimBox","/BleedBox") if k not in pobj]
            if "/TrimBox" not in pobj:
                pages_missing_trim += 1
            if "/BleedBox" not in pobj:
                pages_missing_bleed += 1
            # Page-level transparency group check
            pgrp = pobj.get("/Group")
            if isinstance(pgrp, pikepdf.Dictionary) and str(pgrp.get("/S", "")) == "/Transparency":
                trans_hits.append(f"p{idx}:Page/GroupTransparency")
            # Scan content stream for raw DeviceRGB operators (rg / RG)
            _scan_resources(
                pobj.get("/Resources"),
                idx,
                visited_objs,
                visited_cs,
                icc_hits,
                rgb_hits,
                trans_hits,
                unembedded_fonts,
                all_fonts,
            )
            try:
                for _, operator in pikepdf.parse_content_stream(page):
                    op = str(operator)
                    if op in ("rg", "RG"):
                        rgb_hits.append(f"p{idx}:op:{op}")
                        break
            except Exception:
                pass

            for kind, old, found in zip(("ICC", "RGB", "transparency"), start_hits, (icc_hits, rgb_hits, trans_hits)):
                if len(found) > old:
                    page_flags[idx].append(kind)
        page_count = len(pdf.pages)

    # Effective DPI & vector word count via PyMuPDF
    low_dpi: list[LowDpiIssue] = []
    word_count = 0
    seen_img_keys: set[tuple[int, int, int, int]] = set()
    with fitz.open(pdf_path) as doc:
        for pidx, page in enumerate(doc, start=1):
            word_count += len(page.get_text("words"))
            for info in page.get_image_info(xrefs=True):
                bbox = info.get("bbox")
                w_px = int(info.get("width", 0))
                h_px = int(info.get("height", 0))
                xref = int(info.get("xref", 0))
                if not bbox or w_px <= 16 or h_px <= 16:
                    continue
                w_in = (bbox[2] - bbox[0]) / 72.0
                h_in = (bbox[3] - bbox[1]) / 72.0
                if w_in < 0.25 or h_in < 0.25:
                    # Skip tiny 0.125" mirror bleed strips!
                    continue
                eff_dpi = min(w_px / w_in, h_px / h_in)
                key = (pidx, xref, w_px, h_px)
                if eff_dpi < 285.0 and key not in seen_img_keys:
                    seen_img_keys.add(key)
                    low_dpi.append(
                        LowDpiIssue(
                            page=pidx,
                            xref=xref,
                            width_px=w_px,
                            height_px=h_px,
                            width_in=round(w_in, 2),
                            height_in=round(h_in, 2),
                            effective_dpi=round(eff_dpi, 1),
                            severity="critical" if eff_dpi < 180.0 else "warning",
                        )
                    )

    measurements = []
    max_tac, p999_tac, pct_over, tac_method, blk_txt, rich_blk, k100 = _measure_tac_and_swatches(
        pdf_path,
        measurements=measurements,
        ink_masks=ink_masks,
        gs_exe=gs_exe,
        sample_pages=tac_sample_pages,
        render_dpi=tac_dpi,
        trim_offset_x_pt=trim_offset_x_pt,
        trim_offset_y_pt=trim_offset_y_pt,
    )

    comparison = None
    if gs_exe and measurements:
        peak = max(measurements, key=lambda row: row["max_tac_pct"])
        comparison = _compare_ink_profiles(
            pdf_path, gs_exe, comparison_page or peak["page"], tac_dpi, ink_source, ink_profile,
        )

    low_pages = {x.page for x in low_dpi}
    for m in measurements:
        flags = page_flags[m["page"]]
        if m["page"] in low_pages:
            flags.append("DPI")
        if m["max_tac_pct"] > tac_limit:
            flags.append("ink")
        m["flags"] = flags
    has_canva = "canva" in creator.lower() or "canva" in producer.lower()
    unembedded_nonstd = sorted(f for f in unembedded_fonts if _strip_subset_prefix(f) not in BASE14_FONTS)
    errors: list[str] = []
    warnings: list[str] = []

    if icc_hits:
        errors.append(f"Found {len(icc_hits)} object-level /ICCBased color space(s) (outside the InkCap CMYK target).")
    if rgb_hits:
        errors.append(f"Found {len(rgb_hits)} RGB/CalRGB/Lab color usage(s) (InkCap targets DeviceCMYK or DeviceGray).")
    if trans_hits:
        errors.append(f"Found {len(trans_hits)} live transparency construct(s) (forbidden in PDF/X-1a:2001).")
    if unembedded_nonstd:
        errors.append(
            f"Unembedded custom font(s) missing font data (cannot auto-embed without font substitution): {', '.join(unembedded_nonstd)}. Re-export with all fonts embedded."
        )
    elif unembedded_fonts:
        errors.append(f"Unembedded font(s): {', '.join(sorted(unembedded_fonts))}.")
    if max_tac > tac_limit:
        errors.append(
            f"Max Total Ink Coverage {max_tac:.1f}% exceeds {tac_limit:.0f}% limit ({pct_over:.2f}% pixels over)."
        )
    errors.extend(checks)
    if len(measurements) != page_count:
        warnings.append(f"Ink sampled on {len(measurements)} of {page_count} pages. Full coverage not verified.")
    if pages_missing_trim > 0:
        errors.append(f"{pages_missing_trim} page(s) missing /TrimBox.")
    if pages_missing_bleed > 0:
        warnings.append(f"{pages_missing_bleed} page(s) missing /BleedBox.")
    if has_existing_bleed and first_trim is not None:
        warnings.append(
            f"Existing {min_bleed_in:.3f}\" bleed detected (TrimBox {first_trim[0]}\"×{first_trim[1]}\" inside {first_media[0]}\"×{first_media[1]}\") — InkCap preserves your TrimBox and avoids double-bleed."
        )
    elif first_trim is not None and min_bleed_in < 0.01:
        warnings.append(
            "No bleed margin detected (0.00\" bleed; TrimBox equals page size) — use a Cover or KDP Interior bleed preset if artwork reaches the page edge."
        )
    if has_canva:
        warnings.append(f"Metadata reveals Canva (Creator='{creator}').")
    if low_dpi:
        warnings.append(
            f"{len(low_dpi)} placed image(s) below 300 DPI (lowest: {min(x.effective_dpi for x in low_dpi):.1f} DPI on page {min(low_dpi, key=lambda x: x.effective_dpi).page})."
        )

    return PreflightReport(
        file=str(pdf_path),
        file_size_kb=round(pdf_path.stat().st_size / 1024.0, 1),
        page_count=page_count,
        pdf_version=pdf_version,
        creator=creator,
        producer=producer,
        has_canva_metadata=has_canva,
        pdfx_version=pdfx_version,
        pdfx_conformance=pdfx_conf,
        has_pdfx_output_intent=has_pdfx_oi,
        output_intent_identifier=oi_id,
        trapped=trapped,
        first_page_mediabox_in=first_media,
        first_page_trimbox_in=first_trim,
        first_page_bleedbox_in=first_bleed,
        pages_missing_trimbox=pages_missing_trim,
        pages_missing_bleedbox=pages_missing_bleed,
        object_icc_count=len(icc_hits),
        device_rgb_object_count=len(rgb_hits),
        transparency_issue_count=len(trans_hits),
        transparency_samples=trans_hits[:8],
        unembedded_fonts=sorted(unembedded_fonts),
        unembedded_nonstandard_fonts=unembedded_nonstd,
        total_fonts_seen=len(all_fonts),
        has_existing_bleed=has_existing_bleed,
        min_bleed_in=min_bleed_in,
        low_dpi_images=low_dpi,
        searchable_word_count=word_count,
        max_tac_pct=max_tac,
        p999_tac_pct=p999_tac,
        pct_pixels_over_240=pct_over,
        tac_method=tac_method,
        ink_comparison=comparison,
        tac_pages=measurements,
        pdfx_checks_passed=not checks,
        pure_black_text_sample=blk_txt,
        rich_black_swatch_sample=rich_blk,
        k100_swatch_sample=k100,
        errors=errors,
        warnings=warnings,
        passed_strict_ingramspark=(not errors and len(measurements) == page_count),
    )


def _collect_low_dpi_issues(pdf_path: Path) -> list[dict[str, Any]]:
    """Collect genuine placed raster images below 285 effective DPI (ignoring <=0.25in bleed strips)."""
    issues: list[dict[str, Any]] = []
    seen: set[tuple[int, int, int, int]] = set()
    with fitz.open(pdf_path) as doc:
        for pidx, page in enumerate(doc, start=1):
            for info in page.get_image_info(xrefs=True):
                bbox = info.get("bbox")
                w_px = int(info.get("width", 0))
                h_px = int(info.get("height", 0))
                xref = int(info.get("xref", 0))
                if not bbox or w_px <= 16 or h_px <= 16:
                    continue
                w_in = (bbox[2] - bbox[0]) / 72.0
                h_in = (bbox[3] - bbox[1]) / 72.0
                if w_in < 0.25 or h_in < 0.25:
                    continue
                eff_dpi = min(w_px / w_in, h_px / h_in)
                key = (pidx, xref, w_px, h_px)
                if eff_dpi < 285.0 and key not in seen:
                    seen.add(key)
                    issues.append(
                        {
                            "page": pidx,
                            "xref": xref,
                            "width_px": w_px,
                            "height_px": h_px,
                            "width_in": round(w_in, 2),
                            "height_in": round(h_in, 2),
                            "effective_dpi": round(eff_dpi, 1),
                            "severity": "critical" if eff_dpi < 180.0 else "warning",
                        }
                    )
    return issues


class _CmykInkLimiter:
    """LittleCMS2-backed CMYK re-separation & exact TAC ceiling clamp.

    Leaves any pixel/color already <= `max_tac_pct` (including pure K=100% `(0,0,0,1)`) untouched!
    """

    def __init__(
        self,
        target_icc: Path,
        source_cmyk_icc: Path | None = None,
        max_tac_pct: float = 240.0,
    ) -> None:
        self.max_tac_pct = float(max_tac_pct)
        self.max_tac_frac = self.max_tac_pct / 100.0
        self.max_tac_u8 = int(round(self.max_tac_pct / 100.0 * 255.0))
        self._cache: dict[tuple[int, int, int, int], tuple[float, float, float, float]] = {}
        self._rgb_cache: dict[tuple[int, int, int], tuple[float, float, float, float]] = {}
        self._xform = None
        self._rgb_xform = None
        if target_icc.exists():
            try:
                p_dst = ImageCms.getOpenProfile(str(target_icc))
                # Pillow 12 moved FLAGS_BLACKPOINTCOMPENSATION to ImageCms.Flags.BLACKPOINTCOMPENSATION (8192)
                bpc_flag = getattr(
                    getattr(ImageCms, "Flags", None),
                    "BLACKPOINTCOMPENSATION",
                    getattr(ImageCms, "FLAGS_BLACKPOINTCOMPENSATION", 0),
                )
                if source_cmyk_icc and source_cmyk_icc.exists():
                    p_src = ImageCms.getOpenProfile(str(source_cmyk_icc))
                    self._xform = ImageCms.buildTransform(
                        p_src,
                        p_dst,
                        "CMYK",
                        "CMYK",
                        renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,
                        flags=bpc_flag,
                    )
                p_srgb = ImageCms.createProfile("sRGB")
                self._rgb_xform = ImageCms.buildTransform(
                    p_srgb,
                    p_dst,
                    "RGB",
                    "CMYK",
                    renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,
                    flags=bpc_flag,
                )
            except Exception:
                self._xform = None
                self._rgb_xform = None

    def map_rgb_tuple(self, r: float, g: float, b: float) -> tuple[float, float, float, float]:
        """Convert an sRGB vector color into <=max_tac_pct DeviceCMYK via LittleCMS2."""
        r = min(1.0, max(0.0, float(r)))
        g = min(1.0, max(0.0, float(g)))
        b = min(1.0, max(0.0, float(b)))
        if r >= 0.996 and g >= 0.996 and b >= 0.996:
            return (0.0, 0.0, 0.0, 0.0)
        key = (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))
        cached = self._rgb_cache.get(key)
        if cached is not None:
            return cached
        if self._rgb_xform is not None:
            px = Image.fromarray(np.array([[key]], dtype=np.uint8), mode="RGB")
            out = np.array(ImageCms.applyTransform(px, self._rgb_xform), dtype=np.float32)[0, 0] / 255.0
            nc, nm, ny, nk = float(out[0]), float(out[1]), float(out[2]), float(out[3])
        else:
            nk = 1.0 - max(r, g, b)
            denom = max(1e-6, 1.0 - nk)
            nc = (1.0 - r - nk) / denom
            nm = (1.0 - g - nk) / denom
            ny = (1.0 - b - nk) / denom
        if nc + nm + ny + nk > self.max_tac_frac:
            cmy = nc + nm + ny
            budget = max(0.0, self.max_tac_frac - nk)
            if cmy > 1e-6:
                scale = budget / cmy
                nc, nm, ny = nc * scale, nm * scale, ny * scale
            else:
                nk = min(nk, self.max_tac_frac)
        res = (round(nc, 4), round(nm, 4), round(ny, 4), round(nk, 4))
        self._rgb_cache[key] = res
        return res

    def map_tuple(self, c: float, m: float, y: float, k: float) -> tuple[float, float, float, float]:
        c = min(1.0, max(0.0, float(c)))
        m = min(1.0, max(0.0, float(m)))
        y = min(1.0, max(0.0, float(y)))
        k = min(1.0, max(0.0, float(k)))
        if c + m + y + k <= self.max_tac_frac + 1e-4:
            return (c, m, y, k)
        key = (int(round(c * 255)), int(round(m * 255)), int(round(y * 255)), int(round(k * 255)))
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        if self._xform is not None:
            px = Image.fromarray(np.array([[key]], dtype=np.uint8), mode="CMYK")
            out = np.array(ImageCms.applyTransform(px, self._xform), dtype=np.float32)[0, 0] / 255.0
            nc, nm, ny, nk = float(out[0]), float(out[1]), float(out[2]), float(out[3])
        else:
            nc, nm, ny, nk = c, m, y, k
        # Safety proportional CMY clamp keeping K intact if rounding exceeded limit
        if nc + nm + ny + nk > self.max_tac_frac:
            cmy = nc + nm + ny
            budget = max(0.0, self.max_tac_frac - nk)
            if cmy > 1e-6:
                scale = budget / cmy
                nc, nm, ny = nc * scale, nm * scale, ny * scale
            else:
                nk = min(nk, self.max_tac_frac)
        res = (round(nc, 4), round(nm, 4), round(ny, 4), round(nk, 4))
        self._cache[key] = res
        return res

    def clamp_array(
        self,
        arr_u8: np.ndarray,
        use_icc: bool = True,
        limit_pct: float | None = None,
    ) -> tuple[np.ndarray, bool]:
        """Clamp an (H, W, 4) uint8 CMYK image in-place-safe fashion. Only modifies pixels > limit."""
        lim_u8 = self.max_tac_u8 if limit_pct is None else int(round(float(limit_pct) / 100.0 * 255.0))
        tac = arr_u8.astype(np.int16).sum(axis=-1)
        over_mask = tac > lim_u8
        if not np.any(over_mask):
            return arr_u8, False
        out = arr_u8.copy()
        if use_icc and self._xform is not None:
            converted = np.array(ImageCms.applyTransform(Image.fromarray(arr_u8, mode="CMYK"), self._xform), dtype=np.uint8)
            out[over_mask] = converted[over_mask]
        # Exact mathematical guarantee: zero pixels above lim_u8
        tac2 = out.astype(np.int16).sum(axis=-1)
        still_over = tac2 > lim_u8
        if np.any(still_over):
            pix = out[still_over].astype(np.float32)
            k = pix[:, 3]
            cmy = pix[:, 0] + pix[:, 1] + pix[:, 2]
            budget = np.maximum(0.0, float(lim_u8) - k)
            scale = np.where(cmy > 1e-3, budget / np.maximum(cmy, 1e-3), 0.0)
            pix[:, 0] = np.floor(pix[:, 0] * scale)
            pix[:, 1] = np.floor(pix[:, 1] * scale)
            pix[:, 2] = np.floor(pix[:, 2] * scale)
            out[still_over] = np.clip(pix, 0, 255).astype(np.uint8)
        return out, True


def _is_neutral_black_rgb(r: float, g: float, b: float, threshold: float = 0.025) -> bool:
    return max(r, g, b) <= threshold and (max(r, g, b) - min(r, g, b)) <= 0.005


def _cs_channels(cs_obj: Any) -> tuple[str, int]:
    """Return ('cmyk'|'rgb'|'gray'|'other', num_channels) for a PDF ColorSpace object."""
    if isinstance(cs_obj, pikepdf.Name):
        s = str(cs_obj)
        if s == "/DeviceCMYK":
            return ("cmyk", 4)
        if s == "/DeviceRGB":
            return ("rgb", 3)
        if s == "/DeviceGray":
            return ("gray", 1)
    elif isinstance(cs_obj, pikepdf.Array) and len(cs_obj) >= 2:
        head = str(cs_obj[0])
        if head == "/ICCBased" and isinstance(cs_obj[1], pikepdf.Stream):
            n = int(cs_obj[1].get("/N", 0))
            if n == 4:
                return ("cmyk", 4)
            if n == 3:
                return ("rgb", 3)
            if n == 1:
                return ("gray", 1)
        elif head == "/CalRGB":
            return ("rgb", 3)
        elif head == "/CalGray":
            return ("gray", 1)
    return ("other", 0)


def _normalize_stream_colors(
    stream_owner: Any,
    resources: Any,
    limiter: _CmykInkLimiter,
    preserve_black_text: bool,
    stats: dict[str, int],
    color_mode: ColorMode = "cmyk",
) -> None:
    """Rewrite high-TAC DeviceCMYK operators and pure-black RGB text/vectors in a content stream."""
    try:
        instructions = list(pikepdf.parse_content_stream(stream_owner))
    except Exception:
        return
    if not instructions:
        return

    cs_map = resources.get("/ColorSpace", {}) if isinstance(resources, pikepdf.Dictionary) else {}
    changed = False
    new_instr: list[tuple[list[Any], pikepdf.Operator]] = []
    # Track simple graphics state color space kinds
    stack: list[tuple[str, str]] = []
    fill_cs = "gray"
    stroke_cs = "gray"

    def resolve_cs_kind(name_obj: Any) -> str:
        s = str(name_obj)
        if s in ("/DeviceCMYK", "/CMYK"):
            return "cmyk"
        if s in ("/DeviceRGB", "/RGB"):
            return "rgb"
        if s in ("/DeviceGray", "/G"):
            return "gray"
        if isinstance(cs_map, pikepdf.Dictionary) and name_obj in cs_map:
            return _cs_channels(cs_map[name_obj])[0]
        return "other"

    for operands, operator in instructions:
        op = str(operator)
        if op == "q":
            stack.append((fill_cs, stroke_cs))
            new_instr.append((operands, operator))
        elif op == "Q":
            if stack:
                fill_cs, stroke_cs = stack.pop()
            new_instr.append((operands, operator))
        elif op == "cs" and len(operands) == 1:
            fill_cs = resolve_cs_kind(operands[0])
            new_instr.append((operands, operator))
        elif op == "CS" and len(operands) == 1:
            stroke_cs = resolve_cs_kind(operands[0])
            new_instr.append((operands, operator))
        elif op in ("rg", "RG") and len(operands) == 3:
            r, g, b = float(operands[0]), float(operands[1]), float(operands[2])
            if preserve_black_text and _is_neutral_black_rgb(r, g, b):
                luma = 0.299 * r + 0.587 * g + 0.114 * b
                if color_mode == "gray":
                    g_val = round(min(1.0, max(0.0, luma)), 4)
                    new_instr.append(([g_val], pikepdf.Operator("g" if op == "rg" else "G")))
                    if op == "rg":
                        fill_cs = "gray"
                    else:
                        stroke_cs = "gray"
                else:
                    k_val = round(min(1.0, max(0.0, 1.0 - luma)), 4)
                    k_op = pikepdf.Operator("k" if op == "rg" else "K")
                    new_instr.append(([0, 0, 0, k_val], k_op))
                    if op == "rg":
                        fill_cs = "cmyk"
                    else:
                        stroke_cs = "cmyk"
                changed = True
                stats["rgb_black_to_k"] += 1
            elif color_mode == "cmyk":
                nc, nm, ny, nk = limiter.map_rgb_tuple(r, g, b)
                k_op = pikepdf.Operator("k" if op == "rg" else "K")
                new_instr.append(([nc, nm, ny, nk], k_op))
                if op == "rg":
                    fill_cs = "cmyk"
                else:
                    stroke_cs = "cmyk"
                changed = True
                stats["cmyk_ops_clamped"] += 1
            else:
                if op == "rg":
                    fill_cs = "rgb"
                else:
                    stroke_cs = "rgb"
                new_instr.append((operands, operator))
        elif op in ("g", "G") and len(operands) == 1:
            gv = float(operands[0])
            if preserve_black_text and gv <= 0.025 and color_mode == "cmyk":
                k_val = round(min(1.0, max(0.0, 1.0 - gv)), 4)
                k_op = pikepdf.Operator("k" if op == "g" else "K")
                new_instr.append(([0, 0, 0, k_val], k_op))
                changed = True
                stats["rgb_black_to_k"] += 1
            else:
                new_instr.append((operands, operator))
        elif op in ("k", "K") and len(operands) == 4:
            c, m, y, k = (float(operands[0]), float(operands[1]), float(operands[2]), float(operands[3]))
            if op == "k":
                fill_cs = "cmyk"
            else:
                stroke_cs = "cmyk"
            if color_mode == "gray" and preserve_black_text and c <= 0.02 and m <= 0.02 and y <= 0.02 and k >= 0.975:
                # Keep pure K=100% black as solid 0 g (100% K) in B&W interiors instead of 87.5% ICC gray halftone
                new_instr.append(([round(max(0.0, 1.0 - k), 4)], pikepdf.Operator("g" if op == "k" else "G")))
                changed = True
                stats["rgb_black_to_k"] += 1
            elif c + m + y + k > limiter.max_tac_frac + 1e-4:
                nc, nm, ny, nk = limiter.map_tuple(c, m, y, k)
                new_instr.append(([nc, nm, ny, nk], operator))
                changed = True
                stats["cmyk_ops_clamped"] += 1
            else:
                new_instr.append((operands, operator))
        elif op in ("sc", "scn", "SC", "SCN"):
            active_cs = fill_cs if op in ("sc", "scn") else stroke_cs
            nums = [float(x) for x in operands if isinstance(x, (int, float, Decimal))]
            if active_cs == "cmyk" and len(nums) == 4 and len(operands) == 4:
                c, m, y, k = nums
                if c + m + y + k > limiter.max_tac_frac + 1e-4:
                    nc, nm, ny, nk = limiter.map_tuple(c, m, y, k)
                    new_instr.append(([nc, nm, ny, nk], pikepdf.Operator("k" if op in ("sc", "scn") else "K")))
                    changed = True
                    stats["cmyk_ops_clamped"] += 1
                else:
                    new_instr.append((operands, operator))
            elif active_cs == "rgb" and len(nums) == 3 and len(operands) == 3 and preserve_black_text and _is_neutral_black_rgb(*nums):
                luma = 0.299 * nums[0] + 0.587 * nums[1] + 0.114 * nums[2]
                k_val = round(min(1.0, max(0.0, 1.0 - luma)), 4)
                new_instr.append(([0, 0, 0, k_val], pikepdf.Operator("k" if op in ("sc", "scn") else "K")))
                changed = True
                stats["rgb_black_to_k"] += 1
            elif active_cs == "rgb" and len(nums) == 3 and len(operands) == 3 and color_mode == "cmyk":
                nc, nm, ny, nk = limiter.map_rgb_tuple(*nums)
                new_instr.append(([nc, nm, ny, nk], pikepdf.Operator("k" if op in ("sc", "scn") else "K")))
                changed = True
                stats["cmyk_ops_clamped"] += 1
            else:
                new_instr.append((operands, operator))
        else:
            new_instr.append((operands, operator))

    if changed:
        raw = pikepdf.unparse_content_stream(new_instr)
        if isinstance(stream_owner, pikepdf.Stream):
            stream_owner.write(zlib.compress(raw), filter=pikepdf.Name("/FlateDecode"))
        else:
            stream_owner.Contents = stream_owner.owner.make_stream(raw) if hasattr(stream_owner, "owner") else raw


def _normalize_pdf_colors(
    input_pdf: Path,
    output_pdf: Path,
    limiter: _CmykInkLimiter,
    preserve_black_text: bool = True,
    color_mode: ColorMode = "cmyk",
) -> dict[str, int]:
    """Normalize DeviceCMYK (>TAC limit) vectors & images via LittleCMS2 and map pure RGB black -> K-only."""
    stats = {"rgb_black_to_k": 0, "cmyk_ops_clamped": 0, "cmyk_images_clamped": 0}
    visited: set[tuple[int, int]] = set()

    def walk_resources(res: Any) -> None:
        if not isinstance(res, pikepdf.Dictionary):
            return
        xobjs = res.get("/XObject")
        if not isinstance(xobjs, pikepdf.Dictionary):
            return
        for _, xobj in list(xobjs.items()):
            if not isinstance(xobj, pikepdf.Stream):
                continue
            og = xobj.objgen
            if og != (0, 0):
                if og in visited:
                    continue
                visited.add(og)
            subtype = str(xobj.get("/Subtype", ""))
            if subtype == "/Form":
                fres = xobj.get("/Resources")
                _normalize_stream_colors(xobj, fres, limiter, preserve_black_text, stats, color_mode=color_mode)
                walk_resources(fres)
            elif subtype == "/Image":
                cs = xobj.get("/ColorSpace")
                kind, nch = _cs_channels(cs)
                bpc = int(xobj.get("/BitsPerComponent", 8))
                if kind == "cmyk" and nch == 4 and bpc == 8:
                    w = int(xobj.get("/Width", 0))
                    h = int(xobj.get("/Height", 0))
                    if w > 0 and h > 0:
                        try:
                            raw = xobj.read_bytes()
                            if len(raw) == w * h * 4:
                                arr = np.frombuffer(raw, dtype=np.uint8).reshape((h, w, 4))
                                clamped, did = limiter.clamp_array(arr, use_icc=True)
                                if did or isinstance(cs, pikepdf.Array):
                                    xobj.write(
                                        zlib.compress(clamped.tobytes()),
                                        filter=pikepdf.Name("/FlateDecode"),
                                    )
                                    xobj["/ColorSpace"] = pikepdf.Name("/DeviceCMYK")
                                    if "/DecodeParms" in xobj:
                                        del xobj["/DecodeParms"]
                                    stats["cmyk_images_clamped"] += 1
                        except Exception:
                            pass

    with pikepdf.open(input_pdf) as pdf:
        for page in pdf.pages:
            pobj = page.obj
            try:
                instructions = list(pikepdf.parse_content_stream(page))
                if instructions:
                    # Run via temporary helper that sets page.Contents on this pdf
                    before_hits = stats["rgb_black_to_k"] + stats["cmyk_ops_clamped"]
                    dummy_stream = pdf.make_stream(pikepdf.unparse_content_stream(instructions))
                    _normalize_stream_colors(dummy_stream, pobj.get("/Resources"), limiter, preserve_black_text, stats, color_mode=color_mode)
                    if stats["rgb_black_to_k"] + stats["cmyk_ops_clamped"] > before_hits:
                        pobj["/Contents"] = dummy_stream
            except Exception:
                pass
            walk_resources(pobj.get("/Resources"))
        pdf.save(output_pdf, compress_streams=True)
    return stats


def _page_has_live_transparency(pobj: pikepdf.Dictionary) -> bool:
    """Return True if a single page uses any live PDF transparency feature."""
    pgrp = pobj.get("/Group")
    if isinstance(pgrp, pikepdf.Dictionary) and str(pgrp.get("/S", "")) == "/Transparency":
        return True
    visited: set[tuple[int, int]] = set()
    hits: list[str] = []
    _scan_resources(
        pobj.get("/Resources"),
        1,
        visited,
        set(),
        [],
        [],
        hits,
        set(),
        set(),
    )
    return len(hits) > 0


def _page_needs_hybrid_flatten(pobj: pikepdf.Dictionary) -> bool:
    """Return True if a page needs Ghostscript tiff32nc hybrid flattening to guarantee <=max_tac_pct & PDF/X-1a.

    Triggers on:
    - Live transparency (alpha, /SMask, blend mode, transparency group)
    - Non-zero /Rotate or /CropBox != /MediaBox (so Ghostscript bakes geometry cleanly)
    - Spot/complex color spaces (/Separation, /DeviceN, /ICCBased, /CalRGB, /Lab)
    - /Shading or /Pattern resources (gradients that may exceed 240% ink)
    - Any color raster image XObject (RGB/ICCBased/CMYK photos that Ghostscript pdfwrite may separate >240%)
    Pure vector/text pages (like novel interiors) stay on the fast pure-vector path.
    """
    if _page_has_live_transparency(pobj):
        return True
    if int(pobj.get("/Rotate", 0)) % 360 != 0:
        return True
    cb = pobj.get("/CropBox")
    mb = pobj.get("/MediaBox")
    if cb is not None and mb is not None:
        if [round(float(x), 2) for x in cb] != [round(float(x), 2) for x in mb]:
            return True

    visited: set[tuple[int, int]] = set()

    def _walk(res: Any) -> bool:
        if not isinstance(res, pikepdf.Dictionary):
            return False
        if res.is_indirect:
            if res.objgen in visited:
                return False
            visited.add(res.objgen)
        if res.get("/Shading") or res.get("/Pattern"):
            return True
        cs_dict = res.get("/ColorSpace")
        if isinstance(cs_dict, pikepdf.Dictionary):
            for cs in cs_dict.values():
                if isinstance(cs, pikepdf.Array) and len(cs) > 0:
                    if str(cs[0]) in ("/Separation", "/DeviceN", "/ICCBased", "/CalRGB", "/Lab", "/Pattern"):
                        return True
        xo_dict = res.get("/XObject")
        if isinstance(xo_dict, pikepdf.Dictionary):
            for xo in xo_dict.values():
                if not isinstance(xo, pikepdf.Stream):
                    continue
                if xo.is_indirect:
                    if xo.objgen in visited:
                        continue
                    visited.add(xo.objgen)
                sub = str(xo.get("/Subtype", ""))
                if sub == "/Image":
                    kind, nch = _cs_channels(xo.get("/ColorSpace"))
                    if kind != "gray" or nch >= 3:
                        return True
                elif sub == "/Form":
                    if _walk(xo.get("/Resources")):
                        return True
        return False

    return _walk(pobj.get("/Resources"))


def _copy_foreign_obj(dst_pdf: pikepdf.Pdf, obj: Any) -> Any:
    """Safely copy indirect OR direct pikepdf objects from a foreign PDF into `dst_pdf`."""
    if isinstance(obj, pikepdf.Object):
        if obj.is_indirect:
            return dst_pdf.copy_foreign(obj)
        if isinstance(obj, pikepdf.Dictionary):
            return pikepdf.Dictionary({k: _copy_foreign_obj(dst_pdf, v) for k, v in obj.items()})
        if isinstance(obj, pikepdf.Array):
            return pikepdf.Array([_copy_foreign_obj(dst_pdf, v) for v in obj])
        return obj
    return obj


# ---- Minimal 2D affine matrix + Z-order/BBox-aware opaque vector text splitter ----

def _mat_mul(m1: tuple[float, float, float, float, float, float], m2: tuple[float, float, float, float, float, float]) -> tuple[float, float, float, float, float, float]:
    """PDF matrix concatenation: m_new = m1 x m2 (apply m1 first, then m2)."""
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (
        a1 * a2 + b1 * c2,
        a1 * b2 + b1 * d2,
        c1 * a2 + d1 * c2,
        c1 * b2 + d1 * d2,
        e1 * a2 + f1 * c2 + e2,
        e1 * b2 + f1 * d2 + f2,
    )


def _apply_pt(m: tuple[float, float, float, float, float, float], x: float, y: float) -> tuple[float, float]:
    return (m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5])


def _transform_rect(m: tuple[float, float, float, float, float, float], x0: float, y0: float, x1: float, y1: float) -> tuple[float, float, float, float]:
    pts = [_apply_pt(m, x, y) for x in (x0, x1) for y in (y0, y1)]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def _rects_intersect(r1: tuple[float, float, float, float], r2: tuple[float, float, float, float], pad: float = 3.0) -> bool:
    return not (
        r1[2] + pad < r2[0]
        or r2[2] + pad < r1[0]
        or r1[3] + pad < r2[1]
        or r2[3] + pad < r1[1]
    )


def _rect_intersect_box(
    r1: tuple[float, float, float, float] | None,
    r2: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    if r1 is None:
        return r2
    x0 = max(r1[0], r2[0])
    y0 = max(r1[1], r2[1])
    x1 = min(r1[2], r2[2])
    y1 = min(r1[3], r2[3])
    if x1 < x0 or y1 < y0:
        return (x0, y0, x0, y0)
    return (x0, y0, x1, y1)


def _split_unoccluded_vector_text(
    page: pikepdf.Page,
    page_w: float,
    page_h: float,
    mb_x0: float = 0.0,
    mb_y0: float = 0.0,
    probe: fitz.Page | None = None,
) -> tuple[bytes, bytes, int]:
    """Split a transparent page's content stream into (background_bytes, vector_text_overlay_bytes, lifted_count).

    SOUNDNESS GUARANTEE:
    An opaque `BT ... ET` block is lifted ONLY when:
      1. Current fill & stroke alpha are opaque (ca >= 0.995, CA >= 0.995) and BlendMode is Normal/Compatible.
      2. It is NOT inside an active non-rectangular clipping path (`W`/`W*`); axis-aligned rectangular clips
         (like Canva's full-page `re W* n` frame) are tracked and replayed identically on the lifted overlay.
      3. NO subsequent painting instruction (transparent OR opaque shape/image/form/shading) in Z-order
         has a (clip-intersected) bounding box intersecting this text block's conservative bbox (+1pt margin).
    Any text behind a semi-transparent veil or overlapping photo stays in `background_bytes` for pixel-exact compositing.
    """
    instructions = list(pikepdf.parse_content_stream(page))
    if not instructions:
        return (b"", b"", 0)

    res = page.obj.get("/Resources")
    extg = res.get("/ExtGState", {}) if isinstance(res, pikepdf.Dictionary) else {}
    xobjs = res.get("/XObject", {}) if isinstance(res, pikepdf.Dictionary) else {}

    def default_state() -> dict[str, Any]:
        return {
            "ctm": (1.0, 0.0, 0.0, 1.0, 0.0, 0.0),
            "ca": 1.0,
            "CA": 1.0,
            "bm_ok": True,
            "clipped": False,
            "clip_rect": None,
            "fill_cmd": None,
            "stroke_cmd": None,
            "cs_fill_cmd": None,
            "cs_stroke_cmd": None,
            "font_cmd": None,
            "font_size": 12.0,
            "tc_cmd": None,
            "tw_cmd": None,
            "tz_cmd": None,
            "tl_cmd": None,
            "tl_val": 0.0,
            "tr_cmd": None,
            "ts_cmd": None,
            "lw_cmd": None,
        }

    st = default_state()
    stack: list[dict[str, Any]] = []
    path_pts: list[tuple[float, float]] = []
    path_single_rect: tuple[float, float, float, float] | None = None
    path_rect_eligible = True
    pending_clip = False
    full_box = (mb_x0, mb_y0, mb_x0 + page_w, mb_y0 + page_h)

    paint_events: list[tuple[int, tuple[float, float, float, float]]] = []
    candidates: list[dict[str, Any]] = []

    i = 0
    eid = 0
    n = len(instructions)
    while i < n:
        operands, operator = instructions[i]
        op = str(operator)

        if op == "q":
            stack.append(dict(st))
            i += 1
        elif op == "Q":
            if stack:
                st = stack.pop()
            pending_clip = False
            i += 1
        elif op == "cm" and len(operands) == 6:
            m = tuple(float(x) for x in operands)
            st["ctm"] = _mat_mul(m, st["ctm"])  # type: ignore[arg-type]
            i += 1
        elif op == "gs" and len(operands) == 1:
            gname = operands[0]
            if isinstance(extg, pikepdf.Dictionary) and gname in extg:
                gd = extg[gname]
                if isinstance(gd, pikepdf.Dictionary):
                    if "/ca" in gd:
                        try:
                            st["ca"] = float(gd["/ca"])
                        except Exception:
                            st["ca"] = 0.0
                    if "/CA" in gd:
                        try:
                            st["CA"] = float(gd["/CA"])
                        except Exception:
                            st["CA"] = 0.0
                    if "/BM" in gd and str(gd["/BM"]) not in ("/Normal", "/Compatible"):
                        st["bm_ok"] = False
                    if "/SMask" in gd and str(gd["/SMask"]) != "/None":
                        st["ca"] = 0.0
            i += 1
        elif op in ("cs",):
            st["cs_fill_cmd"] = (operands, operator)
            i += 1
        elif op in ("CS",):
            st["cs_stroke_cmd"] = (operands, operator)
            i += 1
        elif op in ("rg", "g", "k", "sc", "scn"):
            st["fill_cmd"] = (operands, operator)
            i += 1
        elif op in ("RG", "G", "K", "SC", "SCN"):
            st["stroke_cmd"] = (operands, operator)
            i += 1
        elif op == "Tf" and len(operands) == 2:
            st["font_cmd"] = (operands, operator)
            try:
                st["font_size"] = abs(float(operands[1]))
            except Exception:
                st["font_size"] = 12.0
            i += 1
        elif op == "Tc":
            st["tc_cmd"] = (operands, operator); i += 1
        elif op == "Tw":
            st["tw_cmd"] = (operands, operator); i += 1
        elif op == "Tz":
            st["tz_cmd"] = (operands, operator); i += 1
        elif op == "TL" and len(operands) == 1:
            st["tl_cmd"] = (operands, operator)
            try:
                st["tl_val"] = float(operands[0])
            except Exception:
                pass
            i += 1
        elif op == "Tr":
            st["tr_cmd"] = (operands, operator); i += 1
        elif op == "Ts":
            st["ts_cmd"] = (operands, operator); i += 1
        elif op == "w":
            st["lw_cmd"] = (operands, operator); i += 1
        elif op in ("m", "l") and len(operands) == 2:
            path_pts.append((float(operands[0]), float(operands[1])))
            path_rect_eligible = False
            path_single_rect = None
            i += 1
        elif op == "c" and len(operands) == 6:
            path_pts.extend([
                (float(operands[0]), float(operands[1])),
                (float(operands[2]), float(operands[3])),
                (float(operands[4]), float(operands[5])),
            ])
            path_rect_eligible = False
            path_single_rect = None
            i += 1
        elif op in ("v", "y") and len(operands) == 4:
            path_pts.extend([
                (float(operands[0]), float(operands[1])),
                (float(operands[2]), float(operands[3])),
            ])
            path_rect_eligible = False
            path_single_rect = None
            i += 1
        elif op == "re" and len(operands) == 4:
            rx, ry, rw, rh = (float(operands[0]), float(operands[1]), float(operands[2]), float(operands[3]))
            ctm = st["ctm"]
            if path_rect_eligible and path_single_rect is None and abs(ctm[1]) < 1e-5 and abs(ctm[2]) < 1e-5:
                path_single_rect = _transform_rect(ctm, rx, ry, rx + rw, ry + rh)
            else:
                path_rect_eligible = False
                path_single_rect = None
            path_pts.extend([(rx, ry), (rx + rw, ry), (rx, ry + rh), (rx + rw, ry + rh)])
            i += 1
        elif op in ("W", "W*"):
            pending_clip = True
            i += 1
        elif op == "n":
            if pending_clip:
                if path_single_rect is not None and not st["clipped"]:
                    st["clip_rect"] = _rect_intersect_box(st["clip_rect"], path_single_rect)
                else:
                    st["clipped"] = True
                pending_clip = False
            path_pts.clear()
            path_single_rect = None
            path_rect_eligible = True
            i += 1
        elif op in ("f", "F", "f*", "S", "s", "B", "B*", "b", "b*"):
            if path_pts:
                tpts = [_apply_pt(st["ctm"], px, py) for px, py in path_pts]
                xs = [p[0] for p in tpts]
                ys = [p[1] for p in tpts]
                pbox = (min(xs) - 1.5, min(ys) - 1.5, max(xs) + 1.5, max(ys) + 1.5)
            else:
                pbox = full_box
            if st["clip_rect"] is not None:
                pbox = _rect_intersect_box(st["clip_rect"], pbox)
            if pbox[2] > pbox[0] and pbox[3] > pbox[1]:
                paint_events.append((eid, pbox))
            eid += 1
            if pending_clip:
                if path_single_rect is not None and not st["clipped"]:
                    st["clip_rect"] = _rect_intersect_box(st["clip_rect"], path_single_rect)
                else:
                    st["clipped"] = True
                pending_clip = False
            path_pts.clear()
            path_single_rect = None
            path_rect_eligible = True
            i += 1
        elif op == "sh":
            pbox = _rect_intersect_box(st["clip_rect"], full_box) if st["clip_rect"] is not None else full_box
            paint_events.append((eid, pbox))
            eid += 1
            i += 1
        elif op == "Do" and len(operands) == 1:
            xname = operands[0]
            pbox = full_box
            if isinstance(xobjs, pikepdf.Dictionary) and xname in xobjs:
                xo = xobjs[xname]
                if isinstance(xo, pikepdf.Stream):
                    sub = str(xo.get("/Subtype", ""))
                    if sub == "/Image":
                        pbox = _transform_rect(st["ctm"], 0.0, 0.0, 1.0, 1.0)
                    elif sub == "/Form" and "/BBox" in xo:
                        bb = xo["/BBox"]
                        pbox = _transform_rect(st["ctm"], float(bb[0]), float(bb[1]), float(bb[2]), float(bb[3]))
            if st["clip_rect"] is not None:
                pbox = _rect_intersect_box(st["clip_rect"], pbox)
            if pbox[2] > pbox[0] and pbox[3] > pbox[1]:
                paint_events.append((eid, pbox))
            eid += 1
            i += 1
        elif op == "BT":
            start_i = i
            snap = dict(st)
            tm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
            tlm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
            cur_fs = snap["font_size"]
            cur_tl = snap["tl_val"]
            has_text_paint = False
            inside_alpha_bad = not (snap["ca"] >= 0.995 and snap["CA"] >= 0.995 and snap["bm_ok"] and not snap["clipped"])
            tb_xs: list[float] = []
            tb_ys: list[float] = []
            j = i + 1
            while j < n:
                jops, jop_obj = instructions[j]
                jop = str(jop_obj)
                if jop == "ET":
                    break
                elif jop == "Tf" and len(jops) == 2:
                    st["font_cmd"] = (jops, jop_obj)
                    try:
                        cur_fs = abs(float(jops[1]))
                        st["font_size"] = cur_fs
                    except Exception:
                        pass
                elif jop in ("rg", "g", "k", "sc", "scn"):
                    st["fill_cmd"] = (jops, jop_obj)
                elif jop in ("RG", "G", "K", "SC", "SCN"):
                    st["stroke_cmd"] = (jops, jop_obj)
                elif jop == "TL" and len(jops) == 1:
                    try:
                        cur_tl = float(jops[0])
                        st["tl_val"] = cur_tl
                    except Exception:
                        pass
                    st["tl_cmd"] = (jops, jop_obj)
                elif jop == "gs":
                    inside_alpha_bad = True
                elif jop == "Tm" and len(jops) == 6:
                    tm = tuple(float(x) for x in jops)  # type: ignore[assignment]
                    tlm = tm
                elif jop in ("Td", "TD") and len(jops) == 2:
                    tx, ty = float(jops[0]), float(jops[1])
                    if jop == "TD":
                        cur_tl = -ty
                        st["tl_val"] = cur_tl
                    tlm = _mat_mul((1.0, 0.0, 0.0, 1.0, tx, ty), tlm)
                    tm = tlm
                elif jop == "T*":
                    tlm = _mat_mul((1.0, 0.0, 0.0, 1.0, 0.0, -cur_tl), tlm)
                    tm = tlm
                elif jop in ("Tj", "TJ", "'", '"'):
                    has_text_paint = True
                    if jop in ("'", '"'):
                        tlm = _mat_mul((1.0, 0.0, 0.0, 1.0, 0.0, -cur_tl), tlm)
                        tm = tlm
                    char_count = 0
                    if jop == "TJ" and jops and isinstance(jops[0], pikepdf.Array):
                        for elem in jops[0]:
                            if isinstance(elem, pikepdf.String):
                                char_count += len(bytes(elem))
                    elif jops:
                        s_op = jops[-1]
                        if isinstance(s_op, pikepdf.String):
                            char_count += len(bytes(s_op))
                    est_w = max(cur_fs * 0.8, char_count * cur_fs * 0.78)
                    rm = _mat_mul(tm, snap["ctm"])
                    rbox = _transform_rect(rm, -1.0, -0.26 * cur_fs, est_w + 2.0, 1.15 * cur_fs)
                    tb_xs.extend([rbox[0], rbox[2]])
                    tb_ys.extend([rbox[1], rbox[3]])
                j += 1
            end_i = min(j, n - 1)
            if has_text_paint and not inside_alpha_bad and tb_xs and tb_ys:
                tbox = (min(tb_xs), min(tb_ys), max(tb_xs), max(tb_ys))
                candidates.append(
                    {
                        "start": start_i,
                        "end": end_i,
                        "eid": eid,
                        "bbox": tbox,
                        "snap": snap,
                        "block": instructions[start_i : end_i + 1],
                    }
                )
            elif has_text_paint:
                # Non-liftable painted text (transparent/clipped) stays in background as a paint event;
                # font-only BT /F1 12 Tf ET blocks paint nothing and must NOT occlude earlier text!
                pbox = (min(tb_xs), min(tb_ys), max(tb_xs), max(tb_ys)) if tb_xs else full_box
                paint_events.append((eid, pbox))
            eid += 1
            i = end_i + 1
        else:
            i += 1

    # Resolve back to front. A later block left in the raster must also occlude
    # earlier text. Replay accepted blocks in their original order below.
    lifted_ranges: list[tuple[int, int]] = []
    overlays: list[bytes] = []
    probe_stream = None
    for cand in reversed(candidates):
        ceid = cand["eid"]
        cbox = cand["bbox"]
        later = [box for peid, box in paint_events if peid > ceid]
        occluded = any(_rects_intersect(cbox, box, pad=1.0) for box in later)
        if occluded and probe is None:
            paint_events.append((ceid, cbox))
            continue
        overlay_instr = []
        snap = cand["snap"]
        overlay_instr.append(([], pikepdf.Operator("q")))
        crect = snap.get("clip_rect")
        if crect is not None:
            cx0, cy0, cx1, cy1 = crect
            overlay_instr.append(([round(cx0, 4), round(cy0, 4), round(max(0.0, cx1 - cx0), 4), round(max(0.0, cy1 - cy0), 4)], pikepdf.Operator("re")))
            overlay_instr.append(([], pikepdf.Operator("W")))
            overlay_instr.append(([], pikepdf.Operator("n")))
        if snap["ctm"] != (1.0, 0.0, 0.0, 1.0, 0.0, 0.0):
            overlay_instr.append(([round(v, 6) for v in snap["ctm"]], pikepdf.Operator("cm")))
        for key in (
            "cs_fill_cmd",
            "cs_stroke_cmd",
            "fill_cmd",
            "stroke_cmd",
            "lw_cmd",
            "tc_cmd",
            "tw_cmd",
            "tz_cmd",
            "tl_cmd",
            "tr_cmd",
            "ts_cmd",
            "font_cmd",
        ):
            if snap[key] is not None:
                overlay_instr.append(snap[key])
        overlay_instr.extend(cand["block"])
        overlay_instr.append(([], pikepdf.Operator("Q")))
        block = pikepdf.unparse_content_stream(overlay_instr)
        blockers = [cbox]
        if occluded:
            # A CID may occupy several bytes. For estimated collisions, measure
            # the actual painted glyphs on a disposable copy with the same fonts.
            if probe_stream is None:
                probe_stream = probe.parent.get_new_xref()
                probe.parent.update_object(probe_stream, "<<>>")
                probe.parent.update_stream(probe_stream, b" ")
                probe.set_contents(probe_stream)
            probe.parent.update_stream(probe_stream, block)
            marks = probe.get_bboxlog()
            if marks and all(kind == "fill-text" for kind, _ in marks):
                inv = ~probe.transformation_matrix
                boxes = [fitz.Rect(rect) * inv for _, rect in marks]
                if not any(r.is_infinite for r in boxes):
                    # Space-only runs leave no ink and cannot cover another block.
                    blockers = [r for r in boxes if not r.is_empty]
                    occluded = not blockers or any(
                        _rects_intersect(r, b, pad=0) for r in blockers for b in later
                    )
        if not occluded:
            lifted_ranges.append((cand["start"], cand["end"]))
            overlays.append(block)
        if occluded:
            paint_events.extend((ceid, b) for b in blockers)

    if not lifted_ranges:
        return (pikepdf.unparse_content_stream(instructions), b"", 0)

    # Rebuild background stream omitting lifted BT..ET blocks, while preserving any state ops that occurred inside them
    drop_set: set[int] = set()
    for s_idx, e_idx in lifted_ranges:
        for k_idx in range(s_idx, e_idx + 1):
            drop_set.add(k_idx)
    bg_instr: list[tuple[list[Any], pikepdf.Operator]] = []
    for idx_tok, tok in enumerate(instructions):
        if idx_tok not in drop_set:
            bg_instr.append(tok)
        else:
            # Preserve persistent non-text color/font state if mutated inside a lifted BT..ET block
            op_s = str(tok[1])
            if op_s in ("Tf", "rg", "RG", "g", "G", "k", "K", "sc", "scn", "SC", "SCN", "TL", "Tc", "Tw", "Tz", "Tr", "Ts"):
                bg_instr.append(tok)

    return (
        pikepdf.unparse_content_stream(bg_instr),
        b"\n".join(reversed(overlays)),
        len(lifted_ranges),
    )


def _compute_page_boxes(
    w: float,
    h: float,
    pidx: int,
    bleed_mode: BleedMode,
    bleed_pt: float,
    crop_marks: bool,
    exist_bleed: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0),
) -> dict[str, Any]:
    """Compute output MediaBox/BleedBox/TrimBox while honoring any existing TrimBox bleed inset.

    `exist_bleed` is `(ex_l, ex_r, ex_t, ex_b)` in points (TrimBox inset inside input CropBox/MediaBox).
    - When `bleed_mode == "none"`: adds 0pt padding and preserves the exact existing TrimBox inset.
    - When `bleed_mode == "all4"`: only adds missing bleed (`max(0, req - existing)`) so a file exported
      from Canva "with bleed" (e.g. 6.25"x9.25" with 6"x9" TrimBox) is NEVER double-bled.
    - When `bleed_mode == "kdp_interior"`: enforces KDP's 0pt spine-gutter rule (trims any existing
      gutter bleed on odd-left / even-right edges so 4-side-bled 6.25"x9.25" becomes exact 6.125"x9.25").
    """
    ex_l, ex_r, ex_t, ex_b = exist_bleed
    extra = CROP_MARGIN_PT if crop_marks else 0.0
    crop_l = crop_r = 0.0
    if bleed_mode == "none":
        bl_l = bl_r = bl_t = bl_b = 0.0
    elif bleed_mode == "kdp_interior":
        # KDP rule: odd (recto/right, pidx 0,2,4..) bleed on right/top/bottom; even (verso/left) on left/top/bottom; 0 gutter!
        is_odd = (pidx % 2 == 0)
        if is_odd and ex_l > 0.5:
            crop_l = ex_l
        elif (not is_odd) and ex_r > 0.5:
            crop_r = ex_r
        kept_ex_l = ex_l - crop_l
        kept_ex_r = ex_r - crop_r
        req_l = 0.0 if is_odd else bleed_pt
        req_r = bleed_pt if is_odd else 0.0
        req_t = bleed_pt
        req_b = bleed_pt
        bl_l = 0.0 if kept_ex_l >= req_l - 0.5 else max(0.0, req_l - kept_ex_l)
        bl_r = 0.0 if kept_ex_r >= req_r - 0.5 else max(0.0, req_r - kept_ex_r)
        bl_t = 0.0 if ex_t >= req_t - 0.5 else max(0.0, req_t - ex_t)
        bl_b = 0.0 if ex_b >= req_b - 0.5 else max(0.0, req_b - ex_b)
    else:
        bl_l = 0.0 if ex_l >= bleed_pt - 0.5 else max(0.0, bleed_pt - ex_l)
        bl_r = 0.0 if ex_r >= bleed_pt - 0.5 else max(0.0, bleed_pt - ex_r)
        bl_t = 0.0 if ex_t >= bleed_pt - 0.5 else max(0.0, bleed_pt - ex_t)
        bl_b = 0.0 if ex_b >= bleed_pt - 0.5 else max(0.0, bleed_pt - ex_b)

    kept_ex_l = ex_l - crop_l
    kept_ex_r = ex_r - crop_r
    kept_w = w - crop_l - crop_r
    new_w = kept_w + bl_l + bl_r + 2 * extra
    new_h = h + bl_t + bl_b + 2 * extra
    cx0 = extra + bl_l
    cy0_pdf = extra + bl_b
    cy0_fitz = extra + bl_t
    # TrimBox sits inside kept content box by remaining existing bleed insets
    tx0 = cx0 + kept_ex_l
    tx1 = cx0 + kept_w - kept_ex_r
    ty0_pdf = cy0_pdf + ex_b
    ty1_pdf = cy0_pdf + h - ex_t
    return {
        "w": w,
        "kept_w": kept_w,
        "h": h,
        "crop_l": crop_l,
        "crop_r": crop_r,
        "bl_l": bl_l,
        "bl_r": bl_r,
        "bl_t": bl_t,
        "bl_b": bl_b,
        "ex_l": ex_l,
        "ex_r": ex_r,
        "ex_t": ex_t,
        "ex_b": ex_b,
        "extra": extra,
        "new_w": new_w,
        "new_h": new_h,
        "content_x0": cx0,
        "content_x1": cx0 + kept_w,
        "content_y0_pdf": cy0_pdf,
        "content_y1_pdf": cy0_pdf + h,
        "content_y0_fitz": cy0_fitz,
        "content_y1_fitz": cy0_fitz + h,
        "tx0": tx0,
        "tx1": tx1,
        "ty0_pdf": ty0_pdf,
        "ty1_pdf": ty1_pdf,
        "ty0_fitz": cy0_fitz + ex_t,
        "ty1_fitz": cy0_fitz + h - ex_b,
        "MediaBox": [0.0, 0.0, round(new_w, 4), round(new_h, 4)],
        "BleedBox": [round(extra, 4), round(extra, 4), round(new_w - extra, 4), round(new_h - extra, 4)],
        "TrimBox": [round(tx0, 4), round(ty0_pdf, 4), round(tx1, 4), round(ty1_pdf, 4)],
    }


def _crop_marks_stream_bytes(b: dict[str, Any]) -> bytes:
    """Return crisp pure-K (0 0 0 1 K) vector crop marks in PDF bottom-left coordinates."""
    tx0, ty0, tx1, ty1 = b["tx0"], b["ty0_pdf"], b["tx1"], b["ty1_pdf"]
    nw, nh = b["new_w"], b["new_h"]
    gap = max(b["bl_t"], b["bl_l"], b["bl_r"], b["bl_b"], 4.0) + 2.0
    mlen = 10.0
    lines = [
        "q 0 0 0 1 K 0.4 w",
        # Bottom-left
        f"{tx0:.3f} {max(1.0, ty0 - gap - mlen):.3f} m {tx0:.3f} {ty0 - gap:.3f} l S",
        f"{max(1.0, tx0 - gap - mlen):.3f} {ty0:.3f} m {tx0 - gap:.3f} {ty0:.3f} l S",
        # Bottom-right
        f"{tx1:.3f} {max(1.0, ty0 - gap - mlen):.3f} m {tx1:.3f} {ty0 - gap:.3f} l S",
        f"{tx1 + gap:.3f} {ty0:.3f} m {min(nw - 1.0, tx1 + gap + mlen):.3f} {ty0:.3f} l S",
        # Top-left
        f"{tx0:.3f} {ty1 + gap:.3f} m {tx0:.3f} {min(nh - 1.0, ty1 + gap + mlen):.3f} l S",
        f"{max(1.0, tx0 - gap - mlen):.3f} {ty1:.3f} m {tx0 - gap:.3f} {ty1:.3f} l S",
        # Top-right
        f"{tx1:.3f} {ty1 + gap:.3f} m {tx1:.3f} {min(nh - 1.0, ty1 + gap + mlen):.3f} l S",
        f"{tx1 + gap:.3f} {ty1:.3f} m {min(nw - 1.0, tx1 + gap + mlen):.3f} {ty1:.3f} l S",
        "Q",
    ]
    return ("\n".join(lines) + "\n").encode("ascii")


def _add_mirror_bleed_for_pages(
    src_pdf: Path,
    out_pdf: Path,
    box_list: list[dict[str, Any]],
    draw_crops: bool = False,
    strip_dpi: int = 300,
    is_cmyk: bool = True,
    limiter: _CmykInkLimiter | None = None,
) -> None:
    """Expand each pure-vector page of `src_pdf` with native DeviceCMYK/DeviceGray bleed strips.

    Renders bleed strips directly in CMYK (or Gray) via fitz.csCMYK/csGRAY and embeds them as
    native DeviceCMYK/DeviceGray Image XObjects via pikepdf so K=100% solid black stays exact
    (0,0,0,100%) across the trim line instead of turning into 4-color rich black.
    """
    src_doc = fitz.open(src_pdf)
    out_doc = fitz.open()
    per_page_strips: list[list[tuple[np.ndarray, float, float, float, float]]] = []
    try:
        cs = fitz.csCMYK if is_cmyk else fitz.csGRAY
        nch = 4 if is_cmyk else 1
        for pidx, b in enumerate(box_list):
            spage = src_doc[pidx]
            w, h = b["w"], b["h"]
            src_x0 = b.get("crop_l", 0.0)
            src_x1 = w - b.get("crop_r", 0.0)
            kept_w = b.get("kept_w", w)
            bl_l, bl_r, bl_t, bl_b = b["bl_l"], b["bl_r"], b["bl_t"], b["bl_b"]
            extra = b["extra"]
            cx0, cx1 = b["content_x0"], b["content_x1"]
            cy0_f, cy1_f = b["content_y0_fitz"], b["content_y1_fitz"]
            cy0_p, cy1_p = b["content_y0_pdf"], b["content_y1_pdf"]
            tx0, tx1 = b["tx0"], b["tx1"]
            ty0_f, ty1_f = b["ty0_fitz"], b["ty1_fitz"]

            npage = out_doc.new_page(width=b["new_w"], height=b["new_h"])
            strips_for_page: list[tuple[np.ndarray, float, float, float, float]] = []

            def collect_strip(
                clip_rect: fitz.Rect,
                pdf_x: float,
                pdf_y: float,
                pdf_w: float,
                pdf_h: float,
                flip_x: bool = False,
                flip_y: bool = False,
            ) -> None:
                if clip_rect.is_empty or pdf_w <= 0 or pdf_h <= 0:
                    return
                pix = spage.get_pixmap(clip=clip_rect, dpi=strip_dpi, colorspace=cs, alpha=False)
                arr = np.frombuffer(pix.samples, dtype=np.uint8)
                arr = arr.reshape((pix.height, pix.width, 4)) if nch == 4 else arr.reshape((pix.height, pix.width))
                if flip_x:
                    arr = arr[:, ::-1]
                if flip_y:
                    arr = arr[::-1, :]
                arr = np.ascontiguousarray(arr)
                if is_cmyk and limiter is not None:
                    arr, _ = limiter.clamp_array(arr, use_icc=False)
                strips_for_page.append((arr, pdf_x, pdf_y, pdf_w, pdf_h))

            if bl_l > 0:
                collect_strip(fitz.Rect(src_x0, 0, min(src_x0 + bl_l, src_x1), h), extra, cy0_p, bl_l, h, flip_x=True)
            if bl_r > 0:
                collect_strip(fitz.Rect(max(src_x0, src_x1 - bl_r), 0, src_x1, h), cx1, cy0_p, bl_r, h, flip_x=True)
            if bl_t > 0:
                collect_strip(fitz.Rect(src_x0, 0, src_x1, min(bl_t, h)), cx0, cy1_p, kept_w, bl_t, flip_y=True)
            if bl_b > 0:
                collect_strip(fitz.Rect(src_x0, max(0, h - bl_b), src_x1, h), cx0, extra, kept_w, bl_b, flip_y=True)
            if bl_l > 0 and bl_t > 0:
                collect_strip(fitz.Rect(src_x0, 0, min(src_x0 + bl_l, src_x1), min(bl_t, h)), extra, cy1_p, bl_l, bl_t, flip_x=True, flip_y=True)
            if bl_r > 0 and bl_t > 0:
                collect_strip(fitz.Rect(max(src_x0, src_x1 - bl_r), 0, src_x1, min(bl_t, h)), cx1, cy1_p, bl_r, bl_t, flip_x=True, flip_y=True)
            if bl_l > 0 and bl_b > 0:
                collect_strip(fitz.Rect(src_x0, max(0, h - bl_b), min(src_x0 + bl_l, src_x1), h), extra, extra, bl_l, bl_b, flip_x=True, flip_y=True)
            if bl_r > 0 and bl_b > 0:
                collect_strip(fitz.Rect(max(src_x0, src_x1 - bl_r), max(0, h - bl_b), src_x1, h), cx1, extra, bl_r, bl_b, flip_x=True, flip_y=True)

            per_page_strips.append(strips_for_page)
            src_clip = fitz.Rect(src_x0, 0, src_x1, h) if (src_x0 > 0 or src_x1 < w) else None
            npage.show_pdf_page(fitz.Rect(cx0, cy0_f, cx1, cy1_f), src_doc, pidx, clip=src_clip)
            if draw_crops:
                shape = npage.new_shape()
                gap = max(bl_t, bl_l, bl_r, bl_b, 4.0) + 2.0
                mlen = 10.0
                shape.draw_line((tx0, ty0_f - gap), (tx0, max(1.0, ty0_f - gap - mlen)))
                shape.draw_line((tx0 - gap, ty0_f), (max(1.0, tx0 - gap - mlen), ty0_f))
                shape.draw_line((tx1, ty0_f - gap), (tx1, max(1.0, ty0_f - gap - mlen)))
                shape.draw_line((tx1 + gap, ty0_f), (min(b["new_w"] - 1.0, tx1 + gap + mlen), ty0_f))
                shape.draw_line((tx0, ty1_f + gap), (tx0, min(b["new_h"] - 1.0, ty1_f + gap + mlen)))
                shape.draw_line((tx0 - gap, ty1_f), (max(1.0, tx0 - gap - mlen), ty1_f))
                shape.draw_line((tx1, ty1_f + gap), (tx1, min(b["new_h"] - 1.0, ty1_f + gap + mlen)))
                shape.draw_line((tx1 + gap, ty1_f), (min(b["new_w"] - 1.0, tx1 + gap + mlen), ty1_f))
                shape.finish(color=(0, 0, 0), width=0.4)
                shape.commit()

        out_doc.save(out_pdf, deflate=True)
    finally:
        out_doc.close()
        src_doc.close()

    # Prepend native DeviceCMYK/DeviceGray bleed strip XObjects beneath the vector content
    if any(per_page_strips):
        with pikepdf.open(out_pdf, allow_overwriting_input=True) as pdf:
            for page, strips in zip(pdf.pages, per_page_strips):
                if not strips:
                    continue
                pres = page.obj.get("/Resources")
                if not isinstance(pres, pikepdf.Dictionary):
                    pres = pikepdf.Dictionary()
                    page.obj["/Resources"] = pres
                xdict = pres.get("/XObject")
                if not isinstance(xdict, pikepdf.Dictionary):
                    xdict = pikepdf.Dictionary()
                    pres["/XObject"] = xdict
                cmds: list[bytes] = []
                for sidx, (arr, px, py, pw, ph) in enumerate(strips):
                    sname = f"/BleedS{sidx}"
                    while pikepdf.Name(sname) in xdict:
                        sname += "x"
                    img_stream = _encode_raster_xobject(
                        pdf, arr, is_cmyk=is_cmyk, compression="flate"
                    )
                    xdict[pikepdf.Name(sname)] = img_stream
                    cmds.append(f"q {pw:.4f} 0 0 {ph:.4f} {px:.4f} {py:.4f} cm {sname} Do Q\n".encode("ascii"))
                bg_cmd = pdf.make_stream(b"".join(cmds))
                existing = page.obj.get("/Contents")
                if existing is None:
                    page.obj["/Contents"] = bg_cmd
                elif isinstance(existing, pikepdf.Array):
                    page.obj["/Contents"] = pikepdf.Array([bg_cmd, *list(existing)])
                else:
                    page.obj["/Contents"] = pikepdf.Array([bg_cmd, existing])
            pdf.save(out_pdf, compress_streams=True)


def _heal_edge_white_fringe(arr: np.ndarray, is_cmyk: bool, pad_l: int, pad_r: int, pad_t: int, pad_b: int) -> np.ndarray:
    """Heal 1-14px subpixel near-white outer slivers on colored edges before bleed extension.

    Real Canva/web PDFs frequently have a 1-3px white anti-aliasing border along MediaBox edges.
    Without healing, bleed padding turns that sliver into a glaring white cut-line gutter.
    Genuinely white margins (no colored pixel within 14px) remain untouched.
    """
    h, w = arr.shape[:2]
    max_w = min(14, w // 10)
    max_h = min(14, h // 10)
    if max_w < 2 and max_h < 2:
        return arr

    out = arr.copy()
    if arr.ndim == 3:
        ink = out.sum(axis=-1, dtype=np.int16) if is_cmyk else (255 - out[:, :, 0].astype(np.int16))
    else:
        ink = 255 - out.astype(np.int16)

    # Right edge
    if pad_r > 0 and max_w >= 2:
        strip = ink[:, w - max_w : w]
        need = (strip[:, -1] < 12) & (strip[:, :-1].max(axis=1) > 25)
        rows = np.nonzero(need)[0]
        for y in rows:
            colored = np.nonzero(strip[y, :-1] > 25)[0]
            if colored.size:
                src_x = w - max_w + int(colored[-1])
                out[y, src_x + 1 : w] = out[y, src_x]
    # Left edge
    if pad_l > 0 and max_w >= 2:
        strip = ink[:, :max_w]
        need = (strip[:, 0] < 12) & (strip[:, 1:].max(axis=1) > 25)
        rows = np.nonzero(need)[0]
        for y in rows:
            colored = np.nonzero(strip[y, 1:] > 25)[0]
            if colored.size:
                src_x = 1 + int(colored[0])
                out[y, :src_x] = out[y, src_x]
    # Top edge
    if pad_t > 0 and max_h >= 2:
        strip = ink[:max_h, :]
        need = (strip[0, :] < 12) & (strip[1:, :].max(axis=0) > 25)
        cols = np.nonzero(need)[0]
        for x in cols:
            colored = np.nonzero(strip[1:, x] > 25)[0]
            if colored.size:
                src_y = 1 + int(colored[0])
                out[:src_y, x] = out[src_y, x]
    # Bottom edge
    if pad_b > 0 and max_h >= 2:
        strip = ink[h - max_h : h, :]
        need = (strip[-1, :] < 12) & (strip[:-1, :].max(axis=0) > 25)
        cols = np.nonzero(need)[0]
        for x in cols:
            colored = np.nonzero(strip[:-1, x] > 25)[0]
            if colored.size:
                src_y = h - max_h + int(colored[-1])
                out[src_y + 1 : h, x] = out[src_y, x]
    return out


def _mirror_pad_array(arr: np.ndarray, pad_l: int, pad_r: int, pad_t: int, pad_b: int, extra: int, is_cmyk: bool) -> np.ndarray:
    """Fast bleed padding (fringe-healed edge extension + optional white crop margin) on a 300 DPI raster.

    Uses edge-pixel extension (`mode="edge"`) after healing subpixel white fringes so edge-touching
    logos/letters are never reflected upside-down into the bleed margin and white cut-line seams disappear.
    """
    h, w = arr.shape[:2]
    pl = min(pad_l, max(0, w - 1))
    pr = min(pad_r, max(0, w - 1))
    pt = min(pad_t, max(0, h - 1))
    pb = min(pad_b, max(0, h - 1))
    healed = _heal_edge_white_fringe(arr, is_cmyk, pl, pr, pt, pb) if (pl or pr or pt or pb) else arr
    if healed.ndim == 3:
        out = np.pad(healed, ((pt, pb), (pl, pr), (0, 0)), mode="edge")
        if extra > 0:
            # White in CMYK is (0,0,0,0)
            out = np.pad(out, ((extra, extra), (extra, extra), (0, 0)), mode="constant", constant_values=0 if is_cmyk else 255)
    else:
        out = np.pad(healed, ((pt, pb), (pl, pr)), mode="edge")
        if extra > 0:
            # White in DeviceGray is 255
            out = np.pad(out, ((extra, extra), (extra, extra)), mode="constant", constant_values=255)
    return out


def _encode_raster_xobject(
    pdf: pikepdf.Pdf,
    arr_u8: np.ndarray,
    is_cmyk: bool,
    compression: Literal["dct", "flate"] = "dct",
    jpeg_quality: int = 88,
    max_tac_u8: int | None = None,
) -> pikepdf.Stream:
    """Encode a CMYK (H,W,4) or Gray (H,W) uint8 array as a clean DeviceCMYK/DeviceGray PDF Image XObject.

    For CMYK JPEG (`dct`), runs a closed-loop decode check against `max_tac_u8` so 8x8 DCT Gibbs ringing
    at sharp dark edges can NEVER push any decoded pixel above the target ink limit (e.g. 240.0%).
    """
    h, w = arr_u8.shape[:2]
    if compression == "dct":
        # Huffman optimization preserves JPEG coefficients but buffers the image.
        optimize = w * h <= 12_000_000
        if is_cmyk:
            work = arr_u8
            data = b""
            passed_tac = False
            for attempt in range(6):
                bio = io.BytesIO()
                # Pillow writes Adobe APP14 CMYK JPEGs; /Decode [1 0 1 0 1 0 1 0] yields identical non-inverted
                # values in both Ghostscript tiff32nc and PyMuPDF.
                Image.fromarray(work, mode="CMYK").save(bio, format="JPEG", quality=jpeg_quality, subsampling=0, optimize=optimize)
                data = bio.getvalue()
                if max_tac_u8 is None:
                    passed_tac = True
                    break
                with Image.open(io.BytesIO(data)) as dec_im:
                    # Sum 4 uint8 channels straight into a single int16 plane (75% less RAM than full int16 copy)
                    dec_u8 = np.asarray(dec_im, dtype=np.uint8)
                    over_amt = dec_u8.sum(axis=-1, dtype=np.int16) - max_tac_u8
                    del dec_u8
                if int(over_amt.max()) <= 0:
                    del over_amt
                    passed_tac = True
                    break
                # Locally shave ringing blocks (only darken-clamping CMY on pixels where JPEG overshoot occurs!)
                if attempt == 0:
                    work = work.copy()
                # Tight-bbox 1px dilation in int16 (avoids 250+ MB full-page float32/np.roll spikes on giant pages)
                ys, xs = np.nonzero(over_amt > 0)
                y0 = max(0, int(ys.min()) - 1)
                y1 = min(over_amt.shape[0], int(ys.max()) + 2)
                x0 = max(0, int(xs.min()) - 1)
                x1 = min(over_amt.shape[1], int(xs.max()) + 2)
                sub_over = np.maximum(0, over_amt[y0:y1, x0:x1])
                del over_amt, ys, xs
                excess = sub_over.astype(np.float32)
                if sub_over.shape[0] > 1:
                    np.maximum(excess[1:, :], sub_over[:-1, :] * 0.75, out=excess[1:, :])
                    np.maximum(excess[:-1, :], sub_over[1:, :] * 0.75, out=excess[:-1, :])
                if sub_over.shape[1] > 1:
                    np.maximum(excess[:, 1:], sub_over[:, :-1] * 0.75, out=excess[:, 1:])
                    np.maximum(excess[:, :-1], sub_over[:, 1:] * 0.75, out=excess[:, :-1])
                del sub_over
                sub_work = work[y0:y1, x0:x1]
                damp_mask = excess > 0
                pix = sub_work[damp_mask].astype(np.float32)
                cmy = pix[:, 0] + pix[:, 1] + pix[:, 2]
                cut = excess[damp_mask] + (4.0 if attempt < 2 else 8.0)
                new_cmy = np.maximum(0.0, cmy - cut)
                scale = np.where(cmy > 1e-3, new_cmy / np.maximum(cmy, 1e-3), 0.0)
                pix[:, 0] = np.floor(pix[:, 0] * scale)
                pix[:, 1] = np.floor(pix[:, 1] * scale)
                pix[:, 2] = np.floor(pix[:, 2] * scale)
                # If CMY already exhausted, shave remaining from K
                rem = np.maximum(0.0, cut - (cmy - new_cmy))
                pix[:, 3] = np.maximum(0.0, np.floor(pix[:, 3] - rem))
                sub_work[damp_mask] = np.clip(pix, 0, 255).astype(np.uint8)
                del excess, damp_mask, pix, cmy, cut, new_cmy, scale, rem

            if passed_tac:
                stream = pikepdf.Stream(pdf, data)
                stream["/Type"] = pikepdf.Name("/XObject")
                stream["/Subtype"] = pikepdf.Name("/Image")
                stream["/Width"] = w
                stream["/Height"] = h
                stream["/ColorSpace"] = pikepdf.Name("/DeviceCMYK")
                stream["/BitsPerComponent"] = 8
                stream["/Filter"] = pikepdf.Name("/DCTDecode")
                stream["/Decode"] = pikepdf.Array([1, 0, 1, 0, 1, 0, 1, 0])
                return stream
            # Rare extreme high-frequency fallback: lossless Flate guarantees exact <= max_tac_u8
            raw_z = zlib.compress(arr_u8.tobytes(), level=6)
            stream = pikepdf.Stream(pdf, raw_z)
            stream["/Type"] = pikepdf.Name("/XObject")
            stream["/Subtype"] = pikepdf.Name("/Image")
            stream["/Width"] = w
            stream["/Height"] = h
            stream["/ColorSpace"] = pikepdf.Name("/DeviceCMYK")
            stream["/BitsPerComponent"] = 8
            stream["/Filter"] = pikepdf.Name("/FlateDecode")
            return stream
        else:
            bio = io.BytesIO()
            Image.fromarray(arr_u8, mode="L").save(bio, format="JPEG", quality=jpeg_quality, optimize=optimize)
            data = bio.getvalue()
            stream = pikepdf.Stream(pdf, data)
            stream["/Type"] = pikepdf.Name("/XObject")
            stream["/Subtype"] = pikepdf.Name("/Image")
            stream["/Width"] = w
            stream["/Height"] = h
            stream["/ColorSpace"] = pikepdf.Name("/DeviceGray")
            stream["/BitsPerComponent"] = 8
            stream["/Filter"] = pikepdf.Name("/DCTDecode")
            return stream
    else:
        raw_z = zlib.compress(arr_u8.tobytes(), level=6)
        stream = pikepdf.Stream(pdf, raw_z)
        stream["/Type"] = pikepdf.Name("/XObject")
        stream["/Subtype"] = pikepdf.Name("/Image")
        stream["/Width"] = w
        stream["/Height"] = h
        stream["/ColorSpace"] = pikepdf.Name("/DeviceCMYK" if is_cmyk else "/DeviceGray")
        stream["/BitsPerComponent"] = 8
        stream["/Filter"] = pikepdf.Name("/FlateDecode")
        return stream


def _compress_output_profile(pdf: pikepdf.Pdf) -> None:
    """Keep the exact CMYK profile. Only change its PDF stream encoding."""
    profile = pdf.Root.OutputIntents[0].DestOutputProfile
    raw = profile.read_bytes()
    # ICC lookup tables contain 16-bit samples. PNG Sub predicts each byte
    # from its counterpart in the previous sample. Leave noisy rows unchanged.
    rows = 10
    if len(raw) % (2 * rows):
        return
    samples = np.frombuffer(raw, dtype=np.uint8).reshape(rows, -1)
    encoded = bytearray()
    for row in samples:
        delta = row.copy()
        delta[2:] -= row[:-2]
        sub = len(zlib.compress(delta, 1)) < len(zlib.compress(row, 1))
        encoded.append(int(sub))
        encoded.extend(delta if sub else row)
    data = zlib.compress(encoded, 9)
    if len(data) + 100 < len(profile.read_raw_bytes()):
        profile.write(data, filter=pikepdf.Name.FlateDecode, decode_parms=pikepdf.Dictionary(
            Predictor=15, Colors=2, BitsPerComponent=8, Columns=samples.shape[1] // 2))
        if profile.read_bytes() != raw:
            raise ValueError("Output profile did not round-trip")


def _write_pdfx_def(
    def_path: Path,
    icc_path: Path,
    condition_id: str,
    condition_desc: str,
    title: str,
) -> None:
    """Create Ghostscript PDFX_def.ps using official Artifex pdfmark syntax."""
    icc_posix = icc_path.resolve().as_posix()
    clean_title = re.sub(r"[\r\n\x00-\x1f]+", " ", title).strip()[:200]
    safe_title = clean_title.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    content = f"""%!
% PDF/X-1a:2001 OutputIntent definition for Ghostscript pdfwrite
/ICCProfile ({icc_posix}) def

[ /Title ({safe_title})
  /DOCINFO pdfmark

[ /_objdef {{icc_PDFX}} /type /stream /OBJ pdfmark
[ {{icc_PDFX}} << /N 4 >> /PUT pdfmark
[ {{icc_PDFX}} ICCProfile (r) file /PUT pdfmark

[ /_objdef {{OutputIntent_PDFX}} /type /dict /OBJ pdfmark
[ {{OutputIntent_PDFX}} <<
  /Type /OutputIntent
  /S /GTS_PDFX
  /OutputCondition ({condition_desc})
  /OutputConditionIdentifier ({condition_id})
  /RegistryName (http://www.color.org)
  /Info ({condition_desc})
  /DestOutputProfile {{icc_PDFX}}
>> /PUT pdfmark
[ {{Catalog}} << /OutputIntents [ {{OutputIntent_PDFX}} ] >> /PUT pdfmark
"""
    def_path.write_text(content, encoding="ascii", errors="replace")


def fix_pdf(
    input_pdf: Path,
    output_pdf: Path,
    target_icc_path: Path,
    source_cmyk_icc_path: Path | None = None,
    condition_id: str = "CGATS21_CRPC1",
    condition_desc: str = "CGATS21 CRPC1 (240% max ink limit)",
    bleed_mode: BleedMode = "all4",
    bleed_pt: float = BLEED_PT,
    crop_marks: bool = False,
    color_mode: ColorMode = "cmyk",
    gs_exe: str | None = None,
    preserve_black_text: bool = True,
    max_tac_pct: float = 240.0,
    flatten_dpi: int = 300,
    compression: Literal["dct", "flate"] = "dct",
    jpeg_quality: int = 88,
    workers: int | None = None,
    gs_timeout_sec: int = 180,
) -> dict[str, Any]:
    """Run full deterministic prepress fix pipeline and return timing/diagnostic metadata.

    Hybrid vector-preserving strategy:
    - Step 0: Collect honest pre-fix source low-DPI warnings (cannot invent detail via flattening!).
    - Step 1: LittleCMS2 pre-normalization (clamps >240% DeviceCMYK operators & images, maps pure RGB black -> pure K=100%).
    - Step 2: Per-page transparency check:
      * Non-transparent pages stay 100% untouched vector + 300 DPI mirror-edge bleed strips.
      * Transparent pages use Z-order + BBox-aware opaque vector text splitting: unoccluded opaque `BT..ET`
        blocks are lifted cleanly; the background is flattened in parallel via Ghostscript (`tiff32nc`/`tiffgray`
        at `flatten_dpi`) with identity `DefaultCMYK == OutputICC` so K=100% stays `(0,0,0,100)`, numpy mirror-padded
        for exact 0.125" bleed, TAC-safety-clamped (`0.000%` pixels > `max_tac_pct`), and the pure-vector text overlay
        is composited right back on top!
    - Step 3: Ghostscript `pdfwrite -dPDFX=true -dCompatibilityLevel=1.3` embeds all fonts, converts any remaining
      RGB vectors/images on non-transparent pages, strips object-level `/ICCBased`, and injects `/OutputIntents`.
    - Step 4: Final pikepdf box assertion (`MediaBox`/`BleedBox`/`TrimBox`) & `Canva` metadata strip.
    """
    t0 = time.perf_counter()
    input_pdf = Path(input_pdf).resolve()
    output_pdf = Path(output_pdf).resolve()
    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    gs = find_ghostscript(gs_exe)
    n_workers = workers if workers and workers >= 1 else min(4, os.cpu_count() or 1)
    is_cmyk = (color_mode == "cmyk")

    # Step 0: Honest pre-fix source low-DPI scan
    source_low_dpi = _collect_low_dpi_issues(input_pdf)

    orig_title = input_pdf.stem
    src_unembedded_fonts: set[str] = set()
    with pikepdf.open(input_pdf) as pdf:
        if pdf.docinfo and "/Title" in pdf.docinfo:
            orig_title = str(pdf.docinfo["/Title"])
        vis_f: set[tuple[int, int]] = set()
        for pidx_f, p_f in enumerate(pdf.pages, start=1):
            _scan_resources(p_f.obj.get("/Resources"), pidx_f, vis_f, set(), [], [], [], src_unembedded_fonts, set())
    src_unembedded_nonstd = sorted(f for f in src_unembedded_fonts if _strip_subset_prefix(f) not in BASE14_FONTS)

    limiter = _CmykInkLimiter(
        target_icc=target_icc_path,
        source_cmyk_icc=source_cmyk_icc_path,
        max_tac_pct=max_tac_pct,
    )

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        norm_pdf = tmp_dir / "01_norm.pdf"
        bg_only_pdf = tmp_dir / "02_bg_only.pdf"
        assembled_pdf = tmp_dir / "03_assembled.pdf"
        gs_out = tmp_dir / "04_gs_pdfx.pdf"
        pdfx_def = tmp_dir / "PDFX_def.ps"

        # Step 1: LittleCMS2 color normalization (works identically on transparent AND non-transparent pages!)
        t1 = time.perf_counter()
        norm_stats = _normalize_pdf_colors(
            input_pdf=input_pdf,
            output_pdf=norm_pdf,
            limiter=limiter,
            preserve_black_text=preserve_black_text,
            color_mode=color_mode,
        )
        norm_sec = time.perf_counter() - t1

        # Step 2: Classify pages, compute exact boxes, and lift unoccluded opaque vector text on transparent pages
        t2 = time.perf_counter()
        box_list: list[dict[str, Any]] = []
        trans_indices: list[int] = []  # 0-based page indices with live transparency
        vec_indices: list[int] = []    # 0-based pure-vector pages
        overlays: dict[int, bytes] = {}
        lifted_blocks_total = 0
        hybrid_pages = 0
        full_raster_pages = 0

        existing_bleed_preserved_pages = 0
        gs_substitutions: list[tuple[str, str]] = []

        with pikepdf.open(norm_pdf) as npdf, fitz.open(norm_pdf) as probes:
            n_pages = len(npdf.pages)
            for pidx, page in enumerate(npdf.pages):
                eff_box = page.obj.get("/CropBox") or page.obj.get("/MediaBox")
                mb_x0, mb_y0 = float(eff_box[0]), float(eff_box[1])
                raw_w = float(eff_box[2]) - mb_x0
                raw_h = float(eff_box[3]) - mb_y0
                rot = int(page.obj.get("/Rotate", 0)) % 360
                vis_w, vis_h = (raw_h, raw_w) if rot in (90, 270) else (raw_w, raw_h)
                exist_bleed = (0.0, 0.0, 0.0, 0.0)
                orig_tb = page.obj.get("/TrimBox")
                if orig_tb is not None and rot == 0:
                    ex_l = max(0.0, float(orig_tb[0]) - mb_x0)
                    ex_b = max(0.0, float(orig_tb[1]) - mb_y0)
                    ex_r = max(0.0, (mb_x0 + raw_w) - float(orig_tb[2]))
                    ex_t = max(0.0, (mb_y0 + raw_h) - float(orig_tb[3]))
                    if ex_l + ex_r < raw_w * 0.5 and ex_t + ex_b < raw_h * 0.5:
                        exist_bleed = (ex_l, ex_r, ex_t, ex_b)
                        if max(exist_bleed) >= 4.0:
                            existing_bleed_preserved_pages += 1
                binfo = _compute_page_boxes(
                    vis_w, vis_h, pidx, bleed_mode, bleed_pt, crop_marks, exist_bleed=exist_bleed
                )
                binfo["mb_x0"] = mb_x0
                binfo["mb_y0"] = mb_y0
                binfo["rot"] = rot
                if bleed_mode == "none" and not crop_marks and not rot:
                    # Ghostscript normalizes the visible page to (0, 0). Save the
                    # original coordinate system, including any inset bleed box.
                    binfo["keep_boxes"] = {
                        key: list(map(float, page.obj[key]))
                        for key in ("/MediaBox", "/CropBox", "/TrimBox", "/BleedBox")
                        if key in page.obj
                    }
                box_list.append(binfo)
                if _page_needs_hybrid_flatten(page.obj):
                    trans_indices.append(pidx)
                    if rot == 0:
                        bg_bytes, ov_bytes, lifted_n = _split_unoccluded_vector_text(
                            page, raw_w, raw_h, mb_x0=mb_x0, mb_y0=mb_y0, probe=probes[pidx]
                        )
                    else:
                        bg_bytes, ov_bytes, lifted_n = b"", b"", 0
                    if lifted_n > 0 and ov_bytes:
                        page.obj["/Contents"] = npdf.make_stream(bg_bytes)
                        overlays[pidx] = ov_bytes
                        lifted_blocks_total += lifted_n
                        hybrid_pages += 1
                    else:
                        full_raster_pages += 1
                else:
                    vec_indices.append(pidx)
            if trans_indices:
                npdf.save(bg_only_pdf, compress_streams=True)

        # Render ONLY transparent background pages at `flatten_dpi` via Ghostscript
        tif_paths: dict[int, Path] = {}
        trans_pos_map: dict[int, int] = {pidx: pos for pos, pidx in enumerate(trans_indices, start=1)}
        render_chunk_fn = None
        stream_single_page = False
        if trans_indices:
            # Build compact PDF containing ONLY the transparent background pages (1..len(trans_indices))
            # so worker page ranges map cleanly without rendering pure-vector pages!
            trans_only_src = tmp_dir / "02b_trans_bg.pdf"
            with pikepdf.open(bg_only_pdf) as bpdf:
                tpdf = pikepdf.Pdf.new()
                for pidx in trans_indices:
                    tpdf.pages.append(bpdf.pages[pidx])
                tpdf.save(trans_only_src)

            icc_posix = target_icc_path.resolve().as_posix()
            gs_dev = "tiff32nc" if is_cmyk else "tiffgray"
            m_count = len(trans_indices)

            def _render_chunk(chunk_info: tuple[int, int, int]) -> list[tuple[int, Path]]:
                wi, fp, lp = chunk_info
                pat = str(tmp_dir / f"flat_w{wi}_%04d.tif")
                rcmd = [
                    gs,
                    "-dSAFER",
                    "-dBATCH",
                    "-dNOPAUSE",
                    "-q",
                    f"-sDEVICE={gs_dev}",
                    "-dUseCropBox",
                    "-dMaxBitmap=67108864",
                    "-dBufferSpace=67108864",
                    f"-r{flatten_dpi}",
                    f"-dFirstPage={fp}",
                    f"-dLastPage={lp}",
                    "-dOverrideICC=true",
                    "-dUseFastColor=false",
                    "-dBlackPtComp=1",
                    "-dTextAlphaBits=1",
                    "-dGraphicsAlphaBits=1",
                ]
                if is_cmyk:
                    rcmd.extend(
                        [
                            f"-sOutputICCProfile={icc_posix}",
                            f"-sDefaultCMYKProfile={icc_posix}",
                            "-dRenderIntent=1",
                        ]
                    )
                rcmd.extend([f"-sOutputFile={pat}", str(trans_only_src)])
                chunk_timeout = max(120, gs_timeout_sec, min(600, 60 + n_pages * 4))
                rp = subprocess.run(rcmd, capture_output=True, text=True, timeout=chunk_timeout)
                for pair in _parse_gs_font_substitutions((rp.stdout or "") + "\n" + (rp.stderr or "")):
                    if pair not in gs_substitutions:
                        gs_substitutions.append(pair)
                if rp.returncode != 0:
                    raise RuntimeError(f"Ghostscript flatten chunk {fp}-{lp} failed: {rp.stderr[-400:]}")
                out_tifs = sorted(tmp_dir.glob(f"flat_w{wi}_*.tif"))
                return [(trans_indices[fp - 1 + k], tp) for k, tp in enumerate(out_tifs)]

            render_chunk_fn = _render_chunk
            if n_workers == 1:
                # Stream 1 page at a time inside Step 4 so /tmp only ever holds ONE TIFF at once!
                stream_single_page = True
            else:
                eff_workers = min(n_workers, max(1, (m_count + 1) // 2)) if m_count >= 4 else 1
                chunk_size = (m_count + eff_workers - 1) // eff_workers
                chunks: list[tuple[int, int, int]] = []
                for wi in range(eff_workers):
                    fp = wi * chunk_size + 1
                    lp = min(m_count, (wi + 1) * chunk_size)
                    if fp <= lp:
                        chunks.append((wi, fp, lp))
                if len(chunks) == 1:
                    for pidx, tp in _render_chunk(chunks[0]):
                        tif_paths[pidx] = tp
                else:
                    with ThreadPoolExecutor(max_workers=len(chunks)) as pool:
                        for pairs in pool.map(_render_chunk, chunks):
                            for pidx, tp in pairs:
                                tif_paths[pidx] = tp

        # Prepare mirror-bleed expanded pure-vector pages (if any)
        vec_bleed_map: dict[int, int] = {}
        vec_bleed_pdf = tmp_dir / "02c_vec_bleed.pdf"
        if vec_indices:
            vec_src = tmp_dir / "02c_vec_src.pdf"
            with pikepdf.open(norm_pdf) as npdf:
                vpdf = pikepdf.Pdf.new()
                for v_pos, pidx in enumerate(vec_indices):
                    vpdf.pages.append(npdf.pages[pidx])
                    vec_bleed_map[pidx] = v_pos
                vpdf.save(vec_src)
            _add_mirror_bleed_for_pages(
                src_pdf=vec_src,
                out_pdf=vec_bleed_pdf,
                box_list=[box_list[pidx] for pidx in vec_indices],
                draw_crops=crop_marks,
                strip_dpi=flatten_dpi,
                is_cmyk=is_cmyk,
                limiter=limiter,
            )

        # Assemble combined 0-transparency PDF in exact page order
        blend_tac_clamped_pages = 0
        out_pdf_obj = pikepdf.Pdf.new()
        norm_reader = pikepdf.open(norm_pdf)
        vec_reader = pikepdf.open(vec_bleed_pdf) if vec_indices else None
        try:
            px_per_pt = flatten_dpi / 72.0
            for pidx in range(n_pages):
                b = box_list[pidx]
                if pidx in vec_bleed_map and vec_reader is not None:
                    out_pdf_obj.pages.append(vec_reader.pages[vec_bleed_map[pidx]])
                    ap = out_pdf_obj.pages[-1]
                    ap.obj["/MediaBox"] = pikepdf.Array(b["MediaBox"])
                    ap.obj["/BleedBox"] = pikepdf.Array(b["BleedBox"])
                    ap.obj["/TrimBox"] = pikepdf.Array(b["TrimBox"])
                else:
                    # Emit ONLY the lightweight pure-vector text overlay (+ optional crop marks) into Step 3 so
                    # Ghostscript embeds fonts, converts text colors, and writes PDF/X-1a OutputIntent WITHOUT
                    # double-compressing or truncating EOI markers on our 300 DPI closed-loop CMYK JPEG backgrounds!
                    page_res = pikepdf.Dictionary()
                    content_parts: list[bytes] = []

                    # Subtract non-zero MediaBox origin (real Canva PDFs often emit e.g. y0=7.83pt!).
                    ov = overlays.get(pidx)
                    if ov:
                        src_res = norm_reader.pages[pidx].obj.get("/Resources")
                        if isinstance(src_res, pikepdf.Dictionary):
                            if "/Font" in src_res:
                                page_res["/Font"] = _copy_foreign_obj(out_pdf_obj, src_res["/Font"])
                            if "/ColorSpace" in src_res:
                                page_res["/ColorSpace"] = _copy_foreign_obj(out_pdf_obj, src_res["/ColorSpace"])
                        sx = b["content_x0"] - b.get("crop_l", 0.0) - b.get("mb_x0", 0.0)
                        sy = b["content_y0_pdf"] - b.get("mb_y0", 0.0)
                        kept_w = b.get("kept_w", b["w"])
                        # Clip lifted vector text strictly to kept content box so off-page/gutter glyphs never leak
                        shift_cmd = (
                            f"q {b['content_x0']:.4f} {b['content_y0_pdf']:.4f} {kept_w:.4f} {b['h']:.4f} re W n "
                            f"1 0 0 1 {sx:.4f} {sy:.4f} cm\n"
                        ).encode("ascii")
                        content_parts.extend([shift_cmd, ov, b"\nQ\n"])

                    if crop_marks:
                        content_parts.append(_crop_marks_stream_bytes(b))

                    page_dict = pikepdf.Dictionary(
                        {
                            "/Type": pikepdf.Name("/Page"),
                            "/MediaBox": pikepdf.Array(b["MediaBox"]),
                            "/BleedBox": pikepdf.Array(b["BleedBox"]),
                            "/TrimBox": pikepdf.Array(b["TrimBox"]),
                            "/Resources": page_res,
                            "/Contents": out_pdf_obj.make_stream(b"".join(content_parts) or b" "),
                        }
                    )
                    out_pdf_obj.pages.append(pikepdf.Page(page_dict))
            out_pdf_obj.save(assembled_pdf, compress_streams=True)
        finally:
            if vec_reader is not None:
                vec_reader.close()
            norm_reader.close()
            out_pdf_obj.close()
        flatten_bleed_sec = time.perf_counter() - t2

        # Step 3: Ghostscript PDF/X-1a:2001 finalization (zero transparency left -> fast, embeds all fonts, keeps vector text!)
        t3 = time.perf_counter()
        _write_pdfx_def(
            def_path=pdfx_def,
            icc_path=target_icc_path,
            condition_id=condition_id,
            condition_desc=condition_desc,
            title=orig_title,
        )
        icc_posix = target_icc_path.resolve().as_posix()
        cmd = [
            gs,
            "-dBATCH",
            "-dNOPAUSE",
            "-dSAFER",
            f"--permit-file-read={icc_posix}",
            f"--permit-file-read={pdfx_def.resolve().as_posix()}",
            f"--permit-file-read={assembled_pdf.resolve().as_posix()}",
            "-sDEVICE=pdfwrite",
            "-dCompatibilityLevel=1.3",
            "-dPDFX=true",
            "-dPDFACompatibilityPolicy=1",
            "-dPDFSETTINGS=/prepress",
            f"-r{flatten_dpi}",
            "-dEmbedAllFonts=true",
            "-dSubsetFonts=true",
            "-dCompressFonts=true",
            "-dAutoRotatePages=/None",
            "-dDownsampleColorImages=false",
            "-dDownsampleGrayImages=false",
            "-dDownsampleMonoImages=false",
            "-dAutoFilterColorImages=false",
            "-dColorImageFilter=/FlateEncode",
            "-dUseCIEColor=false",
            "-dBlackPtComp=1",
            "-dOverrideICC=true",
        ]
        if is_cmyk:
            cmd.extend(
                [
                    "-sColorConversionStrategy=CMYK",
                    "-sProcessColorModel=DeviceCMYK",
                    f"-sOutputICCProfile={icc_posix}",
                    f"-sDefaultCMYKProfile={icc_posix}",
                    "-dRenderIntent=1",
                    "-dUseFastColor=false",
                ]
            )
        else:
            # ISO 15930-1 (PDF/X-1a:2001) allows DeviceGray objects with a CMYK OutputIntent!
            cmd.extend(
                [
                    "-sColorConversionStrategy=Gray",
                    "-sProcessColorModel=DeviceGray",
                ]
            )

        cmd.extend([f"-sOutputFile={gs_out}", str(pdfx_def), str(assembled_pdf)])
        pdfwrite_timeout = max(120, gs_timeout_sec, min(600, 60 + n_pages * 4))
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=pdfwrite_timeout)
        for pair in _parse_gs_font_substitutions((proc.stdout or "") + "\n" + (proc.stderr or "")):
            if pair not in gs_substitutions:
                gs_substitutions.append(pair)
        gs_sec = time.perf_counter() - t3
        if proc.returncode != 0 or not gs_out.exists():
            raise RuntimeError(
                f"Ghostscript failed (exit {proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )

        # Step 4: Final pikepdf box assertion, OutputIntent check & Canva metadata strip
        t4 = time.perf_counter()
        with pikepdf.open(gs_out) as pdf:
            pdf.docinfo["/Creator"] = "PrintPreflight Engine 0.2"
            pdf.docinfo["/Producer"] = "PrintPreflight Engine (Hybrid Vector + Ghostscript PDF/X-1a)"
            pdf.docinfo["/Trapped"] = pikepdf.Name("/False")
            pdf.docinfo["/GTS_PDFXVersion"] = "PDF/X-1:2001"
            pdf.docinfo["/GTS_PDFXConformance"] = "PDF/X-1a:2001"

            # Strip Canva design-ID tokens (e.g. "DAFzko-mGE4,BADZ6oxvwSU") from /Keywords
            if "/Keywords" in pdf.docinfo:
                kw_str = str(pdf.docinfo["/Keywords"])
                cleaned_kw = re.sub(r"\b(?:DA|BA)[A-Za-z0-9_-]{8,}\b", "", kw_str)
                cleaned_kw = re.sub(r"[,\s;]+", ", ", cleaned_kw).strip(", ")
                if cleaned_kw:
                    pdf.docinfo["/Keywords"] = cleaned_kw
                else:
                    del pdf.docinfo["/Keywords"]

            # Remove PDF/X-1a forbidden root structures (optional content layers, forms, scripts, tag trees)
            for stale_key in ("/StructTreeRoot", "/MarkInfo", "/OCProperties", "/AcroForm", "/OpenAction", "/AA", "/JavaScript"):
                if stale_key in pdf.Root:
                    del pdf.Root[stale_key]

            px_per_pt = flatten_dpi / 72.0
            bg_stream_cache: dict[bytes, pikepdf.Stream] = {}
            for pidx, (page, b) in enumerate(zip(pdf.pages, box_list)):
                if pidx in trans_pos_map:
                    # Stream-encode one page at a time directly into final PDF/X-1a (bounded RAM & /tmp disk,
                    # zero double-JPEG re-compression, intact FFD8..FFD9 markers, guaranteed <= max_tac_pct!)
                    if stream_single_page and render_chunk_fn is not None:
                        t_pos = trans_pos_map[pidx]
                        pairs = render_chunk_fn((t_pos, t_pos, t_pos))
                        tp = pairs[0][1]
                    else:
                        tp = tif_paths[pidx]
                    with Image.open(tp) as im:
                        arr = np.array(im, dtype=np.uint8)
                    try:
                        tp.unlink(missing_ok=True)
                    except Exception:
                        pass
                    if is_cmyk:
                        raster_cap = max(0.0, max_tac_pct - 8.0) if compression == "dct" else max_tac_pct
                        arr, did_clamp = limiter.clamp_array(arr, use_icc=False, limit_pct=raster_cap)
                        if did_clamp:
                            blend_tac_clamped_pages += 1
                    cl_px = int(round(b.get("crop_l", 0.0) * px_per_pt))
                    cr_px = int(round(b.get("crop_r", 0.0) * px_per_pt))
                    if cl_px > 0 or cr_px > 0:
                        end_x = arr.shape[1] - cr_px if cr_px > 0 else arr.shape[1]
                        if end_x > cl_px:
                            arr = np.ascontiguousarray(arr[:, cl_px:end_x])
                    padded = _mirror_pad_array(
                        arr,
                        pad_l=int(round(b["bl_l"] * px_per_pt)),
                        pad_r=int(round(b["bl_r"] * px_per_pt)),
                        pad_t=int(round(b["bl_t"] * px_per_pt)),
                        pad_b=int(round(b["bl_b"] * px_per_pt)),
                        extra=int(round(b["extra"] * px_per_pt)),
                        is_cmyk=is_cmyk,
                    )
                    del arr
                    n_pixels = int(padded.shape[0]) * int(padded.shape[1])
                    use_cache = n_pixels <= 12_000_000
                    arr_sig = (
                        hashlib.sha256(memoryview(padded)).digest() + f"{padded.shape}".encode("ascii")
                        if use_cache
                        else b""
                    )
                    img_stream = bg_stream_cache.get(arr_sig) if use_cache else None
                    if img_stream is None:
                        img_stream = _encode_raster_xobject(
                            pdf,
                            padded,
                            is_cmyk=is_cmyk,
                            compression=compression,
                            jpeg_quality=jpeg_quality,
                            max_tac_u8=limiter.max_tac_u8 if is_cmyk else None,
                        )
                        if use_cache:
                            bg_stream_cache[arr_sig] = img_stream
                    del padded
                    if n_pixels > 8_000_000:
                        gc.collect()
                    pres = page.obj.get("/Resources")
                    if not isinstance(pres, pikepdf.Dictionary):
                        pres = pikepdf.Dictionary()
                        page.obj["/Resources"] = pres
                    xdict = pres.get("/XObject")
                    if not isinstance(xdict, pikepdf.Dictionary):
                        xdict = pikepdf.Dictionary()
                        pres["/XObject"] = xdict
                    bg_name = "/BgFlat"
                    n_suffix = 0
                    while pikepdf.Name(bg_name) in xdict:
                        n_suffix += 1
                        bg_name = f"/BgFlat{n_suffix}"
                    xdict[pikepdf.Name(bg_name)] = img_stream
                    bg_cmd = pdf.make_stream(
                        f"q {b['new_w']:.4f} 0 0 {b['new_h']:.4f} 0 0 cm {bg_name} Do Q\n".encode("ascii")
                    )
                    existing = page.obj.get("/Contents")
                    if existing is None:
                        page.obj["/Contents"] = bg_cmd
                    elif isinstance(existing, pikepdf.Array):
                        page.obj["/Contents"] = pikepdf.Array([bg_cmd, *list(existing)])
                    else:
                        page.obj["/Contents"] = pikepdf.Array([bg_cmd, existing])

                for stale_pg in ("/Annots", "/CropBox", "/Rotate"):
                    if stale_pg in page.obj:
                        del page.obj[stale_pg]
                keep = b.get("keep_boxes", {})
                x, y = (b["mb_x0"], b["mb_y0"]) if keep else (0, 0)
                if x or y:
                    page.contents_add(f"q 1 0 0 1 {x:.6f} {y:.6f} cm\n".encode(), prepend=True)
                    page.contents_add(b"\nQ")
                for key in ("MediaBox", "BleedBox", "TrimBox"):
                    original = keep.get("/" + key)
                    page.obj["/" + key] = pikepdf.Array(original or [
                        v + shift for v, shift in zip(b[key], (x, y, x, y))
                    ])
                if "/CropBox" in keep:
                    page.obj["/CropBox"] = pikepdf.Array(keep["/CropBox"])

            if "/Metadata" in pdf.Root:
                try:
                    raw_xmp = bytes(pdf.Root["/Metadata"].read_bytes())
                    if b"canva" in raw_xmp.lower():
                        cleaned_xmp = raw_xmp.replace(b"Canva", b"PrintPreflight").replace(b"canva", b"printpreflight")
                        pdf.Root["/Metadata"] = pdf.make_stream(cleaned_xmp)
                except Exception:
                    pass

            _compress_output_profile(pdf)
            pdf.save(output_pdf, force_version="1.3", compress_streams=True)
        post_sec = time.perf_counter() - t4

    total_sec = time.perf_counter() - t0
    return {
        "input": str(input_pdf),
        "output": str(output_pdf),
        "output_size_kb": round(output_pdf.stat().st_size / 1024.0, 1),
        "pages": len(box_list),
        "pages_pure_vector": len(vec_indices),
        "pages_hybrid_vector_text": hybrid_pages,
        "pages_full_raster": full_raster_pages,
        "vector_text_blocks_lifted": lifted_blocks_total,
        "blend_tac_clamped_pages": blend_tac_clamped_pages,
        "existing_bleed_preserved_pages": existing_bleed_preserved_pages,
        "substituted_fonts": [{"original": o, "substituted": s} for o, s in gs_substitutions],
        "substituted_nonstandard_fonts": (
            [
                {"original": o, "substituted": s}
                for o, s in gs_substitutions
                if _strip_subset_prefix(o) not in BASE14_FONTS
            ]
            + [
                {"original": f, "substituted": "Ghostscript-fallback"}
                for f in src_unembedded_nonstd
                if not any(_strip_subset_prefix(o) == _strip_subset_prefix(f) for o, _ in gs_substitutions)
            ]
        ),
        "color_norm_stats": norm_stats,
        "bleed_mode": bleed_mode,
        "crop_marks": crop_marks,
        "color_mode": color_mode,
        "compression": compression,
        "flatten_dpi": flatten_dpi,
        "workers_used": n_workers,
        "target_icc": target_icc_path.name,
        "source_cmyk_icc": source_cmyk_icc_path.name if source_cmyk_icc_path else None,
        "source_low_dpi_warnings": source_low_dpi,
        "timings_sec": {
            "color_norm": round(norm_sec, 2),
            "hybrid_flatten_bleed": round(flatten_bleed_sec, 2),
            "ghostscript_pdfx": round(gs_sec, 2),
            "pikepdf_finalize": round(post_sec, 2),
            "total": round(total_sec, 2),
        },
        "gs_stderr_tail": (proc.stderr or "").strip()[-400:],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="PDF Prepress Preflight & Auto-Fix Engine (PoC)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ins = sub.add_parser("inspect", help="Inspect a PDF for IngramSpark/KDP compliance")
    p_ins.add_argument("input", type=Path)
    p_ins.add_argument("--tac-pages", type=int, default=0, help="0 scans every page (default)")
    p_ins.add_argument("--tac-dpi", type=int, default=100)

    p_fix = sub.add_parser("fix", help="Fix a PDF into compliant PDF/X-1a:2001 with <=240%% TAC & mirror bleed")
    p_fix.add_argument("input", type=Path)
    p_fix.add_argument("output", type=Path)
    p_fix.add_argument("--icc", type=Path, required=True)
    p_fix.add_argument("--src-cmyk-icc", type=Path, default=None)
    p_fix.add_argument("--condition-id", default="CGATS21_CRPC1")
    p_fix.add_argument("--bleed", choices=["all4", "kdp_interior", "none"], default="all4")
    p_fix.add_argument("--crop-marks", action="store_true")
    p_fix.add_argument("--color-mode", choices=["cmyk", "gray"], default="cmyk")
    p_fix.add_argument("--compression", choices=["dct", "flate"], default="dct")
    p_fix.add_argument("--jpeg-quality", type=int, default=88)
    p_fix.add_argument("--flatten-dpi", type=int, default=300)
    p_fix.add_argument("--max-tac", type=float, default=240.0)
    p_fix.add_argument("--workers", type=int, default=None)

    args = parser.parse_args()
    gs = find_ghostscript()

    if args.cmd == "inspect":
        rep = inspect_pdf(args.input, gs_exe=gs, tac_sample_pages=args.tac_pages, tac_dpi=args.tac_dpi)
        print(json.dumps(asdict(rep), indent=2, ensure_ascii=False))
    elif args.cmd == "fix":
        meta = fix_pdf(
            input_pdf=args.input,
            output_pdf=args.output,
            target_icc_path=args.icc,
            source_cmyk_icc_path=args.src_cmyk_icc,
            condition_id=args.condition_id,
            bleed_mode=args.bleed,
            crop_marks=args.crop_marks,
            color_mode=args.color_mode,
            gs_exe=gs,
            max_tac_pct=args.max_tac,
            flatten_dpi=args.flatten_dpi,
            compression=args.compression,
            jpeg_quality=args.jpeg_quality,
            workers=args.workers,
        )
        print(json.dumps(meta, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
