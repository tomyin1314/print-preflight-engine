"""Read-only layout proof for left-to-right KDP paperback interiors. Coordinates in PDF points."""
from __future__ import annotations

import base64

import numpy as np
import pymupdf as fitz


def gutter_points(count):
    return next(size for limit, size in ((150, 27), (300, 36), (500, 45), (700, 54), (float("inf"), 63))
                if count <= limit)


def _box(rect):
    return [round(float(v), 2) for v in rect]


def _text_risks(page, safe, inside):
    # Glyph boxes avoid counting trailing spaces and the full line height as ink.
    # Keep the worst overrun on each edge, never the extracted text.
    worst = {}
    found = False
    for span in page.get_texttrace():
        if span["type"] == 3 or not span["opacity"]:
            continue
        for code, _, _, bounds in span["chars"]:
            if 0 <= code <= 0x10ffff and chr(code).isspace():
                continue
            rect = fitz.Rect(bounds) & page.rect
            if rect.is_empty:
                continue
            found = True
            for edge, delta in (("left", safe.x0 - rect.x0), ("right", rect.x1 - safe.x1),
                                ("top", safe.y0 - rect.y0), ("bottom", rect.y1 - safe.y1)):
                if delta > 0.1 and (edge not in worst or delta > worst[edge][0]):
                    worst[edge] = delta, rect
    return found, [
        dict(kind="gutter" if edge == inside else "margin", edge=edge, box=_box(rect),
             mm=round(delta * 25.4 / 72, 2))
        for edge, (delta, rect) in worst.items()
    ]


def _edge_risks(page, outside, bleed):
    # Inspect visible ink, including white padding *inside* placed images.
    # Each strip runs from the PDF edge inward. A white page is not a missing bleed.
    scale = min(1.5, 1500 / max(page.rect.width, page.rect.height))
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), annots=False)
    rgb = np.frombuffer(pix.samples_mv, dtype=np.uint8).reshape(pix.height, pix.width, 3)
    ink = rgb.min(axis=2) < 242
    strips = {"top": ink, "bottom": ink[::-1],
              outside: ink.T if outside == "left" else ink.T[::-1]}
    risks = []
    w, h = page.rect.width, page.rect.height
    for edge, strip in strips.items():
        horizontal = edge in ("top", "bottom")
        across, depth = (w, h) if horizontal else (h, w)
        px = strip.shape[0] / depth
        # Require ink at the cut and an unprinted band at the sheet edge.
        cut = round(9 * px) if bleed else 0
        at_cut = strip[cut:cut + max(1, round(px))].any(axis=0)
        if bleed:
            at_cut &= ~strip[:max(1, round(px))].any(axis=0)
        changes = np.flatnonzero(np.diff(np.r_[False, at_cut, False]))
        runs = [(a, b) for a, b in changes.reshape(-1, 2) if b - a >= 4 * scale]
        if not runs:
            continue
        a, b = max(runs, key=lambda pair: pair[1] - pair[0])
        start, end = a * across / strip.shape[1], b * across / strip.shape[1]
        band = 9 if bleed else 3
        box = {"top": (start, 0, end, band), "bottom": (start, h-band, end, h),
               "left": (0, start, band, end), "right": (w-band, start, w, end)}[edge]
        risks.append(dict(kind="bleed" if bleed else "edge", edge=edge, box=_box(box)))
    return risks, bool(ink.any())


def _can_fit_kdp(page, width, height):
    """Check whether the existing three-edge conversion reaches the exact target."""
    from preflight_engine import _compute_page_boxes

    w, h = page.rect.width, page.rect.height
    trim = page.trimbox
    edges = (trim.x0, w - trim.x1, trim.y0, h - trim.y1)
    if min(edges) < 0 or max(edges) > 9.5 or page.mediabox.x0 or page.mediabox.y0:
        return False
    boxes = _compute_page_boxes(w, h, page.number, "kdp_interior", 9, False, exist_bleed=edges)
    return (abs(boxes["new_w"] - width) <= 0.75 and abs(boxes["new_h"] - height) <= 0.75
            and abs(trim.width + 9 - width) <= 0.75 and abs(trim.height + 18 - height) <= 0.75)


def _page_report(page, width, height, gutter, bleed):
    w, h = page.rect.width, page.rect.height
    odd = page.number % 2 == 0
    inside = "left" if odd else "right"
    row = dict(page=page.number + 1, size=_box((w, h)), inside=inside, issues=[])
    if abs(w - width) > 0.75 or abs(h - height) > 0.75:
        row["issues"].append(dict(kind="size"))
    if page.rotation or page.cropbox != page.mediabox:
        row["issues"].append(dict(kind="geometry"))
    if row["issues"]:
        if bleed and row["issues"] == [{"kind": "size"}]:
            row["can_fit"] = _can_fit_kdp(page, width, height)
        return row  # Do not misplace guides on an incompatible canvas.
    extra = 9 if bleed else 0
    outer = 18 + extra
    trim = (0 if odd else extra, extra, w-extra if odd else w, h-extra)
    safe = fitz.Rect(gutter if odd else outer, outer, w-outer if odd else w-gutter, h-outer)
    found, issues = _text_risks(page, safe, inside)
    if not found:
        issues.append(dict(kind="manual"))
    edge_issues, has_ink = _edge_risks(page, "right" if odd else "left", bleed)
    return dict(row, trim=_box(trim), safe=_box(safe), has_ink=has_ink, issues=issues + edge_issues)


def check(path, width, height, bleed, page=None):
    with fitz.open(path) as doc:
        if page is not None:
            source = doc[page - 1]
            scale = min(2, 1050 / max(source.rect.width, source.rect.height))
            pix = source.get_pixmap(matrix=fitz.Matrix(scale, scale), annots=False)
            return {"image": base64.b64encode(pix.tobytes("jpeg", jpg_quality=88)).decode("ascii")}
        gutter = gutter_points(len(doc))
        w = width * 72 + (9 if bleed else 0)
        h = height * 72 + (18 if bleed else 0)
        return dict(expected=_box((w, h)), gutter=gutter, outer=27 if bleed else 18,
                    pages=[_page_report(p, w, h, gutter, bleed) for p in doc])
