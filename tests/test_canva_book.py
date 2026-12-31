"""Canva book export checks with local synthetic geometry."""
from test_book_size import BASE, browser_page, document  # noqa: F401

PAGE = "/canva-to-ingramspark-pdf-checker"
PARENTS = ("/canva-to-pdf-x-1a-2001", "/flatten-pdf-transparency-keep-text",
           "/remove-crop-marks-from-pdf", "/kdp-bleed-calculator", "/pdf-cmyk-checker")


def test_canva_book_discovery(browser_page):
    p = browser_page
    for suffix in ("", "?lang=zh"):
        for path in PARENTS:
            p.goto(BASE + path + suffix)
            assert p.locator('#canva-export-note a[href="' + PAGE + suffix + '"]').count() == 1
        p.locator('#canva-export-note a').first.click()
        assert p.get_attribute("link[rel=canonical]", "href") == BASE + PAGE + suffix
        assert p.locator("h1").count() == 1
        assert p.locator("#try-sample").count() == 1
        assert not p.evaluate("document.documentElement.scrollWidth > innerWidth")


def test_canva_color_decisions_and_related_checks(browser_page):
    p = browser_page
    target = "/canva-pdf-to-cmyk"
    for suffix in ("", "?lang=zh"):
        p.goto(BASE + "/flatten-pdf-transparency-keep-text" + suffix)
        p.click(f'a[href="/canva-300-dpi-checker{suffix}#dpi-calc"]')
        assert p.is_visible("#dpi-calc")
        for path in ("/canva-to-pdf-x-1a-2001", "/pdf-cmyk-checker", "/remove-crop-marks-from-pdf"):
            p.goto(BASE + path + suffix)
            assert p.locator(f'a[href="{target}{suffix}"]').count() == 1
        assert p.locator("#crop-example svg").count() == 3
        assert "96 × 56 mm" in p.inner_text("#crop-example")
        p.goto(BASE + "/fix-ingramspark-icc-profile-rejected" + suffix)
        p.click("#icc-comparison summary")
        assert p.is_visible('#icc-comparison a[href="#preflight-tool"]')
        p.click(f'#icc-comparison a[href="{target}{suffix}"]')
        assert p.get_attribute("link[rel=canonical]", "href") == BASE + target + suffix
        assert p.locator('h1').count() == 1
        assert p.get_attribute("#preflight-tool", "data-tool") == "cmyk"
        assert ("免费检查" if suffix else "Check my Canva PDF free") in p.inner_text("#upload-title")
        p.click('a[href="#printer-brief"]')
        choices = p.locator("#printer-brief summary")
        assert choices.count() == 3
        for i in (1, 2, 0):
            choices.nth(i).click()
            assert p.locator("#printer-brief details p").nth(i).is_visible()
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        p.click('#printer-brief a[href="#preflight-tool"]')
        assert p.url.endswith("#preflight-tool")


def test_canva_book_local_targets(browser_page):
    p = browser_page
    p.goto(BASE + PAGE)
    for n, dims in ((1, (317.5, 234.95)), (2, (155.575, 234.95))):
        p.set_input_files("#pdf-input", document(*([dims] * n)))
        p.locator("#cb-part").wait_for()
        assert p.input_value("#cb-part") == ("cover" if n == 1 else "interior")
        assert p.input_value("#cb-width") == ""
        p.fill("#cb-width", "12.5" if n == 1 else "6")
        p.fill("#cb-height", "9.25" if n == 1 else "9")
        if n == 2:
            assert "differs" in p.inner_text("#cb-result")
            p.check("#cb-bleed")
        assert "matches" in p.inner_text("#cb-result")
        p.fill("#cb-width", "0")
        assert "matches" not in p.inner_text("#cb-result")
        p.select_option("#cb-part", "interior" if n == 1 else "cover")
        assert p.input_value("#cb-width") == ""
        if n == 2:
            assert p.is_hidden("#local-offer")
            p.select_option("#cb-part", "interior")
            assert p.is_visible("#local-offer")
        p.click("#local-close")
        p.wait_for_function("document.querySelector('#local-check').onclose === null")
    p.set_input_files("#pdf-input", document((152.4, 228.6), (210, 297)))
    p.locator("#cb-part").wait_for()
    p.fill("#cb-width", "6")
    p.fill("#cb-height", "9")
    assert "matches" not in p.inner_text("#cb-result")
    assert "Review" in p.inner_text("#cb-result")
    p.click("#local-close")
    p.wait_for_function("document.querySelector('#local-check').onclose === null")
    p.set_input_files("#pdf-input", document((152.4, 228.6), rotation=90, crop=True))
    p.locator("#cb-part").wait_for()
    p.fill("#cb-width", "6")
    p.fill("#cb-height", "9")
    assert "Review" in p.inner_text("#cb-result")
    p.click("#local-close")
    p.wait_for_function("document.querySelector('#local-check').onclose === null")
    p.set_input_files("#pdf-input", document((155, 234), locked=True))
    p.locator("#local-result .local-warning").wait_for()
    assert p.is_hidden("#cb-part") and p.is_hidden("#local-offer")
    p.click("#local-close")
