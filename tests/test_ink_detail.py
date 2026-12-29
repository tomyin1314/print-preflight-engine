"""Browser tests for the local-only text and hairline inspector."""
import io
from urllib.parse import urlsplit

import pikepdf
import pytest
from fastapi.testclient import TestClient

from test_webapp_e2e import _make_settings, create_app

PATH = "/ingramspark-black-text-checker"


def test_versioned_reader_cache_and_compression(tmp_path):
    from pathlib import Path
    import hashlib

    reader = "/static/mupdf-1.28.6/mupdf-wasm.wasm"
    local = Path(__file__).resolve().parents[1] / "app" / reader.lstrip("/")
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client:
        response = client.head(reader, headers={"Accept-Encoding": "gzip, br, zstd"})
        assert response.status_code == 200
        assert response.headers["content-encoding"] == "br"
        assert response.headers["content-type"] == "application/wasm"
        assert response.headers["vary"] == "Accept-Encoding"
        assert "immutable" in response.headers["cache-control"]
        assert int(response.headers["content-length"]) < local.stat().st_size / 2
        for encoding in ("identity", "gzip, br;q=0", "br;q=invalid"):
            response = client.head(reader, headers={"Accept-Encoding": encoding})
            assert "content-encoding" not in response.headers
            assert int(response.headers["content-length"]) == local.stat().st_size
        brotli = pytest.importorskip("brotli")
        data = brotli.decompress(local.with_suffix(".wasm.br").read_bytes())
        assert hashlib.sha256(data).digest() == hashlib.sha256(local.read_bytes()).digest()


def sample(*contents, password=False, rotate=0, alpha=None):
    with pikepdf.Pdf.new() as doc:
        for content in contents:
            page = doc.add_blank_page(page_size=(400, 480))
            page.obj.Rotate = rotate
            page.obj.Resources = pikepdf.Dictionary(
                Font=pikepdf.Dictionary(F=pikepdf.Dictionary(
                    Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1, BaseFont=pikepdf.Name.Helvetica,
                ))
            )
            if alpha is not None:
                page.obj.Resources.ExtGState = pikepdf.Dictionary(
                    A=pikepdf.Dictionary(Type=pikepdf.Name.ExtGState, ca=alpha)
                )
            page.obj.Contents = doc.make_stream(content.encode("ascii"))
        stream = io.BytesIO()
        encryption = pikepdf.Encryption(owner="owner", user="read") if password else False
        doc.save(stream, encryption=encryption)
        return dict(name="local-test.pdf", mimeType="application/pdf", buffer=stream.getvalue())


@pytest.fixture
def browser_page(tmp_path):
    pw = pytest.importorskip("playwright.sync_api")
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client, pw.sync_playwright() as runtime:
        for suffix in ("", "?lang=zh"):
            for parent in ("/", "/ingramspark-cover-size-checker", "/ingramspark-pdf-rejection-checker"):
                assert f'href="{PATH}{suffix}"' in client.get(parent + suffix).text
        assert PATH in client.get("/sitemap.xml").text and PATH in client.get("/llms.txt").text
        client.cookies.clear()
        browser = runtime.chromium.launch()
        errors = []
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.set_default_timeout(9000)
            page.on("pageerror", lambda err: errors.append(str(err)[:120]))

            def respond(route):
                req = route.request
                url = urlsplit(req.url)
                if url.netloc != "inkcap.test" or req.method != "GET" or "local-test" in req.url or url.path.startswith("/api/"):
                    errors.append(req.method + " " + url.path[:60])
                    return route.abort()
                # Playwright supplies the decoded body to Chromium in this fixture.
                res = client.get(url.path + ("?" + url.query if url.query else ""), headers={"Accept-Encoding": "identity"})
                route.fulfill(body=res.content, content_type=res.headers["content-type"], status=res.status_code)

            page.context.route("**/*", respond)
            page.goto("https://inkcap.test" + PATH)
            yield page
            assert not errors
        finally:
            browser.close()


def check(page, document):
    page.set_input_files("#id-file", document)
    page.locator("#id-paper:visible, #id-message[data-error=true]").first.wait_for()
    assert page.is_visible("#id-paper"), page.inner_text("#id-message")


def test_local_k_proof(browser_page):
    p = browser_page
    p.click("#id-demo")
    p.locator("#id-paper").wait_for()
    assert p.locator("#id-list input").count() == 1, p.inner_text("#id-list")
    p.check("#id-list input")
    p.click("#id-apply")
    p.locator("#id-apply:enabled").wait_for()
    assert p.is_visible("#id-compare"), p.inner_text("#id-feedback")
    assert "0% / 0% / 0% / 100%" in p.inner_text("#id-pairs")
    assert "Text ink 240%" in p.inner_text("#id-pairs")
    assert "Text ink 100%" in p.inner_text("#id-pairs")
    assert p.locator("#id-pairs canvas").evaluate_all(
        "nodes=>nodes.length===2 && nodes[0].toDataURL()!==nodes[1].toDataURL()"
    )
    p.uncheck("#id-list input")
    assert p.is_hidden("#id-compare") and p.is_disabled("#id-apply")


def test_two_locations_and_page_changes(browser_page):
    p = browser_page
    content = (
        "q .6 .4 .4 1 k BT /F 14 Tf 35 330 Td (Body) Tj ET 160 325 40 20 re f Q "
        "BT /F 18 Tf 35 265 Td .4 .2 .2 1 k [(Text) 10 (Block)] TJ ET"
    )
    check(p, sample(content, content))
    boxes = p.locator("#id-list input")
    assert boxes.count() == 4
    boxes.nth(0).check()
    boxes.nth(1).check()
    p.click("#id-apply")
    p.locator("#id-apply:enabled").wait_for()
    assert p.locator(".id-pair").count() == 2, p.inner_text("#id-feedback")
    boxes.nth(2).check()
    p.locator("#id-apply:enabled").wait_for()
    assert p.is_hidden("#id-compare")
    assert p.inner_text("#id-page-count") == "Page 2 · 1 selected"
    p.click("#id-apply")
    p.locator("#id-apply:enabled").wait_for()
    assert p.locator(".id-pair").count() == 1
    p.click("#id-uncheck")
    assert p.locator("#id-list input:checked").count() == 2
    assert p.is_hidden("#id-compare")
    p.click('[data-filter="type"]')
    p.locator("#id-apply:enabled").wait_for()
    p.click("#id-apply")
    p.click("#id-clear")
    assert p.is_hidden("#id-compare") and p.locator(".id-pair").count() == 0


def test_unsupported_paints_stay_read_only(browser_page):
    p = browser_page
    paint = "BT /F 12 Tf 14 310 Td .6 .4 .4 1 k (Body) Tj ET"
    check(p, sample("/A gs " + paint, "q 0 0 390 460 re W n " + paint + " Q",
                    "BT /F 12 Tf 30 280 Td 0 0 0 rg (RGB) Tj ET", alpha=0.6))
    assert p.locator('[data-kind="opacity"]').count() == 1
    assert p.locator('[data-kind="rich"]').count() == 1
    assert p.locator("#id-list input").count() == 0 and p.is_hidden("#id-selection")


def test_preview_replacement_and_rotation(browser_page):
    p = browser_page
    check(p, sample("BT /F 24 Tf 45 150 Td .6 .4 .4 1 k (Rich) Tj ET", rotate=90))
    p.check("#id-list input")
    p.click("#id-apply")
    p.locator("#id-apply:enabled").wait_for()
    assert p.is_visible("#id-compare")
    p.set_input_files("#id-file", sample("", password=True))
    p.locator("#id-message[data-error=true]").wait_for()
    assert p.is_hidden("#id-compare") and p.locator("#id-list input").count() == 0


def test_ambiguous_and_saturated_fills_are_review_only(browser_page):
    p = browser_page
    check(p, sample(
        "BT /F 12 Tf 35 400 Td .6 .4 .4 1 k (Body) Tj /F 30 Tf 0 -55 Td (Title) Tj ET",
        "BT /F 14 Tf 35 400 Td 1 .05 .05 1 k (Dark blue) Tj ET",
    ))
    assert p.locator('[data-kind="rich"]').count() == 2
    assert p.locator("#id-list input").count() == 0


def test_sample_filters_and_reset(browser_page):
    p = browser_page
    p.click("#id-demo")
    p.locator("#id-paper:visible, #id-message[data-error=true]").first.wait_for()
    assert p.is_visible("#id-paper"), p.inner_text("#id-message")
    assert p.inner_text("#id-title") == "3 to review", p.inner_text("#id-list")
    assert "CMYK 60% / 40% / 40% / 100%" in p.inner_text("#id-list")
    assert p.locator('[data-kind="rgb"]').count() == 1
    p.click('[data-filter="line"]')
    assert "0.08 pt" in p.inner_text("#id-list")
    assert 84 < float(p.locator("#id-mark").evaluate("m => parseFloat(m.style.top)")) < 89
    assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    p.click("#id-clear")
    assert p.is_hidden("#id-results") and p.locator("#id-list button").count() == 0


def test_color_sizes_and_page_navigation(browser_page):
    p = browser_page
    check(p, sample(
        "BT /F 24 Tf 40 370 Td 0 0 0 1 k (pure) Tj 0 -50 Td 0 g (gray black) Tj "
        "0 -50 Td 0 0 0 rg (rgb) Tj 0 -50 Td 0.5 g (tint) Tj "
        "0 -50 Td 1 0 0 rg (red) Tj /F 25 Tf 0 -50 Td 0 0 0 rg (big) Tj ET",
        "q .5 0 0 .5 0 0 cm BT /F 40 Tf 60 400 Td .4 .2 .3 1 k (mix) Tj ET Q",
    ))
    assert p.inner_text("#id-title") == "4 to review", p.inner_text("#id-list")
    assert "Pure K" in p.inner_text("#id-notes") and "DeviceGray" in p.inner_text("#id-notes")
    for kind in ("rgb", "gray", "design", "rich"):
        assert p.locator(f'[data-kind="{kind}"]').count() == 1
    p.click('[data-kind="rich"]')
    p.locator("#id-paper").wait_for()
    assert "Page 2" in p.inner_text("#id-page") and "20 pt" in p.inner_text('[data-kind="rich"]')
    p.click('[data-filter="manual"]')
    assert p.locator("#id-list button").count() == 1 and "Page 1" in p.inner_text("#id-page")


def test_design_colors_and_transparency_are_separate(browser_page):
    p = browser_page
    check(p, sample(
        "BT /F 15 Tf 45 380 Td 1 g (white) Tj 0 -40 Td 1 0 0 .8 k (blue) Tj "
        "0 -40 Td /A gs 0 0 0 1 k (translucent) Tj ET", alpha=0.4,
    ))
    assert p.locator('[data-filter="type"]').count() == 0
    assert "Manual 3" in p.inner_text("#id-filters")
    for kind in ("white", "design", "opacity"):
        assert p.locator(f'[data-kind="{kind}"]').count() == 1


def test_long_document_caps_locations_and_resets(browser_page):
    p = browser_page
    check(p, sample(*(["0 G .05 w 10 10 m 110 10 l S 10 20 m 110 20 l S 10 30 m 110 30 l S"] * 205)))
    assert p.inner_text("#id-title") == "615 to review"
    assert p.locator("#id-list button").count() == 600
    assert "first 600" in p.inner_text("#id-notes")
    check(p, sample("BT /F 12 Tf 10 200 Td 0 0 0 1 k (pure) Tj ET"))
    assert p.locator("#id-list button").count() == 0


def test_scaled_strokes_and_empty_page(browser_page):
    p = browser_page
    check(p, sample(
        "0 G 0 w 10 20 m 300 20 l S .125 w 10 70 m 300 70 l S "
        "q 2 0 0 .5 0 0 cm .2 w 10 40 m 160 40 l S 10 10 m 10 340 l S Q",
        rotate=90,
    ))
    assert p.locator('[data-kind="line"]').count() == 2, p.inner_text("#id-list")
    assert "0.1 pt" in p.inner_text("#id-list") and "hairline" in p.inner_text("#id-list")
    assert "No eligible text" in p.inner_text("#id-notes")
    check(p, sample("0 0 0 1 k 20 40 300 0.05 re f"))
    assert p.is_hidden("#id-mark") and p.inner_text("#id-title") == "No matching flags"


def test_failed_replacement_clears_previous_results(browser_page):
    p = browser_page
    check(p, sample("0 G 0 w 100 100 m 200 200 l S"))
    for doc, reason in [(sample("", password=True), "Unlock"), (sample(*([""] * 301)), "300 pages"),
                        (dict(name="broken.pdf", mimeType="application/pdf", buffer=b"not pdf"), "Could not")]:
        p.set_input_files("#id-file", doc)
        p.locator("#id-message[data-error=true]").wait_for()
        assert reason in p.inner_text("#id-message") and p.is_hidden("#id-results")
    p.click("#id-demo")
    p.click("#id-clear")
    assert p.is_visible("#id-start") and p.is_hidden("#id-results")
