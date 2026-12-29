"""Regression coverage for the local KDP to IngramSpark transfer workflow."""
import io

import pikepdf
from test_book_size import BASE, browser_page, document  # noqa: F401

PATH = "/kdp-to-ingramspark-pdf-checker"
NOTICE = "/ingramspark-pdf-rejection-checker"
ICC = "/fix-ingramspark-icc-profile-rejected"


def resources_pdf():
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(432, 648))
        nested = pdf.make_stream(b"")
        nested.Subtype = pikepdf.Name.Form
        nested.BBox = [0, 0, 432, 648]
        profile = pdf.make_stream(b"test")
        profile.N = 3
        nested.Resources = pikepdf.Dictionary(
            ColorSpace=pikepdf.Dictionary(Photograph=[pikepdf.Name.ICCBased, profile]),
            Font=pikepdf.Dictionary(F1=pikepdf.Dictionary(
                Subtype=pikepdf.Name.Type1, BaseFont=pikepdf.Name.Helvetica)))
        page.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Placed=nested))
        second = pdf.add_blank_page(page_size=(432, 648))
        second.Resources = pikepdf.Dictionary(
            ColorSpace=pikepdf.Dictionary(Cs=pikepdf.Name.DeviceRGB),
            Font=pikepdf.Dictionary(F2=pikepdf.Dictionary(
                Subtype=pikepdf.Name.TrueType, FontDescriptor=pikepdf.Dictionary(
                    FontFile2=pdf.make_stream(b"fixture")))))
        buf = io.BytesIO()
        pdf.save(buf)
        return dict(name="local-test.pdf", mimeType="application/pdf", buffer=buf.getvalue())


def test_transfer_entry_and_notice(browser_page):
    p = browser_page
    for suffix in ("", "?lang=zh"):
        for parent in ("/kdp-cover-size-checker", "/ingramspark-cover-size-checker"):
            p.goto(BASE + parent + suffix)
            assert p.locator('a[href="' + PATH + suffix + '"]').count()
        p.goto(BASE + "/" + suffix)
        p.locator('nav a[href="' + PATH + suffix + '"]').first.click()
        assert p.get_attribute("link[rel=canonical]", "href") == BASE + PATH + suffix
        assert p.locator("#upload-panel").count() == 0
        p.click("#tr-demo")
        assert "-0.06 / 0" in p.inner_text("#tr-rows")
        assert p.is_visible("#tr-icc") and p.is_hidden("#tr-scan")
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        p.click("#tr-icc")
        assert p.url == BASE + ICC + suffix
        p.locator('.hero a[href*="rejection-checker"]').first.click()
        assert p.url == BASE + NOTICE + suffix + "#notice-input"
        p.fill("#notice-input", "COVER: PDF contains ICC color profiles")
        p.click("#notice-analyze")
        assert "ICC" in p.inner_text("#notice-result")
        p.locator('.hero a[href*="kdp-to-ingram"]').first.click()
        assert not p.input_value("#tr-width") and p.is_hidden("#tr-report")


def test_transfer_resource_hints(browser_page):
    p = browser_page
    p.goto(BASE + PATH)
    p.click("#tr-inside")
    p.set_input_files("#tr-file", resources_pdf())
    p.click("#tr-check")
    assert "unverified" in p.inner_text("#tr-title")
    assert "ICC" in p.inner_text("#tr-rows tr:first-child")
    assert "Font" in p.inner_text("#tr-rows tr:first-child")
    assert "RGB" in p.inner_text("#tr-rows tr:last-child")
    assert "Font" not in p.inner_text("#tr-rows tr:last-child")
    assert p.is_visible("#tr-font") and p.is_hidden("#tr-scan")
    p.fill("#tr-width","6")
    p.click("#tr-check")
    assert p.is_hidden("#tr-report") and p.inner_text("#tr-error")
    p.fill("#tr-height","9")
    p.click("#tr-check")
    assert "matches" in p.inner_text("#tr-title")
    p.select_option("#tr-unit", "mm")
    assert p.input_value("#tr-width") == "152.4"
    assert "matches" in p.inner_text("#tr-title")
    p.click("#tr-cover")
    assert p.is_hidden("#tr-report") and not p.input_value("#tr-file")


def test_transfer_stale_results_and_limits(browser_page):
    p = browser_page
    p.goto(BASE + PATH)
    p.click("#tr-demo")
    p.set_input_files("#tr-file", document((154,216), (154,216)))
    p.click("#tr-check")
    assert "one page" in p.inner_text("#tr-title") and not p.input_value("#tr-width")
    p.click("#tr-inside")
    p.select_option("#tr-unit", "mm")
    p.fill("#tr-width","154")
    p.fill("#tr-height","216")
    for value, flag in ((154.1, False), (154.11, True)):
        p.set_input_files("#tr-file", document((value,216), scale=2))
        p.click("#tr-check")
        assert p.is_hidden("#tr-scan") == flag
    p.set_input_files("#tr-file", document((154,216), rotation=90, crop=True))
    p.click("#tr-check")
    assert "Rotation" in p.inner_text("#tr-rows") and "Crop" in p.inner_text("#tr-rows")
    p.set_input_files("#tr-file", document(*([(154,216)] * 11)))
    p.click("#tr-check")
    assert p.is_visible("#tr-limit") and p.is_hidden("#tr-scan")
    p.set_input_files("#tr-file", document((154,216), locked=True))
    p.get_by_text("Unlock this PDF").wait_for()
    assert p.is_hidden("#tr-report")
    p.set_input_files("#tr-file", dict(name="invalid.pdf", mimeType="application/pdf", buffer=b"%"))
    p.get_by_text("Cannot read this PDF").wait_for()
    p.set_input_files("#tr-file", dict(name="oversize.pdf", mimeType="application/pdf", buffer=b"x"*1048577))
    assert "exceeds" in p.inner_text("#tr-error")
    p.clock.install()
    p.evaluate("() => {window.Worker = class { postMessage(){} terminate(){window.cancelled=true} }}")
    p.set_input_files("#tr-file", document((154,216)))
    p.click("#tr-reset")
    assert p.is_enabled("#tr-check") and p.evaluate("window.cancelled")
    p.set_input_files("#tr-file", document((154,216)))
    p.clock.fast_forward(20001)
    assert "timed out" in p.inner_text("#tr-error") and p.is_enabled("#tr-check")
