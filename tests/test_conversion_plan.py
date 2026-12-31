"""Browser regressions with synthetic reports. No checkout or off-site traffic."""
from pathlib import Path

from app.service import summarize_issues
from test_book_size import BASE, browser_page, document  # noqa: F401
from test_webapp_e2e import _fake_inspect_fail, _fake_inspect_pass


def inspect_file(page, report, *, purpose=None, path="/", pages=1):
    calls = []
    pre = summarize_issues(dict(report, page_count=pages))

    def inspect(route):
        calls.append("inspect")
        route.fulfill(json={
            "job_id": "11111111-1111-1111-1111-111111111111", "token": "synthetic",
            "preset": "no_bleed_cmyk", "status": "inspected", "filename": "sample.pdf",
            "file_size_bytes": 5120, "page_count": pages, "pre_inspect": pre,
        })

    page.route("**/api/inspect", inspect)
    page.goto(BASE + path)
    page.set_input_files("#pdf-input", document(*([(152.4, 228.6)] * pages)))
    page.locator("#local-upload").wait_for()
    if pages > 1:
        cover = page.locator('#local-purpose option[value="cover"]')
        assert cover.get_attribute("disabled") is not None
    if purpose:
        page.select_option("#local-purpose", purpose)
    assert not calls
    page.click("#local-upload")
    page.locator("#report-next").wait_for()
    assert calls == ["inspect"]


def test_canva_print_intent_and_optional_conversion(browser_page):
    p = browser_page
    report = dict(_fake_inspect_pass(Path(__file__)), has_canva_metadata=True,
                  device_rgb_object_count=1, max_tac_pct=295.7)
    inspect_file(p, report, purpose="print", path="/canva-to-pdf-x-1a-2001")
    assert p.input_value("#print-part") == "print"
    assert p.input_value("#edge") == "keep" and p.is_disabled("#edge")
    assert "295.7%" in p.inner_text("#conversion-plan")
    assert "RGB" in p.inner_text("#conversion-plan")
    assert "Optional" in p.inner_text("#conversion-plan")
    assert p.is_hidden("#checkout-panel")
    p.check("#opt-conversion")
    assert p.is_disabled("#btn-checkout")
    p.check("#confirm-output")
    assert p.is_enabled("#btn-checkout")
    p.select_option("#platform", "ingram")
    assert not p.is_checked("#confirm-output")
    assert p.input_value("#print-part") == ""
    assert p.is_hidden("#checkout-panel")
    p.select_option("#print-part", "cover")
    assert p.is_enabled("#edge") and p.is_disabled("#btn-checkout")
    assert "Optional" not in p.inner_text("#conversion-plan")
    assert not p.evaluate("document.documentElement.scrollWidth > innerWidth")


def test_canva_partial_and_manual(browser_page):
    p = browser_page
    low = [{"page": 2, "effective_dpi": 115, "severity": "critical"}]
    report = dict(_fake_inspect_fail(Path(__file__)), low_dpi_images=low)
    inspect_file(p, report, pages=2, path="/?lang=zh")
    assert p.input_value("#print-part") == ""
    assert p.is_disabled("#preview-button")
    p.select_option("#print-part", "interior")
    assert "115 DPI" in p.inner_text("#conversion-plan")
    assert "Canva" in p.inner_text("#conversion-plan")
    assert p.is_hidden("#checkout-panel")
    p.check("#confirm-dpi")
    assert p.is_disabled("#btn-checkout")
    p.check("#confirm-output")
    assert p.is_enabled("#btn-checkout")
    p.select_option("#colour", "gray")
    assert p.is_hidden("#checkout-panel") and not p.is_checked("#confirm-dpi")
    assert "灰度" in p.inner_text("#conversion-plan")
    assert "240%" not in p.inner_text("#conversion-plan")
    report["unembedded_nonstandard_fonts"] = ["MissingCustom"]
    inspect_file(p, report, pages=2)
    assert p.is_hidden("#conversion-plan") and p.is_hidden("#checkout-panel")
    assert p.is_hidden("#preview-button")


def test_clean_no_sale_and_non_canva(browser_page):
    p = browser_page
    inspect_file(p, _fake_inspect_pass(Path(__file__)))
    assert p.is_hidden("#conversion-plan") and p.is_hidden("#checkout-panel")
    report = dict(_fake_inspect_fail(Path(__file__)), has_canva_metadata=False)
    inspect_file(p, report)
    assert "Canva" not in p.inner_text("#conversion-plan")
    assert "transparency" in p.inner_text("#conversion-plan")
    assert p.is_disabled("#btn-checkout")


def test_ingram_cover_and_grayscale_picker(browser_page):
    p = browser_page
    calls = []

    def inspect(route):
        preset = "no_bleed_gray" if b"no_bleed_gray" in route.request.post_data_buffer else "no_bleed_cmyk"
        assert preset.encode() in route.request.post_data_buffer
        calls.append(preset)
        pre = summarize_issues(dict(_fake_inspect_fail(Path(__file__)), page_count=pages))
        route.fulfill(json={
            "job_id": str(len(calls)) * 32, "token": "synthetic", "status": "inspected",
            "preset": preset, "filename": "sample.pdf", "page_count": pages,
            "file_size_bytes": 4096, "pre_inspect": pre,
        })

    p.route("**/api/inspect", inspect)
    for suffix in ("", "?lang=zh"):
        for slug, pages, part, color in (
            ("240-ink-limit", 1, "cover", "cmyk"),
            ("icc-profile-rejected", 2, "interior", "gray"),
        ):
            p.goto(BASE + "/fix-ingramspark-" + slug + suffix)
            if part == "cover":
                p.click('a[href="#cover-ink"]')
                assert p.is_checked("#show-ink")
                p.uncheck("#show-ink")
                assert "309.8%" in p.inner_text("#cover-ink")
                assert "226.3%" in p.inner_text("#cover-ink")
            else:
                p.click('a[href="#bw-interior"]')
                assert p.locator("#bw-interior img").count() == 2
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
            count = len(calls)
            sample = document(*([(152.4, 228.6)] * pages))
            p.set_input_files("#pdf-input", sample)
            p.select_option("#local-purpose", "gray")
            p.click("#local-close")
            p.locator("#local-check").wait_for(state="hidden")
            p.set_input_files("#pdf-input", sample)
            p.locator("#local-purpose").wait_for()
            assert p.input_value("#local-purpose") == part
            cover = p.locator('#local-purpose option[value="cover"]')
            assert (cover.get_attribute("disabled") is not None) == (pages > 1)
            p.select_option("#local-purpose", "gray")
            p.press("#local-purpose", "Home")
            assert p.input_value("#local-purpose") == part
            if color == "gray":
                p.select_option("#local-purpose", "gray")
            assert len(calls) == count
            p.click("#local-upload")
            p.locator("#report-next").wait_for()
            assert calls[count:] == ["no_bleed_" + color]
            assert p.input_value("#platform") == "ingram"
            assert p.input_value("#print-part") == part
            assert p.input_value("#colour") == color and p.input_value("#edge") == "keep"
            assert p.is_disabled("#btn-checkout")
