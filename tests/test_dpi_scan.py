"""Integration tests for the separate long-book scan and the optional layout referral."""
import asyncio
from pathlib import Path

import pymupdf as fitz
from fastapi.testclient import TestClient

from app.main import create_app
from test_webapp_e2e import _make_settings


def _pdf(count):
    with fitz.open() as doc:
        pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 600, 300), False)
        pix.clear_with(30)
        ref = 0
        for i in range(1, count + 1):
            page = doc.new_page(width=432, height=648)
            if i % 10:
                continue
            ref = page.insert_image(fitz.Rect(32, 30, 248, 138), pixmap=pix, xref=ref)
            if i == 10:
                page.insert_image(fitz.Rect(32, 150, 320, 294), xref=ref)
                page.insert_image(fitz.Rect(32, 310, 104, 454), xref=ref, rotate=90)
        return doc.tobytes()


def _scan(client, pdf):
    return client.post("/api/dpi", content=pdf, headers={"Content-Type": "application/pdf"})


def test_long_scan_and_preflight_limits(tmp_path):
    app = create_app(settings=_make_settings(tmp_path, max_pages=120))
    with TestClient(app) as client:
        pdf = _pdf(500)
        result = _scan(client, pdf)
        assert result.status_code == 200
        assert result.headers["cache-control"] == "no-store"
        data = result.json()
        assert (data["pages"], data["checked"], len(data["issues"])) == (500, 52, 51)
        assert data["issues"][1][6] == 150
        assert data["issues"][-1] == [500, 1, 600, 300, 3, 1.5, 200, 900, 450]
        assert "job_id" not in data
        assert _scan(client, _pdf(501)).status_code == 400
        assert _scan(client, b"broken").status_code == 400
        assert _scan(client, b"").status_code == 400
        assert client.post("/api/dpi", content=pdf).status_code == 415
        full = client.post("/api/inspect", files={"file": ("book.pdf", pdf, "application/pdf")})
        assert full.status_code == 400 and "120-page" in full.text


def test_dpi_size_and_rate_limits(tmp_path):
    app = create_app(settings=_make_settings(tmp_path, max_upload_bytes=4096, rate_limit_per_hour=1))
    with TestClient(app) as client:
        assert _scan(client, b"x" * 4097).status_code == 413
        assert _scan(client, _pdf(1)).json()["issues"] == []
        assert _scan(client, _pdf(1)).status_code == 429


def test_disconnect_releases_slot(tmp_path, monkeypatch):
    service = create_app(settings=_make_settings(tmp_path, max_concurrent_jobs=1)).state.service
    stopped = []

    async def slow_worker(*args):
        try:
            await asyncio.sleep(60)
        finally:
            stopped.append(True)

    async def disconnected():
        return True

    monkeypatch.setattr(service, "_run_worker", slow_worker)
    try:
        asyncio.run(service.dpi_only(Path(tmp_path) / "input.pdf", disconnected))
    except asyncio.TimeoutError:
        pass
    assert stopped and not service._semaphore.locked()


def test_dpi_and_layout_links_are_scoped(tmp_path):
    app = create_app(settings=_make_settings(tmp_path))
    with TestClient(app) as client:
        for lang in ("en", "zh"):
            dpi = client.get("/pdf-dpi-checker?lang=" + lang).text
            assert dpi.count('id="dpi-scan"') == 1 and "500" in dpi and "ds-csv" in dpi
            assert "cleanpagepress" not in dpi
            page = client.get("/canva-kdp-alternating-bleed-zero-gutter?lang=" + lang).text
            assert page.count('id="kdp-layout-help"') == 1 and "cleanpagepress.com/" in page
            assert 'id="dpi-scan"' not in page
