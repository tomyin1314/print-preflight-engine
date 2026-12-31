"""Standalone image placement scan, run only in a disposable worker."""
import math
import os
import sys
from pathlib import Path

import pymupdf as fitz

from app.service import validate_pdf_file

MAX_PAGES = 500
MAX_PLACEMENTS = 50000


def limit_worker_memory() -> None:
    # Bound additional virtual allocations above already loaded libraries on Linux.
    if sys.platform == "linux":
        import resource
        base = int(Path("/proc/self/statm").read_text().split()[0]) * os.sysconf("SC_PAGE_SIZE")
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        budget = base + 256 * 1024**2
        resource.setrlimit(resource.RLIMIT_AS, (min(soft, budget) if soft >= 0 else budget, hard))


def scan(path: Path, max_side: float, max_area: float) -> dict:
    try:
        count = validate_pdf_file(path, MAX_PAGES, max_page_dim_in=max_side,
                                  max_page_area_sq_in=max_area)
    except ValueError as exc:
        return {"error": str(exc)}
    issues = []
    checked = seen = 0
    fitz.TOOLS.mupdf_display_errors(False)
    with fitz.open(path) as doc:
        if doc.page_count != count or doc.needs_pass:
            return {"error": "Invalid or encrypted PDF."}
        for page_no, page in enumerate(doc, 1):
            for index, image in enumerate(page.get_image_info(hashes=False, xrefs=False), 1):
                seen += 1
                if seen > MAX_PLACEMENTS:
                    return {"error": "Too many images. Check smaller sections."}
                a, b, c, d, _, _ = image["transform"]
                width, height = math.hypot(a, b) / 72, math.hypot(c, d) / 72
                x, y = image["width"], image["height"]
                if not (math.isfinite(width) and math.isfinite(height)):
                    return {"error": "Invalid image dimensions."}
                if min(x, y) <= 16 or min(width, height) < 0.25:
                    continue
                checked += 1
                dpi = min(x / width, y / height)
                if dpi < 285:
                    issues.append([page_no, index, x, y, round(width, 3), round(height, 3),
                                   round(dpi, 2), math.ceil(300 * width), math.ceil(300 * height)])
            if page_no % 40 == 0:
                fitz.TOOLS.store_shrink(100)
            warnings = fitz.TOOLS.mupdf_warnings().lower()
            if any(term in warnings
                   for term in ("out of memory", "cannot allocate", "syntax error")):
                return {"error": "Could not read all images. Try a smaller section."}
    return dict(pages=count, checked=checked, skipped=seen - checked, issues=issues)
