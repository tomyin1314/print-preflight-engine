"""Synthetic demo and one-page, watermarked inspection previews."""
import base64
import io
import tempfile
from pathlib import Path

import pymupdf as fitz
import pikepdf
from PIL import Image, ImageCms, ImageDraw, ImageFont

from app.config import PRESETS, PROFILES_DIR
import preflight_engine as pe


def sample(path: Path, *, interior=False, colour=False):
    with fitz.open() as pdf:
        for n, title in enumerate(["TIDELINES", "COLOUR STUDY"]):
            page = pdf.new_page(width=450 if interior else 432, height=666 if interior else 648)
            if interior:
                page.set_trimbox(fitz.Rect(9, 9, 441, 657))
                page.set_bleedbox(page.rect)
            page.draw_rect(page.rect, color=None, fill=(1, 1, 1, 1) if not n else (0.16, 0.32, 0.44))
            if interior:
                page.draw_rect(fitz.Rect(441 if n else 0, 0, 450 if n else 9, 666),
                               color=None, fill=(1, .65, .22))
            for i in range(13):
                page.draw_circle((216, 302 + 12*i), 148 - 5*i,
                                 color=None, fill=(0.98 - i*.06, .6 + i*.018, .29 + i*.045))
            if colour and n:
                # Place a real tagged gradient under a translucent disc on the proof page.
                strip = Image.linear_gradient("L").resize((1200, 240)).convert("RGB")
                buf = io.BytesIO()
                strip.save(buf, format="PNG")
                image = page.insert_image((72, 318, 360, 375.6), stream=buf.getvalue())
                profile = pdf.get_new_xref()
                pdf.update_object(profile, "<< /N 3 /Alternate /DeviceRGB >>")
                pdf.update_stream(profile, ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
                pdf.xref_set_key(image, "ColorSpace", f"[/ICCBased {profile} 0 R]")
                page.draw_circle((252, 338), 67, color=None, fill=(1, .34, .18), fill_opacity=.54)
            page.insert_text((32, 50), "INKCAP    /    PRINT STUDIES                         0" + str(n+1),
                             fontsize=11, color=(1, 1, 1))
            page.insert_text((30, 122), title, fontsize=40, fontname="hebo", color=(1, 1, 1))
            page.insert_text((32, 605), "Sample edition   /   6 x 9 in", fontsize=14, color=(1, 1, 1))
        pdf.save(path)


def thumbnail(path, index, *, mask=None, spine=None):
    with fitz.open(path) as doc:
        page = doc[index]
        clip = page.rect
        if spine:
            # Crop the middle quarter at the binding edge before rasterising.
            width, height = clip.width / 4, clip.height / 4
            left = 0 if spine == "left" else clip.width - width
            top = (clip.height - height) / 2
            clip = fitz.Rect(left, top, left + width, top + height)
        zoom = min(4 if spine else 1, 480 / max(clip.width, clip.height))
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=clip, colorspace=fitz.csRGB, alpha=False)
    image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    if mask is not None:
        opacity = mask.convert("L").resize(image.size, Image.Resampling.BOX).point(lambda x: int(x * .7))
        image.paste((255, 65, 30), (0, 0, *image.size), opacity)
    pen = ImageDraw.Draw(image, "RGBA")
    try:
        font = ImageFont.load_default(size=max(10, min(20, pix.width // 10)))
    except TypeError:  # Pillow 10.0
        font = ImageFont.load_default()
    for y in (pix.height // 3, pix.height * 2 // 3):
        pen.text((pix.width // 2, y), "INKCAP  /  PREVIEW", font=font, anchor="mm",
                 fill=(255,255,255,180), stroke_width=1, stroke_fill=(0,0,0,110))
    buf = io.BytesIO()
    image.save(buf, "JPEG", quality=78)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def compare(path, number, preset_name, gs, workdir):
    preset = PRESETS[preset_name]
    with tempfile.TemporaryDirectory(dir=workdir) as td:
        src, out = Path(td)/"page.pdf", Path(td)/"converted.pdf"
        # Keep the spine on the correct side for even interior pages.
        index = int(preset.bleed_mode == "kdp_interior" and number % 2 == 0)
        with pikepdf.open(path) as pdf, pikepdf.Pdf.new() as subset:
            if index:
                subset.add_blank_page(page_size=(144, 144))
            subset.pages.append(pdf.pages[number-1])
            intents = pdf.Root.get("/OutputIntents")
            if isinstance(intents, pikepdf.Array) and len(intents):
                # Copy the document's colour reference as well as its page resources.
                subset.Root.OutputIntents = subset.copy_foreign(pdf.make_indirect(intents))
            subset.save(src)
        pe.fix_pdf(src, out, PROFILES_DIR / preset.target_icc, PROFILES_DIR / preset.source_cmyk_icc,
                   condition_id=preset.condition_id, condition_desc=preset.condition_desc,
                   color_mode=preset.color_mode, bleed_mode=preset.bleed_mode, gs_exe=gs, workers=1)
        post = pe.inspect_pdf(out, gs_exe=gs, comparison_page=index + 1)
        masks = {}
        pre = pe.inspect_pdf(src, gs_exe=gs, ink_masks=masks, comparison_page=index + 1)
        for report in (pre, post):
            if report.ink_comparison:
                report.ink_comparison["page"] = number
        mask = masks.get(index + 1)
        spine = ("right" if index else "left") if preset.bleed_mode == "kdp_interior" else None
        with fitz.open(src) as original:
            original_size = [round(x/72, 3) for x in (original[index].rect.width, original[index].rect.height)]
        with fitz.open(out) as fixed:
            size = [round(x/72, 3) for x in (fixed[index].rect.width, fixed[index].rect.height)]
        # The parity spacer has no artwork. Compare only the proof, never the full upload.
        def findings(report):
            return dict(icc=report.object_icc_count, rgb=report.device_rgb_object_count,
                        transparency=report.transparency_issue_count, intent=report.has_pdfx_output_intent)

        return dict(findings_before=findings(pre), findings_after=findings(post),
                    page=number, before=thumbnail(src,index), after=thumbnail(out,index),
                    original_size=original_size,
                    marked=thumbnail(src, index, mask=mask) if mask is not None else None,
                    spine=spine,
                    spine_before=thumbnail(src, index, spine=spine) if spine else None,
                    spine_after=thumbnail(out, index, spine=spine) if spine else None,
                    before_ink=pre.ink_comparison, after_ink=post.ink_comparison,
                    after_tac=post.tac_pages[index]["max_tac_pct"], size=size,
                    passed=post.passed_strict_ingramspark)
