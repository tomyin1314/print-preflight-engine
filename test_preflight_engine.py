"""Automated end-to-end verification tests for print-preflight-engine PoC."""

from __future__ import annotations

import io
from pathlib import Path

import fitz
import numpy as np
import pikepdf
import pytest
from reportlab.lib.colors import CMYKColor, Color
from reportlab.pdfgen import canvas

from preflight_engine import find_ghostscript, fix_pdf, inspect_pdf

ROOT = Path(__file__).resolve().parent
HELL_5P = ROOT / "samples" / "canva_hell_5p.pdf"
HELL_50P = ROOT / "samples" / "canva_hell_50p.pdf"
ICC_CRPC1 = ROOT / "profiles" / "CGATS21_CRPC1.icc"
ICC_SNAP = ROOT / "profiles" / "SNAP2007.icc"
ICC_GRACOL = ROOT / "profiles" / "GRACoL2006_Coated1v2.icc"


@pytest.fixture(scope="module")
def gs_bin() -> str:
    return find_ghostscript()


def test_icc_simulation_keeps_file_verdict_and_peak_page(tmp_path, gs_bin):
    from app.service import summarize_issues, serialize_report

    src, fixed = tmp_path / "source.pdf", tmp_path / "fixed.pdf"
    doc = canvas.Canvas(str(src), pagesize=(144, 144))
    for fill in [(0, 0, 0, 1), (.9, .85, .75, .9)]:
        doc.setFillColor(CMYKColor(*fill))
        doc.rect(12, 12, 120, 120, stroke=0, fill=1)
        doc.showPage()
    doc.save()
    pre = inspect_pdf(src, gs_exe=gs_bin, tac_dpi=72)
    assert pre.max_tac_pct > 330
    assert pre.ink_comparison["page"] == 2 and pre.ink_comparison["dpi"] == 72
    assert pre.ink_comparison["source"] == "assumed"
    assert pre.ink_comparison["crpc1"] < 240 < pre.ink_comparison["gracol"]
    fix_pdf(src, fixed, ICC_CRPC1, ICC_GRACOL, bleed_mode="none", gs_exe=gs_bin, workers=1)
    post = inspect_pdf(fixed, gs_exe=gs_bin)
    sim = summarize_issues(serialize_report(post))["ink_comparison"]
    assert sim["source"] == "embedded" and "CRPC1" in sim["profile"]
    assert sim["page"] == 2 and sim["dpi"] == 100
    assert sim["crpc1"] == pytest.approx(post.max_tac_pct, abs=1)
    assert sim["crpc1"] < 240 < sim["gracol"]
    assert post.passed_strict_ingramspark and not post.errors
    assert "ink" not in post.tac_pages[1]["flags"]

    from app.preview import compare
    proof = compare(fixed, 2, "no_bleed_cmyk", gs_bin, tmp_path)
    for item in (proof["before_ink"], proof["after_ink"]):
        assert item["page"] == 2 and item["source"] == "embedded"
        assert item["crpc1"] < 240 < item["gracol"]


def test_ink_simulation_unavailable_is_not_zero(tmp_path, gs_bin, monkeypatch):
    import subprocess
    import preflight_engine as pe

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("gs", 6)

    monkeypatch.setattr(pe.subprocess, "run", timeout)
    for source in ("assumed", "invalid"):
        data = pe._compare_ink_profiles(tmp_path / "test.pdf", gs_bin, 1, 100, source, None)
        assert data["crpc1"] is None and data["gracol"] is None


def test_baseline_hell_5p_catches_all_injected_defects(gs_bin: str) -> None:
    rep = inspect_pdf(HELL_5P, gs_exe=gs_bin)
    assert rep.passed_strict_ingramspark is False
    assert rep.has_canva_metadata is True
    assert rep.has_pdfx_output_intent is False
    assert rep.object_icc_count >= 1
    assert rep.device_rgb_object_count >= 1
    assert rep.transparency_issue_count >= 5
    assert set(["Helvetica", "Helvetica-Bold", "Times-Roman"]).issubset(set(rep.unembedded_fonts))
    assert rep.pages_missing_trimbox == 5
    assert rep.pages_missing_bleedbox == 5
    assert rep.max_tac_pct >= 350.0
    assert rep.searchable_word_count == 340
    # Must catch intentional 140 DPI image on page 2
    p2_low = [i for i in rep.low_dpi_images if i.page == 2 and i.effective_dpi <= 145.0]
    assert len(p2_low) >= 1


def test_fix_cover_all4_strict_pdfx1a_and_polarity(tmp_path: Path, gs_bin: str) -> None:
    out = tmp_path / "cover_all4.pdf"
    meta = fix_pdf(
        HELL_5P,
        out,
        target_icc_path=ICC_CRPC1,
        source_cmyk_icc_path=ICC_GRACOL,
        condition_id="CGATS21_CRPC1",
        bleed_mode="all4",
        gs_exe=gs_bin,
    )
    assert meta["pages_hybrid_vector_text"] == 5
    assert any(w["page"] == 2 and w["effective_dpi"] == 140.0 for w in meta["source_low_dpi_warnings"])

    rep = inspect_pdf(out, gs_exe=gs_bin)
    assert rep.passed_strict_ingramspark is True, rep.errors
    assert rep.pdf_version == "1.3"
    assert rep.pdfx_conformance == "PDF/X-1a:2001"
    assert rep.has_pdfx_output_intent is True
    assert rep.output_intent_identifier == "CGATS21_CRPC1"
    assert rep.has_canva_metadata is False
    assert rep.object_icc_count == 0
    assert rep.device_rgb_object_count == 0
    assert rep.transparency_issue_count == 0
    assert rep.unembedded_fonts == []
    assert rep.total_fonts_seen == 3  # Helvetica, Helvetica-Bold, Times-Roman
    assert rep.searchable_word_count == 340  # 100% vector text preserved!
    assert rep.first_page_mediabox_in == [6.25, 9.25]
    assert rep.first_page_trimbox_in == [6.0, 9.0]
    assert rep.first_page_bleedbox_in == [6.25, 9.25]
    assert rep.max_tac_pct <= 240.0
    assert rep.pct_pixels_over_240 == 0.0
    assert rep.pure_black_text_sample == {"C": 0.0, "M": 0.0, "Y": 0.0, "K": 100.0, "TAC": 100.0}
    assert rep.k100_swatch_sample == {"C": 0.0, "M": 0.0, "Y": 0.0, "K": 100.0, "TAC": 100.0}
    assert rep.rich_black_swatch_sample is not None
    assert rep.rich_black_swatch_sample["TAC"] <= 240.0

    # Independent MuPDF renderer RGB polarity check (catches inverted CMYK JPEG bugs!)
    with fitz.open(out) as doc:
        pix = doc[0].get_pixmap(dpi=72, colorspace=fitz.csRGB, alpha=False)
        rgb = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
        h = rgb.shape[0]
        white = rgb[h - 1 - (57 + 9), 140 + 9]
        cream = rgb[h - 1 - (180 + 9), 250 + 9]
        k100 = rgb[h - 1 - (342 + 9), 371 + 9]
        rich = rgb[h - 1 - (440 + 9), 371 + 9]
        top_bleed = rgb[h - 1 - 661, 300 + 9]
        bot_bleed = rgb[h - 1 - 4, 200 + 9]
        assert white.min() >= 250
        assert cream[0] >= 235 and cream[1] >= 230 and cream[2] >= 220
        assert k100.max() <= 60
        assert rich.max() <= 35
        assert top_bleed[1] > top_bleed[0] + 40  # Teal header mirrored upward
        assert bot_bleed[0] > bot_bleed[2] + 100  # Orange footer mirrored downward


def test_fix_kdp_interior_alternating_outer_bleed_zero_gutter(tmp_path: Path, gs_bin: str) -> None:
    out = tmp_path / "kdp_interior.pdf"
    fix_pdf(
        HELL_5P,
        out,
        target_icc_path=ICC_CRPC1,
        source_cmyk_icc_path=ICC_GRACOL,
        bleed_mode="kdp_interior",
        gs_exe=gs_bin,
    )
    rep = inspect_pdf(out, gs_exe=gs_bin)
    assert rep.passed_strict_ingramspark is True, rep.errors
    assert rep.first_page_mediabox_in == [6.125, 9.25]
    assert rep.first_page_trimbox_in == [6.0, 9.0]
    assert rep.max_tac_pct <= 240.0
    assert rep.searchable_word_count == 340

    with pikepdf.open(out) as pdf:
        for i, page in enumerate(pdf.pages):
            tb = [round(float(x), 2) for x in page.obj["/TrimBox"]]
            mb = [round(float(x), 2) for x in page.obj["/MediaBox"]]
            assert mb == [0.0, 0.0, 441.0, 666.0]
            if i % 2 == 0:  # Odd (recto): 0pt left gutter, 9pt right outer bleed
                assert tb == [0.0, 9.0, 432.0, 657.0]
            else:  # Even (verso): 9pt left outer bleed, 0pt right gutter
                assert tb == [9.0, 9.0, 441.0, 657.0]


def test_fix_commercial_crop_marks_and_snap2007_and_flate(tmp_path: Path, gs_bin: str) -> None:
    out_crop = tmp_path / "commercial.pdf"
    fix_pdf(
        HELL_5P,
        out_crop,
        target_icc_path=ICC_CRPC1,
        source_cmyk_icc_path=ICC_GRACOL,
        bleed_mode="all4",
        crop_marks=True,
        gs_exe=gs_bin,
    )
    rc = inspect_pdf(out_crop, gs_exe=gs_bin)
    assert rc.passed_strict_ingramspark is True, rc.errors
    assert rc.first_page_mediabox_in == [6.75, 9.75]
    assert rc.first_page_bleedbox_in == [6.25, 9.25]
    assert rc.first_page_trimbox_in == [6.0, 9.0]
    assert rc.max_tac_pct <= 240.0

    out_snap = tmp_path / "snap_flate.pdf"
    fix_pdf(
        HELL_5P,
        out_snap,
        target_icc_path=ICC_SNAP,
        source_cmyk_icc_path=ICC_GRACOL,
        condition_id="SNAP2007",
        bleed_mode="all4",
        compression="flate",
        gs_exe=gs_bin,
    )
    rs = inspect_pdf(out_snap, gs_exe=gs_bin)
    assert rs.passed_strict_ingramspark is True, rs.errors
    assert rs.output_intent_identifier == "SNAP2007"
    assert rs.max_tac_pct <= 240.0


def test_fix_bw_gray_keeps_solid_k100_black_text(tmp_path: Path, gs_bin: str) -> None:
    out = tmp_path / "bw_gray.pdf"
    fix_pdf(
        HELL_5P,
        out,
        target_icc_path=ICC_CRPC1,
        source_cmyk_icc_path=ICC_GRACOL,
        bleed_mode="kdp_interior",
        color_mode="gray",
        gs_exe=gs_bin,
    )
    rep = inspect_pdf(out, gs_exe=gs_bin)
    assert rep.passed_strict_ingramspark is True, rep.errors
    assert rep.max_tac_pct <= 100.0
    assert rep.searchable_word_count == 340
    assert rep.pure_black_text_sample == {"C": 0.0, "M": 0.0, "Y": 0.0, "K": 100.0, "TAC": 100.0}
    assert rep.k100_swatch_sample == {"C": 0.0, "M": 0.0, "Y": 0.0, "K": 100.0, "TAC": 100.0}


def test_pure_vector_page_and_occluded_text_soundness(tmp_path: Path, gs_bin: str) -> None:
    # 1. Pure non-transparent vector page stays 100% vector while clamping 360% rich black & pure K text
    vec_in = tmp_path / "vec_in.pdf"
    c = canvas.Canvas(str(vec_in), pagesize=(432, 648))
    c.setFillColor(CMYKColor(0.9, 0.9, 0.9, 0.9))
    c.rect(340, 420, 62, 121, fill=1, stroke=0)
    c.setFillColor(CMYKColor(0, 0, 0, 1))
    c.rect(340, 325, 62, 82, fill=1, stroke=0)
    c.setFillColor(Color(1, 1, 1))
    c.rect(36, 46, 120, 22, fill=1, stroke=0)
    c.setFillColor(Color(0, 0, 0))
    c.setFont("Times-Roman", 11)
    c.drawString(42, 53, "PURE BLACK CHECK")
    c.showPage()
    c.save()

    vec_out = tmp_path / "vec_out.pdf"
    m_vec = fix_pdf(vec_in, vec_out, target_icc_path=ICC_CRPC1, source_cmyk_icc_path=ICC_GRACOL, gs_exe=gs_bin)
    assert m_vec["pages_pure_vector"] == 1
    assert m_vec["pages_hybrid_vector_text"] == 0
    rv = inspect_pdf(vec_out, gs_exe=gs_bin)
    assert rv.passed_strict_ingramspark is True, rv.errors
    assert rv.max_tac_pct <= 240.0
    assert rv.unembedded_fonts == []
    assert rv.searchable_word_count == 3
    assert rv.pure_black_text_sample == {"C": 0.0, "M": 0.0, "Y": 0.0, "K": 100.0, "TAC": 100.0}

    # 2. Occluded text behind a semi-transparent veil MUST NOT be lifted in front of the veil!
    occ_in = tmp_path / "occ_in.pdf"
    c2 = canvas.Canvas(str(occ_in), pagesize=(432, 648))
    c2.setFillColor(Color(0, 0, 0))
    c2.setFont("Helvetica-Bold", 18)
    c2.drawString(50, 300, "HIDDEN_BEHIND_VEIL")
    c2.saveState()
    c2.setFillColor(Color(1.0, 1.0, 1.0, alpha=0.6))
    c2.rect(40, 285, 280, 40, fill=1, stroke=0)
    c2.restoreState()
    c2.setFillColor(Color(0, 0, 0))
    c2.drawString(50, 120, "CLEAR_VECTOR_TEXT")
    c2.showPage()
    c2.save()

    occ_out = tmp_path / "occ_out.pdf"
    m_occ = fix_pdf(occ_in, occ_out, target_icc_path=ICC_CRPC1, source_cmyk_icc_path=ICC_GRACOL, gs_exe=gs_bin)
    assert m_occ["pages_hybrid_vector_text"] == 1
    assert m_occ["vector_text_blocks_lifted"] == 1
    with fitz.open(occ_out) as doc:
        txt = doc[0].get_text()
        assert "CLEAR_VECTOR_TEXT" in txt
        assert "HIDDEN_BEHIND_VEIL" not in txt  # Properly kept in flattened alpha-composited layer!


def test_keep_size_offset_boxes_and_text_ink_bounds(tmp_path: Path, gs_bin: str) -> None:
    """A nearby tint must not force a short word into the background."""
    src, out = tmp_path / "offset.pdf", tmp_path / "result.pdf"
    media = [-12, 7.62, 420, 655.62]
    trim = [0, 20, 408, 640]
    bleed = [-6, 12, 414, 648]
    with fitz.open() as doc:
        p = doc.new_page(width=432, height=648)
        p.insert_font(fontname="Study", fontbuffer=fitz.Font("helv").buffer)
        p.insert_text((48, 100), "SMALL", fontsize=14, fontname="Study", color=(0, 0, 0, 1))
        p.insert_text((48, 200), "BEHIND", fontsize=14, fontname="Study")
        p.draw_rect((114, 70, 170, 130), fill=(1, 0, 0), color=None, fill_opacity=.55)
        p.draw_rect((30, 155, 170, 220), fill=(0, 0, 1), color=None, fill_opacity=.45)
        with pikepdf.open(io.BytesIO(doc.tobytes())) as pdf:
            page = pdf.pages[0]
            page.obj.MediaBox = pikepdf.Array(media)
            page.obj.TrimBox = pikepdf.Array(trim)
            page.obj.BleedBox = pikepdf.Array(bleed)
            pdf.save(src)

    fix_pdf(src, out, ICC_CRPC1, ICC_GRACOL, gs_exe=gs_bin, bleed_mode="none")
    with pikepdf.open(out) as pdf:
        p = pdf.pages[0]
        for key, expected in (("/MediaBox", media), ("/TrimBox", trim), ("/BleedBox", bleed)):
            assert np.allclose(list(map(float, p.obj[key])), expected, atol=.001)
        profile = pdf.Root.OutputIntents[0].DestOutputProfile
        assert profile.read_bytes() == ICC_CRPC1.read_bytes()
        assert len(profile.read_raw_bytes()) < 2634738
    with fitz.open(src) as original, fitz.open(out) as fixed:
        assert "SMALL" in fixed[0].get_text() and "BEHIND" not in fixed[0].get_text()
        # Subsetting can change font ascenders. Compare glyph origins, not line boxes.
        assert np.allclose(original[0].get_texttrace()[0]["chars"][0][2],
                           fixed[0].get_texttrace()[0]["chars"][0][2], atol=.01)
        for box in ((35, 72, 190, 146), (35, 170, 190, 226)):
            def pixels(page):
                return np.frombuffer(page.get_pixmap(clip=fitz.Rect(box), colorspace=fitz.csGRAY).samples, np.uint8)
            assert np.corrcoef(pixels(original[0]), pixels(fixed[0]))[0, 1] > .90
    assert inspect_pdf(out, gs_exe=gs_bin).passed_strict_ingramspark


def test_50_page_color_book_under_30s(tmp_path: Path, gs_bin: str) -> None:
    out = tmp_path / "fixed_50p.pdf"
    meta = fix_pdf(
        HELL_50P,
        out,
        target_icc_path=ICC_CRPC1,
        source_cmyk_icc_path=ICC_GRACOL,
        bleed_mode="all4",
        gs_exe=gs_bin,
    )
    assert meta["timings_sec"]["total"] < 30.0, meta["timings_sec"]
    assert meta["output_size_kb"] < 15_000.0  # Well under 15 MB for 50 full-color 300 DPI pages
    sampled = inspect_pdf(out, gs_exe=gs_bin, tac_sample_pages=10)
    assert len(sampled.tac_pages) == 10 and not sampled.passed_strict_ingramspark
    rep = inspect_pdf(out, gs_exe=gs_bin)
    assert len(rep.tac_pages) == 50
    assert rep.passed_strict_ingramspark is True, rep.errors
    assert rep.page_count == 50
    assert rep.max_tac_pct <= 240.0
    assert rep.pct_pixels_over_240 == 0.0
    assert rep.object_icc_count == 0
    assert rep.device_rgb_object_count == 0
    assert rep.transparency_issue_count == 0
    assert rep.unembedded_fonts == []
    assert rep.searchable_word_count == 3380  # 100% vector words preserved across 50 pages


def _assert_iso_pdfx1a_and_qpdf_clean(pdf_path: Path) -> None:
    with pikepdf.open(pdf_path) as pdf:
        assert not pdf.is_encrypted
        assert pdf.pdf_version == "1.3"
        di = pdf.docinfo
        assert str(di.get("/GTS_PDFXVersion", "")) == "PDF/X-1:2001"
        assert str(di.get("/GTS_PDFXConformance", "")) == "PDF/X-1a:2001"
        assert str(di.get("/Trapped", "")) in ("/True", "/False")
        for req in ("/Title", "/CreationDate", "/ModDate"):
            assert req in di
        for bad in ("/OCProperties", "/OpenAction", "/AA", "/JavaScript", "/StructTreeRoot"):
            assert bad not in pdf.Root
        ois = pdf.Root.get("/OutputIntents")
        assert isinstance(ois, pikepdf.Array) and len(ois) >= 1
        assert str(ois[0].get("/S", "")) == "/GTS_PDFX"
        for pg in pdf.pages:
            res = pg.obj.get("/Resources", {})
            if isinstance(res, pikepdf.Dictionary) and "/XObject" in res:
                for xo in res["/XObject"].values():
                    if isinstance(xo, pikepdf.Stream) and "DCTDecode" in str(xo.get("/Filter", "")):
                        raw = xo.read_raw_bytes()
                        assert raw[:2] == b"\xff\xd8" and raw[-2:] == b"\xff\xd9", "Truncated JPEG EOI"
        assert pdf.check_pdf_syntax() == []
        if "/Keywords" in di:
            assert "canva" not in str(di["/Keywords"]).lower()
            assert "DAF" not in str(di["/Keywords"]) and "DAG" not in str(di["/Keywords"])


def test_real_canva_exports_pass_strict_pdfx1a_and_layout_regression(tmp_path: Path, gs_bin: str) -> None:
    real_dir = ROOT / "samples" / "real_canva"
    c1 = real_dir / "canva_1_flyer_wikeys.pdf"
    c2 = real_dir / "canva_2_Booklet_of_recommendations-WISE.pdf"
    if not (c1.exists() and c2.exists()):
        pytest.skip("Optional public real Canva samples not present")

    o1 = tmp_path / "fixed_c1.pdf"
    fix_pdf(c1, o1, target_icc_path=ICC_CRPC1, source_cmyk_icc_path=ICC_GRACOL, bleed_mode="all4", gs_exe=gs_bin)
    r1 = inspect_pdf(o1, gs_exe=gs_bin)
    assert r1.passed_strict_ingramspark is True, r1.errors
    assert r1.max_tac_pct <= 240.0 and r1.pct_pixels_over_240 == 0.0
    assert r1.searchable_word_count >= 100
    assert r1.unembedded_fonts == []
    _assert_iso_pdfx1a_and_qpdf_clean(o1)

    o2 = tmp_path / "fixed_c2.pdf"
    fix_pdf(c2, o2, target_icc_path=ICC_CRPC1, source_cmyk_icc_path=ICC_GRACOL, bleed_mode="all4", gs_exe=gs_bin)
    r2 = inspect_pdf(o2, gs_exe=gs_bin, tac_sample_pages=8)
    assert r2.passed_strict_ingramspark is True, r2.errors
    assert r2.max_tac_pct <= 240.0 and r2.pct_pixels_over_240 == 0.0
    assert r2.object_icc_count == 0 and r2.device_rgb_object_count == 0 and r2.transparency_issue_count == 0
    assert r2.searchable_word_count >= 1580
    assert r2.unembedded_fonts == []
    _assert_iso_pdfx1a_and_qpdf_clean(o2)

    with fitz.open(c2) as din, fitz.open(o2) as dout:
        clip = fitz.Rect(9.0, 9.0, dout[0].rect.width - 9.0, dout[0].rect.height - 9.0)
        ap = din[0].get_pixmap(dpi=72, colorspace=fitz.csRGB, alpha=False)
        bp = dout[0].get_pixmap(dpi=72, clip=clip, colorspace=fitz.csRGB, alpha=False)
        from PIL import Image
        a = np.frombuffer(ap.samples, dtype=np.uint8).reshape(ap.height, ap.width, 3).astype(np.float32)
        b = np.array(Image.frombytes("RGB", (bp.width, bp.height), bp.samples).resize((ap.width, ap.height)), dtype=np.float32)
        la = 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]
        lb = 0.299 * b[:, :, 0] + 0.587 * b[:, :, 1] + 0.114 * b[:, :, 2]
        assert float(np.corrcoef(la.ravel(), lb.ravel())[0, 1]) >= 0.98


def test_s1_existing_trimbox_preserved_without_double_bleed(tmp_path: Path, gs_bin: str) -> None:
    """S1 regression: a 6.25x9.25 PDF that ALREADY has a 6x9 TrimBox MUST NOT be double-bled to 6.5x9.5."""
    src_raw = tmp_path / "already_bled_raw.pdf"
    c = canvas.Canvas(str(src_raw), pagesize=(450, 666))  # 6.25 x 9.25 in
    c.setFillColor(Color(0.1, 0.35, 0.55))
    c.rect(0, 0, 450, 666, fill=1, stroke=0)
    c.setFillColor(Color(1, 1, 1))
    c.setFont("Helvetica-Bold", 18)
    c.drawString(50, 330, "EXISTING BLEED TEST")
    c.showPage()
    c.save()

    src = tmp_path / "already_bled.pdf"
    with pikepdf.open(src_raw) as pdf:
        pdf.pages[0].obj["/TrimBox"] = pikepdf.Array([9, 9, 441, 657])  # Exact 6.0 x 9.0 in inset
        pdf.pages[0].obj["/BleedBox"] = pikepdf.Array([0, 0, 450, 666])
        pdf.save(src)

    pre = inspect_pdf(src, gs_exe=gs_bin)
    assert pre.has_existing_bleed is True
    assert pre.min_bleed_in == 0.125

    for mode in ("all4", "none"):
        out = tmp_path / f"out_{mode}.pdf"
        meta = fix_pdf(
            src,
            out,
            target_icc_path=ICC_CRPC1,
            source_cmyk_icc_path=ICC_GRACOL,
            bleed_mode=mode,
            gs_exe=gs_bin,
        )
        assert meta["existing_bleed_preserved_pages"] == 1
        post = inspect_pdf(out, gs_exe=gs_bin)
        assert post.passed_strict_ingramspark is True, post.errors
        assert post.first_page_mediabox_in == [6.25, 9.25]
        assert post.first_page_bleedbox_in == [6.25, 9.25]
        assert post.first_page_trimbox_in == [6.0, 9.0]
        assert post.searchable_word_count == 3


def test_s1_kdp_interior_trims_existing_gutter_bleed_to_6_125x9_25(tmp_path: Path, gs_bin: str) -> None:
    """Round 2 Issue E regression: 4-side-bled 6.25x9.25 PDF under kdp_interior MUST trim spine gutter to 6.125x9.25."""
    src_raw = tmp_path / "bled_2p_raw.pdf"
    c = canvas.Canvas(str(src_raw), pagesize=(450, 666))  # 6.25 x 9.25 in
    # Page 1 (odd/recto, pure vector): left edge is spine gutter
    c.setFillColor(CMYKColor(0.2, 0.1, 0.0, 0.0))
    c.rect(0, 0, 450, 666, fill=1, stroke=0)
    c.setFillColor(CMYKColor(0, 0, 0, 1))
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, 330, "RECTO PAGE ONE")
    c.showPage()
    # Page 2 (even/verso, transparent/hybrid): right edge is spine gutter
    c.setFillColor(Color(0.1, 0.35, 0.55))
    c.rect(0, 0, 450, 666, fill=1, stroke=0)
    c.saveState()
    c.setFillColor(Color(1, 1, 1, alpha=0.4))
    c.rect(30, 500, 390, 80, fill=1, stroke=0)
    c.restoreState()
    c.setFillColor(Color(1, 1, 1))
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, 330, "VERSO PAGE TWO")
    c.showPage()
    c.save()

    src = tmp_path / "bled_2p.pdf"
    with pikepdf.open(src_raw) as pdf:
        for pg in pdf.pages:
            pg.obj["/TrimBox"] = pikepdf.Array([9, 9, 441, 657])  # 6.0 x 9.0 in inset
            pg.obj["/BleedBox"] = pikepdf.Array([0, 0, 450, 666])
        pdf.save(src)

    for cmode in ("cmyk", "gray"):
        out = tmp_path / f"kdp_{cmode}.pdf"
        fix_pdf(
            src,
            out,
            target_icc_path=ICC_CRPC1,
            source_cmyk_icc_path=ICC_GRACOL,
            bleed_mode="kdp_interior",
            color_mode=cmode,
            gs_exe=gs_bin,
        )
        post = inspect_pdf(out, gs_exe=gs_bin)
        assert post.passed_strict_ingramspark is True, post.errors
        assert post.first_page_mediabox_in == [6.125, 9.25]
        assert post.first_page_bleedbox_in == [6.125, 9.25]
        assert post.first_page_trimbox_in == [6.0, 9.0]
        assert post.searchable_word_count == 6
        with pikepdf.open(out) as pdf:
            mb0 = [round(float(x), 2) for x in pdf.pages[0].obj["/MediaBox"]]
            tb0 = [round(float(x), 2) for x in pdf.pages[0].obj["/TrimBox"]]
            mb1 = [round(float(x), 2) for x in pdf.pages[1].obj["/MediaBox"]]
            tb1 = [round(float(x), 2) for x in pdf.pages[1].obj["/TrimBox"]]
            assert mb0 == [0.0, 0.0, 441.0, 666.0]
            assert tb0 == [0.0, 9.0, 432.0, 657.0]  # Odd page: 0pt left gutter, 9pt right outer bleed
            assert mb1 == [0.0, 0.0, 441.0, 666.0]
            assert tb1 == [9.0, 9.0, 441.0, 657.0]  # Even page: 9pt left outer bleed, 0pt right gutter


def test_s3_unembedded_custom_font_detected_and_reported(tmp_path: Path, gs_bin: str) -> None:
    """S3 regression: unembedded non-Base14 custom font must be flagged in inspect AND reported by fix_pdf."""
    src = tmp_path / "custom_unembedded.pdf"
    pdf = pikepdf.Pdf.new()
    page = pdf.add_blank_page(page_size=(432, 648))
    font_dict = pikepdf.Dictionary(
        Type=pikepdf.Name("/Font"),
        Subtype=pikepdf.Name("/Type1"),
        BaseFont=pikepdf.Name("/Montserrat-Bold"),
    )
    page.obj["/Resources"] = pikepdf.Dictionary(
        Font=pikepdf.Dictionary(F1=pdf.make_indirect(font_dict))
    )
    page.obj["/Contents"] = pdf.make_stream(b"0 0 0 1 k BT /F1 18 Tf 50 500 Td (Custom Font Check) Tj ET\n")
    pdf.save(src)

    pre = inspect_pdf(src, gs_exe=gs_bin)
    assert pre.passed_strict_ingramspark is False
    assert "Montserrat-Bold" in pre.unembedded_fonts
    assert "Montserrat-Bold" in pre.unembedded_nonstandard_fonts

    out = tmp_path / "custom_out.pdf"
    meta = fix_pdf(
        src,
        out,
        target_icc_path=ICC_CRPC1,
        source_cmyk_icc_path=ICC_GRACOL,
        bleed_mode="none",
        gs_exe=gs_bin,
    )
    sub_names = [x["original"] for x in meta["substituted_nonstandard_fonts"]]
    assert any("Montserrat-Bold" in n for n in sub_names), meta


def test_s4b_page7_high_tac_cmyk_jpeg_caught_by_inspect_and_fixed(tmp_path: Path, gs_bin: str) -> None:
    """S4b regression: high-TAC CMYK photo hiding on page 7 (or page 25 of a 25p book) is caught & fixed."""
    from PIL import Image

    # Build a 360% TAC CMYK JPEG (C=90%, M=90%, Y=90%, K=90%)
    cmyk_img = tmp_path / "rich360.jpg"
    arr = np.full((120, 120, 4), int(round(0.90 * 255)), dtype=np.uint8)
    Image.fromarray(arr, mode="CMYK").save(cmyk_img, format="JPEG", quality=95)

    def _build_book(dest: Path, total_pages: int, bad_page_1based: int) -> None:
        c = canvas.Canvas(str(dest), pagesize=(432, 648))
        for p in range(1, total_pages + 1):
            c.setFillColor(CMYKColor(0, 0, 0, 1))
            c.setFont("Helvetica", 12)
            c.drawString(50, 580, f"Page {p} clean body text")
            if p == bad_page_1based:
                c.drawImage(str(cmyk_img), 100, 200, width=200, height=200)
            c.showPage()
        c.save()

    # 1. 8-page book with defect on page 7 (default tac_sample_pages=20 scans all 8 pages)
    book8 = tmp_path / "book8_p7.pdf"
    _build_book(book8, total_pages=8, bad_page_1based=7)
    pre8 = inspect_pdf(book8, gs_exe=gs_bin)
    assert pre8.passed_strict_ingramspark is False
    assert pre8.max_tac_pct >= 330.0

    fixed8 = tmp_path / "book8_p7_fixed.pdf"
    fix_pdf(
        book8,
        fixed8,
        target_icc_path=ICC_CRPC1,
        source_cmyk_icc_path=ICC_GRACOL,
        bleed_mode="kdp_interior",
        gs_exe=gs_bin,
    )
    post8 = inspect_pdf(fixed8, gs_exe=gs_bin)
    assert post8.passed_strict_ingramspark is True, post8.errors
    assert post8.max_tac_pct <= 240.0 and post8.pct_pixels_over_240 == 0.0

    # 2. 25-page book with defect on page 25 (last page) -> stratified sampling MUST include page 25!
    book25 = tmp_path / "book25_p25.pdf"
    _build_book(book25, total_pages=25, bad_page_1based=25)
    pre25 = inspect_pdf(book25, gs_exe=gs_bin)
    assert pre25.max_tac_pct >= 330.0


def test_s5_pure_vector_k100_bleed_strip_stays_pure_k100(tmp_path: Path, gs_bin: str) -> None:
    """S5 regression: pure-vector K=100% full-bleed background MUST NOT turn into 4-color rich black in bleed strips."""
    import subprocess
    from PIL import Image

    src = tmp_path / "vec_k100.pdf"
    c = canvas.Canvas(str(src), pagesize=(432, 648))  # 6x9 in
    c.setFillColor(CMYKColor(0, 0, 0, 1))
    c.rect(0, 0, 432, 648, fill=1, stroke=0)
    c.setFillColor(CMYKColor(0, 0, 0, 0))
    c.setFont("Helvetica-Bold", 18)
    c.drawString(120, 320, "PURE K100 BLEED")
    c.showPage()
    c.save()

    out = tmp_path / "vec_k100_out.pdf"
    meta = fix_pdf(
        src,
        out,
        target_icc_path=ICC_CRPC1,
        source_cmyk_icc_path=ICC_GRACOL,
        bleed_mode="all4",
        gs_exe=gs_bin,
    )
    assert meta["pages_pure_vector"] == 1
    post = inspect_pdf(out, gs_exe=gs_bin)
    assert post.passed_strict_ingramspark is True, post.errors
    assert post.max_tac_pct <= 105.0, f"Pure K100 vector bleed contaminated into 4-color black: TAC={post.max_tac_pct}%"

    # Render with Ghostscript tiff32nc and sample all 4 outer bleed strips (4px inside 12.5px bleed margin @ 100 DPI)
    tif = tmp_path / "bleed_check.tif"
    proc = subprocess.run(
        [gs_bin, "-dBATCH", "-dNOPAUSE", "-q", "-sDEVICE=tiff32nc", "-r100", f"-sOutputFile={tif}", str(out)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0 and tif.exists(), proc.stderr
    arr = np.array(Image.open(tif), dtype=np.float32) * (100.0 / 255.0)
    h, w, _ = arr.shape
    samples = [
        arr[4, w // 2],      # top bleed strip
        arr[h - 5, w // 2],  # bottom bleed strip
        arr[h // 2, 4],      # left bleed strip
        arr[h // 2, w - 5],  # right bleed strip
    ]
    for px in samples:
        c_v, m_v, y_v, k_v = [float(v) for v in px]
        assert c_v <= 1.0 and m_v <= 1.0 and y_v <= 1.0 and k_v >= 99.0, (
            f"Bleed strip pixel not pure K100: C={c_v:.1f} M={m_v:.1f} Y={y_v:.1f} K={k_v:.1f}"
        )

