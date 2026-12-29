"""End-to-end tests for InkCap AppSumo Lifetime Pass (Tier 1 $39 15/mo, Tier 2 $69 50/mo)."""
from __future__ import annotations

import datetime as dt
import io
import sys
from pathlib import Path

import pikepdf
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


def _make_pdf_bytes(pages: int = 2) -> bytes:
    pdf = pikepdf.Pdf.new()
    for _ in range(pages):
        pdf.add_blank_page(page_size=(432, 648))
    buf = io.BytesIO()
    pdf.save(buf)
    return buf.getvalue()


def _fake_inspect_fail(pdf_path: Path, **_kw):
    return {
        "file": str(pdf_path),
        "file_size_kb": round(pdf_path.stat().st_size / 1024, 1),
        "page_count": 2,
        "pdf_version": "1.7",
        "creator": "Canva",
        "producer": "Canva",
        "has_canva_metadata": True,
        "pdfx_version": None,
        "pdfx_conformance": None,
        "has_pdfx_output_intent": False,
        "output_intent_identifier": None,
        "trapped": None,
        "first_page_mediabox_in": [6.0, 9.0],
        "first_page_trimbox_in": None,
        "first_page_bleedbox_in": None,
        "pages_missing_trimbox": 2,
        "pages_missing_bleedbox": 2,
        "object_icc_count": 4,
        "device_rgb_object_count": 3,
        "transparency_issue_count": 2,
        "transparency_samples": ["p1:/ExtGState ca=0.5"],
        "unembedded_fonts": ["Helvetica"],
        "unembedded_nonstandard_fonts": [],
        "total_fonts_seen": 2,
        "low_dpi_images": [],
        "searchable_word_count": 120,
        "max_tac_pct": 312.5,
        "p999_tac_pct": 300.0,
        "pct_pixels_over_240": 5.0,
        "tac_method": "mock",
        "errors": ["Max Total Ink Coverage is 312.5% (exceeds 240% IngramSpark limit)."],
        "warnings": [],
        "passed_strict_ingramspark": False,
    }


def _fake_inspect_pass(pdf_path: Path, **_kw):
    base = _fake_inspect_fail(pdf_path)
    base.update({
        "pdf_version": "1.3",
        "has_canva_metadata": False,
        "pdfx_version": "PDF/X-1:2001",
        "has_pdfx_output_intent": True,
        "output_intent_identifier": "CGATS21_CRPC1",
        "pages_missing_trimbox": 0,
        "pages_missing_bleedbox": 0,
        "object_icc_count": 0,
        "device_rgb_object_count": 0,
        "transparency_issue_count": 0,
        "unembedded_fonts": [],
        "max_tac_pct": 236.4,
        "pct_pixels_over_240": 0.0,
        "errors": [],
        "passed_strict_ingramspark": True,
    })
    return base


def _make_settings(tmp_path: Path, *, admin_token: str = "adm_secret_test_token") -> Settings:
    data_dir = tmp_path / "data"
    return Settings(
        brand_name="InkCap",
        public_base_url="https://inkcappdf.com",
        data_dir=data_dir,
        db_path=data_dir / "inkcap.sqlite3",
        agpl_source_url="https://github.com/tomyin1314/print-preflight-engine",
        support_email="support@inkcappdf.com",
        price_usd_display="$9",
        max_upload_bytes=50 * 1024 * 1024,
        max_pages=120,
        max_page_dim_in=24.0,
        max_page_area_sq_in=320.0,
        max_concurrent_jobs=1,
        inspect_timeout_sec=30,
        fix_timeout_sec=30,
        rate_limit_per_hour=50,
        file_ttl_hours=24,
        client_ip_header="",
        ip_hash_salt="unit-test-salt-1234567890",
        creem_api_key="",
        creem_product_id="",
        creem_webhook_secret="",
        creem_api_base="https://test-api.creem.io",
        admin_metrics_token=admin_token,
        gs_bin=None,
    )


def _build_client(tmp_path: Path, *, fix_passes: bool = True, inspect_override=None):
    calls = {"inspect": 0}

    def inspect_fn(pdf_path: Path, **kw):
        calls["inspect"] += 1
        if inspect_override is not None:
            return inspect_override(pdf_path, **kw)
        if pdf_path.name == "output.pdf":
            return _fake_inspect_pass(pdf_path, **kw) if fix_passes else _fake_inspect_fail(pdf_path, **kw)
        return _fake_inspect_fail(pdf_path, **kw)

    def fix_fn(*, input_pdf: Path, output_pdf: Path, **_kw):
        output_pdf.write_bytes(input_pdf.read_bytes())
        return {"substituted_nonstandard_fonts": [], "source_low_dpi_warnings": []}

    app = create_app(settings=_make_settings(tmp_path), inspect_fn=inspect_fn, fix_fn=fix_fn)
    return app, TestClient(app)


def _upload_job(client: TestClient) -> tuple[str, str]:
    resp = client.post(
        "/api/inspect",
        files={"file": ("book_cover.pdf", _make_pdf_bytes(), "application/pdf")},
        data={"preset": "ingramspark_cover"},
    )
    assert resp.status_code == 200, resp.text
    payload = resp.json()
    return payload["job_id"], payload["token"]


def _existing(app, code: str, email: str) -> None:
    """Simulate an activation made before the offer closed in the test database."""
    with app.state.db.connect() as conn:
        assert conn.execute(
            "UPDATE licenses SET status='active', email=?, redeemed_at=updated_at WHERE code=? AND status='unused'",
            (email.lower(), code),
        ).rowcount == 1


def test_pricing_and_redeem_pages_render_bilingual_and_sitemap(tmp_path: Path):
    _app, client = _build_client(tmp_path)

    for suffix in ("", "?lang=zh"):
        pricing = client.get("/pricing" + suffix)
        assert pricing.status_code == 200
        assert "$0" in pricing.text and "$9" in pricing.text
        assert pricing.text.count('href="/' + suffix + '#preflight-tool"') >= 2
        for page in (pricing, client.get("/" + suffix), client.get("/terms" + suffix)):
            assert page.status_code == 200
            for retired in ("appsumo", "$49", "/redeem", "终身", "叠码", "lifetime plans"):
                assert retired not in page.text.lower()
        restore = client.get("/redeem" + suffix)
        assert ("新码激活已关闭" if suffix else "New activations are closed") in restore.text
        assert "appsumo" not in restore.text.lower()

    rd = client.get("/redeem?code=icas-abcd-efgh-2345")
    assert rd.status_code == 200
    assert rd.headers.get("x-robots-tag") == "noindex, nofollow"
    assert rd.headers.get("cache-control") == "no-store"
    assert 'value="ICAS-ABCD-EFGH-2345"' in rd.text

    sm = client.get("/sitemap.xml").text
    assert "https://inkcappdf.com/pricing</loc>" in sm
    assert "/redeem</loc>" not in sm


def test_appsumo_seed_redeem_unlock_and_download_flow(tmp_path: Path):
    app, client = _build_client(tmp_path, fix_passes=True)
    adm = {"Authorization": "Bearer adm_secret_test_token"}

    # 1. Admin generates Tier 1 (15/mo) and Tier 2 (50/mo) codes
    seed_t1 = client.post(
        "/api/admin/licenses/seed",
        headers=adm,
        json={"generate_tier": "appsumo_tier1", "generate_count": 2, "source": "appsumo"},
    )
    assert seed_t1.status_code == 200, seed_t1.text
    t1_codes = seed_t1.json()["generated_codes"]
    assert len(t1_codes) == 2 and t1_codes[0].startswith("ICAS1-")

    seed_t2 = client.post(
        "/api/admin/licenses/seed",
        headers=adm,
        json={"generate_tier": "appsumo_tier2", "generate_count": 1, "source": "appsumo"},
    )
    assert seed_t2.status_code == 200
    t2_code = seed_t2.json()["generated_codes"][0]
    assert t2_code.startswith("ICAS2-")

    # 2. Unused code cannot unlock before redemption
    job_id, tok = _upload_job(client)
    unredeemed = client.post(
        f"/api/jobs/{job_id}/unlock-with-license?token={tok}",
        json={
            "license_code": t1_codes[0],
            "preset": "ingramspark_cover",
            "platform": "ingram",
            "confirmed": True,
        },
    )
    assert unredeemed.status_code == 409

    # Closed even for a valid, unused code. No email binding is created.
    for code in (t1_codes[0], t2_code):
        denied = client.post("/api/licenses/redeem", json={"code": code, "email": "author@example.com"})
        assert denied.status_code == 410
        assert app.state.db.get_license_summary(code)["status"] == "unused"

    _existing(app, t1_codes[0], "author@example.com")
    red = client.post(
        "/api/licenses/redeem",
        json={"code": t1_codes[0].lower(), "email": "Author@Example.com"},
    )
    assert red.status_code == 200, red.text
    lic = red.json()["license"]
    assert red.json()["outcome"] == "already_active"
    assert lic["status"] == "active"
    assert lic["monthly_limit"] == 15
    assert lic["remaining_this_month"] == 15
    assert lic["email_masked"] == "a***r@example.com"

    # 4. Same email can re-activate on another device; different email is rejected
    red_same = client.post(
        "/api/licenses/redeem",
        json={"code": t1_codes[0], "email": "author@example.com"},
    )
    assert red_same.status_code == 200
    assert red_same.json()["outcome"] == "already_active"

    red_other = client.post(
        "/api/licenses/redeem",
        json={"code": t1_codes[0], "email": "intruder@example.com"},
    )
    assert red_other.status_code == 409

    # 5. Unlock requires confirmed=True just like Creem checkout
    unconfirmed = client.post(
        f"/api/jobs/{job_id}/unlock-with-license?token={tok}",
        json={
            "license_code": t1_codes[0],
            "preset": "ingramspark_cover",
            "platform": "ingram",
            "confirmed": False,
        },
    )
    assert unconfirmed.status_code == 422

    # 6. Confirmed unlock deducts 1 credit, runs fix_pdf, and produces downloadable PDF
    unlocked = client.post(
        f"/api/jobs/{job_id}/unlock-with-license?token={tok}",
        json={
            "license_code": t1_codes[0],
            "preset": "ingramspark_cover",
            "platform": "ingram",
            "confirmed": True,
        },
    )
    assert unlocked.status_code == 200, unlocked.text
    assert unlocked.json()["license"]["used_this_month"] == 1
    assert unlocked.json()["license"]["remaining_this_month"] == 14

    status_resp = client.get(f"/api/jobs/{job_id}?token={tok}")
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "ready"
    dl = client.get(status_resp.json()["download_url"])
    assert dl.status_code == 200
    assert dl.content.startswith(b"%PDF-")

    # 7. Admin stats reflect Tier 1 active + 1 charged usage and Tier 2 unused
    stats = client.get("/api/admin/licenses/stats", headers=adm)
    assert stats.status_code == 200
    assert stats.json()["licenses_by_tier"]["appsumo_tier1"]["active"] == 1
    assert stats.json()["licenses_by_tier"]["appsumo_tier2"]["unused"] == 1
    assert stats.json()["usage_this_month"]["charged"] == 1


def test_failed_quality_gate_auto_refunds_monthly_credit(tmp_path: Path):
    _app, client = _build_client(tmp_path, fix_passes=False)
    adm = {"Authorization": "Bearer adm_secret_test_token"}
    client.post(
        "/api/admin/licenses/seed",
        headers=adm,
        json={"codes": [{"code": "ICAS1-FAIL-TEST-9999", "tier": "appsumo_tier1"}]},
    )
    _existing(_app, "ICAS1-FAIL-TEST-9999", "writer@example.com")
    assert client.post(
        "/api/licenses/redeem",
        json={"code": "ICAS1-FAIL-TEST-9999", "email": "writer@example.com"},
    ).status_code == 200

    job_id, tok = _upload_job(client)
    unlock = client.post(
        f"/api/jobs/{job_id}/unlock-with-license?token={tok}",
        json={
            "license_code": "ICAS1-FAIL-TEST-9999",
            "preset": "ingramspark_cover",
            "platform": "ingram",
            "confirmed": True,
        },
    )
    assert unlock.status_code == 200

    # Background task failed strict post-check -> job failed AND credit refunded back to 15/15
    job_view = client.get(f"/api/jobs/{job_id}?token={tok}").json()
    assert job_view["status"] == "failed"

    st = client.get("/api/licenses/status?code=ICAS1-FAIL-TEST-9999").json()["license"]
    assert st["used_this_month"] == 0
    assert st["remaining_this_month"] == 15


def test_monthly_quota_enforced_resets_next_month_and_revoke_blocks(tmp_path: Path):
    app, client = _build_client(tmp_path, fix_passes=True)
    adm = {"Authorization": "Bearer adm_secret_test_token"}

    # Seed custom 2/month limit code to test exact boundary quickly
    client.post(
        "/api/admin/licenses/seed",
        headers=adm,
        json={"codes": [{"code": "ICAS1-QUOT-TEST-2222", "tier": "appsumo_tier1", "monthly_limit": 2}]},
    )
    _existing(app, "ICAS1-QUOT-TEST-2222", "quota@example.com")
    assert client.post(
        "/api/licenses/redeem",
        json={"code": "ICAS1-QUOT-TEST-2222", "email": "quota@example.com"},
    ).status_code == 200

    for _ in range(2):
        jid, tok = _upload_job(client)
        r = client.post(
            f"/api/jobs/{jid}/unlock-with-license?token={tok}",
            json={
                "license_code": "ICAS1-QUOT-TEST-2222",
                "preset": "ingramspark_cover",
                "platform": "ingram",
                "confirmed": True,
            },
        )
        assert r.status_code == 200

    # 3rd fix in same month blocked with HTTP 429
    jid3, tok3 = _upload_job(client)
    blocked = client.post(
        f"/api/jobs/{jid3}/unlock-with-license?token={tok3}",
        json={
            "license_code": "ICAS1-QUOT-TEST-2222",
            "preset": "ingramspark_cover",
            "platform": "ingram",
            "confirmed": True,
        },
    )
    assert blocked.status_code == 429
    assert "Monthly license quota reached" in blocked.json()["detail"]

    # Next UTC month resets balance back to full 2/2
    next_month = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=35)
    summary_next = app.state.db.get_license_summary("ICAS1-QUOT-TEST-2222", now=next_month)
    assert summary_next["used_this_month"] == 0
    assert summary_next["remaining_this_month"] == 2

    # Admin revoke immediately blocks lookup & unlock (60-day AppSumo refund workflow)
    rev = client.post(
        "/api/admin/licenses/revoke",
        headers=adm,
        json={"codes": ["ICAS1-QUOT-TEST-2222"], "reason": "appsumo_refund_2026_12"},
    )
    assert rev.status_code == 200
    assert rev.json()["revoked_count"] == 1

    jid4, tok4 = _upload_job(client)
    after_rev = client.post(
        f"/api/jobs/{jid4}/unlock-with-license?token={tok4}",
        json={
            "license_code": "ICAS1-QUOT-TEST-2222",
            "preset": "ingramspark_cover",
            "platform": "ingram",
            "confirmed": True,
        },
    )
    assert after_rev.status_code == 403


def test_admin_license_endpoints_require_bearer_token(tmp_path: Path):
    _app, client = _build_client(tmp_path)
    assert client.get("/api/admin/licenses/stats").status_code == 401
    assert client.post("/api/admin/licenses/seed", json={"generate_tier": "appsumo_code", "generate_count": 1}).status_code == 401
    assert client.post("/api/admin/licenses/revoke", json={"codes": ["ICAS-XXXX-XXXX-XXXX"]}).status_code == 401


def test_existing_stack_preserved_but_new_codes_rejected_and_partial_revoke(tmp_path: Path):
    _app, client = _build_client(tmp_path, fix_passes=True)
    adm = {"Authorization": "Bearer adm_secret_test_token"}

    seeded = client.post(
        "/api/admin/licenses/seed",
        headers=adm,
        json={"generate_tier": "appsumo_code", "generate_count": 4, "source": "appsumo"},
    )
    assert seeded.status_code == 200, seeded.text
    c1, c2, c3, c4 = seeded.json()["generated_codes"]
    assert c1.startswith("ICAS-")

    _existing(_app, c1, "stacker@example.com")
    r1 = client.post("/api/licenses/redeem", json={"code": c1, "email": "stacker@example.com"})
    assert r1.status_code == 200
    assert r1.json()["outcome"] == "already_active"
    assert r1.json()["license"]["monthly_limit"] == 20
    assert r1.json()["license"]["stacked_codes"] == 1

    # Even below the old limit, adding another code is closed.
    assert client.post("/api/licenses/redeem", json={"code": c2, "email": "stacker@example.com"}).status_code == 410
    assert _app.state.db.get_license_summary(c1)["monthly_limit"] == 20
    _existing(_app, c2, "stacker@example.com")
    r2 = client.post("/api/licenses/redeem", json={"code": c2, "email": "STACKER@example.com"})
    assert r2.status_code == 200
    assert r2.json()["outcome"] == "already_active"
    assert r2.json()["license"]["monthly_limit"] == 40
    assert r2.json()["license"]["stacked_codes"] == 2

    # Unlock 1 job with c1 -> both c1 and c2 reflect 1 used / 39 remaining
    jid, tok = _upload_job(client)
    u = client.post(
        f"/api/jobs/{jid}/unlock-with-license?token={tok}",
        json={"license_code": c1, "preset": "ingramspark_cover", "platform": "ingram", "confirmed": True},
    )
    assert u.status_code == 200
    assert u.json()["license"]["used_this_month"] == 1
    assert u.json()["license"]["remaining_this_month"] == 39

    st2 = client.get(f"/api/licenses/status?code={c2}").json()["license"]
    assert st2["monthly_limit"] == 40 and st2["used_this_month"] == 1 and st2["remaining_this_month"] == 39

    _existing(_app, c3, "stacker@example.com")
    r3 = client.post("/api/licenses/redeem", json={"code": c3, "email": "stacker@example.com"})
    assert r3.status_code == 200
    assert r3.json()["license"]["monthly_limit"] == 60
    assert r3.json()["license"]["stacked_codes"] == 3

    r4 = client.post("/api/licenses/redeem", json={"code": c4, "email": "stacker@example.com"})
    assert r4.status_code == 410

    # Partial revoke of c2 drops account limit cleanly from 60 -> 40 (c1 & c3 stay active)
    rev = client.post("/api/admin/licenses/revoke", headers=adm, json={"codes": [c2], "reason": "partial_refund"})
    assert rev.status_code == 200 and rev.json()["revoked_count"] == 1

    st1_after = client.get(f"/api/licenses/status?code={c1}").json()["license"]
    assert st1_after["monthly_limit"] == 40
    assert st1_after["stacked_codes"] == 2
    assert st1_after["remaining_this_month"] == 39
