"""Check the browser-only book tools against synthetic PDFs and isolated app routes."""
import io
from urllib.parse import urlsplit

import pikepdf
import pytest
from fastapi.testclient import TestClient
from test_webapp_e2e import _make_settings

from app.main import create_app

BV = "/bookvault-pdf-size-checker"
KG = "/canva-kdp-alternating-bleed-zero-gutter"
BASE = "https://inkcap.test"


def document(*sizes, rotation=0, crop=False, locked=False, scale=1):
    with pikepdf.Pdf.new() as pdf:
        for w, h in sizes:
            width, height = [v * 72 / 25.4 / scale for v in (w, h)]
            page = pdf.add_blank_page(page_size=(width, height))
            page.obj.Rotate = rotation
            page.obj.UserUnit = scale
            if crop:
                page.obj.CropBox = [9, 9, width-9, height-9]
        buf = io.BytesIO()
        pdf.save(buf, encryption=pikepdf.Encryption(owner="owner", user="test") if locked else False)
        return dict(name="local-test.pdf", mimeType="application/pdf", buffer=buf.getvalue())


@pytest.fixture
def browser_page(tmp_path):
    pw = pytest.importorskip("playwright.sync_api")
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client, pw.sync_playwright() as runtime:
        errors = []
        browser = runtime.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.set_default_timeout(5500)
            page.on("pageerror", lambda err: errors.append(str(err)[:100]))

            def respond(route):
                req = route.request
                url = urlsplit(req.url)
                if url.path == "/api/events":
                    return route.fulfill(status=204)
                if url.netloc != "inkcap.test" or req.method != "GET" or "local-test" in req.url:
                    errors.append(req.method + " " + url.path[:60])
                    return route.abort()
                res = client.get(url.path + ("?" + url.query if url.query else ""))
                route.fulfill(body=res.content, content_type=res.headers["content-type"], status=res.status_code)

            page.context.route("**/*", respond)
            yield page
            assert not errors, errors[:3]
        finally:
            browser.close()


def test_bookvault_entry_and_samples(browser_page):
    p = browser_page
    for suffix in ("", "?lang=zh"):
        p.goto(BASE + "/" + suffix)
        p.locator('nav a[href="' + BV + suffix + '"]').first.click()
        assert p.get_attribute('link[rel=canonical]', 'href') == BASE + BV + suffix
        assert p.locator("#upload-panel").count() == 0
        p.click("#bv-demo")
        assert p.locator("#bv-rows tr").count() == 4
        assert "+154 / 0" in p.inner_text("#bv-rows")
        assert p.is_visible("#bv-split") and p.is_hidden("#bv-font")
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        p.click("#bv-cover")
        assert "-3 / 0" in p.inner_text("#bv-rows") and p.is_hidden("#bv-split")
        p.select_option("#bv-unit", "in")
        assert "-0.11811" in p.inner_text("#bv-rows")
        p.set_input_files("#bv-file", document((308, 216)))
        p.click("#bv-run")
        assert p.is_hidden("#bv-results") and not p.input_value("#bv-w")
        assert not p.is_checked("#bv-confirm")
        p.select_option("#bv-part", "other")
        assert p.is_hidden("#bv-controls")


def test_bookvault_real_files(browser_page):
    p = browser_page
    p.goto(BASE + BV)
    p.click("#bv-controls summary")
    p.set_input_files("#bv-ref", document((160, 222)))
    p.locator("#bv-ref-status").get_by_text("outer box").wait_for()
    assert p.input_value("#bv-w") == "160"
    p.set_input_files("#bv-file", document((154, 216), (308, 216), (216, 154)))
    p.click("#bv-run")
    assert "Confirm" in p.inner_text("#bv-message") and p.is_hidden("#bv-results")
    p.fill("#bv-w", "154")
    p.fill("#bv-h", "216")
    p.check("#bv-confirm")
    p.click("#bv-run")
    assert "Mixed" in p.inner_text("#bv-summary")
    assert "Possible spread" in p.inner_text("#bv-rows")
    assert "swapped" in p.inner_text("#bv-rows")
    p.set_input_files("#bv-file", document((154, 216), rotation=90, crop=True))
    p.click("#bv-run")
    assert "Rotation" in p.inner_text("#bv-rows") and "CropBox" in p.inner_text("#bv-rows")
    assert p.is_hidden("#bv-font")
    p.set_input_files("#bv-file", document((154, 216), scale=2))
    p.click("#bv-run")
    assert p.is_visible("#bv-font")
    p.set_input_files("#bv-file", document((154.1, 216)))
    p.click("#bv-run")
    assert p.is_visible("#bv-font")
    p.select_option("#bv-unit", "in")
    assert p.is_visible("#bv-font")
    p.select_option("#bv-unit", "mm")
    p.set_input_files("#bv-file", document((154.11, 216)))
    p.click("#bv-run")
    assert p.is_hidden("#bv-font") and "Size differs" in p.inner_text("#bv-rows")
    p.fill("#bv-w", "155")
    assert p.is_hidden("#bv-results") and not p.is_checked("#bv-confirm")
    p.select_option("#bv-part", "cover")
    p.set_input_files("#bv-ref", document((308, 216), crop=True))
    p.get_by_text("Template rotated").wait_for()
    assert not p.input_value("#bv-w")
    p.fill("#bv-w", "308")
    p.fill("#bv-h", "216")
    p.check("#bv-confirm")
    p.set_input_files("#bv-file", document((308, 216), (308, 216)))
    p.click("#bv-run")
    assert "one full cover" in p.inner_text("#bv-title") and p.is_hidden("#bv-font")
    p.set_input_files("#bv-file", document((308, 216), locked=True))
    p.get_by_text("Unlock the PDF").wait_for()
    assert p.is_hidden("#bv-results")
    p.set_input_files("#bv-file", dict(name="invalid.pdf", mimeType="application/pdf", buffer=b"xxx"))
    p.get_by_text("Choose a valid PDF").wait_for()
    p.set_input_files("#bv-file", dict(name="big.pdf", mimeType="application/pdf", buffer=b"x" * 1048577))
    assert "File limit" in p.inner_text("#bv-status")
    p.click("#bv-clear")
    assert not p.inner_text("#bv-status") and p.is_hidden("#bv-results")
    p.evaluate("() => {window.Worker = class {postMessage(){} terminate(){window.stopped=true}}}")
    p.set_input_files("#bv-file", document((308, 216)))
    assert p.is_disabled("#bv-run")
    p.click("#bv-clear")
    assert p.is_enabled("#bv-run") and p.evaluate("window.stopped")
    p.clock.install()
    p.set_input_files("#bv-file", document((308, 216)))
    p.clock.fast_forward(20001)
    assert "timed out" in p.inner_text("#bv-status") and p.is_enabled("#bv-run")


def test_kdp_gutter_entry_and_tiers(browser_page):
    p = browser_page
    p.goto(BASE + "/kdp-bleed-calculator")
    p.locator('a[href="' + KG + '"]').first.click()
    assert "Insufficient gutter" in p.inner_text("h1")
    assert "KDP Gutter Calculator for Canva" in p.title()
    assert p.locator("#gutter-chart tbody tr").count() == 5
    assert p.locator("#gutter-chart tbody tr").nth(3).locator("th,td").all_text_contents() == [
        "501–700", "0.75", "19.1"]
    assert not p.evaluate("document.documentElement.scrollWidth > innerWidth")
    p.fill("#kg-page", "1")
    for n, value, mm in [(24, .375, 9.6), (150, .375, 9.6), (151, .5, 12.7), (300, .5, 12.7),
                         (301, .625, 15.9), (500, .625, 15.9), (501, .75, 19.1), (700, .75, 19.1),
                         (701, .875, 22.3), (828, .875, 22.3)]:
        p.fill("#kg-count", str(n))
        assert f"Left gutter · Minimum {value} in" in p.inner_text("#kg-edge")
        p.select_option("#kg-unit", "mm")
        assert f"{mm} mm" in p.inner_text("#kg-edge")
        p.select_option("#kg-unit", "in")
    for value in ("23", "829", "150.5", ""):
        p.fill("#kg-count", value)
        assert not p.inner_text("#kg-edge")
    p.click("#kg-demo")
    assert "Right gutter" in p.inner_text("#kg-edge") and "6.35 mm" in p.inner_text("#kg-result")
    p.select_option("#kg-unit", "mm")
    assert p.input_value("#kg-gap") == "12.7" and "6.4 mm" in p.inner_text("#kg-result")
    p.fill("#kg-gap", "19.1")
    assert "meets" in p.inner_text("#kg-result")
    p.fill("#kg-gap", "-1")
    assert "non-negative" in p.inner_text("#kg-result")
    p.fill("#kg-page", "539")
    assert not p.inner_text("#kg-edge")
    p.click('#gutter-check a[href="#upload-panel"]')
    assert p.is_visible("#upload-panel") and p.url.endswith("#upload-panel")
    p.goto(BASE + KG + "?lang=zh")
    p.click("#kg-demo")
    assert "右侧装订" in p.inner_text("#kg-edge")
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
