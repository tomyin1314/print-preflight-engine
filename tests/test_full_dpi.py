"""Full preflight and conversion warnings use the same placements as the DPI checker."""
from fastapi.testclient import TestClient

import preflight_engine as pe
from app.main import create_app
from test_dpi_scan import _pdf
from test_webapp_e2e import _make_settings


def test_full_dpi_placements(tmp_path):
    pdf = _pdf(120)
    path = tmp_path / "placements.pdf"
    path.write_bytes(pdf)
    expected = pe._collect_low_dpi_issues(path)
    assert len(expected) == 13
    assert expected[0]["xref"] == expected[1]["xref"]
    assert [(i["image_index"], i["effective_dpi"], i["severity"]) for i in expected[:2]] == [
        (1, 200, "warning"), (2, 150, "critical")]
    assert expected[1]["target_width_px"] == 1200
    assert expected[-1]["page"] == 120
    with TestClient(create_app(settings=_make_settings(tmp_path, max_pages=120))) as client:
        response = client.post("/api/inspect", files={"file": ("book.pdf", pdf, "application/pdf")})
        assert response.status_code == 200, response.text[:250]
        pre = response.json()["pre_inspect"]
        assert pre["low_dpi_count"] == len(expected)
        assert pre["low_dpi_images"] == expected


def test_dpi_threshold_and_tiny_images():
    def metrics(x, y):
        return pe.placed_image_metrics(dict(width=x, height=y, transform=(0, 144, -72, 0, 0, 0)))

    assert metrics(570, 285)[-1] == 285
    assert metrics(600, 300)[-1] == 300
    assert metrics(16, 300) is None
