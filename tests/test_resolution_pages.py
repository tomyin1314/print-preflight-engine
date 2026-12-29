"""Print resolution entry points. No live network or customer documents."""
from test_webapp_e2e import TestClient, _make_settings, create_app


def test_resolution_entries(tmp_path):
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client:
        links = client.get("/llms.txt").text
        for suffix in ("", "?lang=zh"):
            client.cookies.clear()
            home = client.get("/" + suffix).text
            for slug in ("canva-300-dpi-checker", "ingramspark-low-resolution-images"):
                assert "/" + slug in links
                assert f'href="/{slug}{suffix}"' in home
                page = client.get("/" + slug + suffix).raise_for_status().text
                assert page.count('id="pdf-input"') == 1
                assert 'data-check="dpi"' in page and "285" in page
                assert ('id="dpi-calc"' in page) == slug.startswith("canva")
                assert ('open data-ingram' in page) == slug.startswith("ingram")
                assert "FAQPage" in page and 'rel="canonical"' in page
                assert ("<html lang=\"zh" if suffix else "<html lang=\"en") in page
            icc = client.get("/fix-ingramspark-icc-profile-rejected" + suffix).text
            assert "File Contains Curves" in icc and "Canva" in icc
            assert 'id="icc-comparison"' in icc and "230.6%" in icc
