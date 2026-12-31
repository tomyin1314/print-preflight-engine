"""End-to-end delivery audit tests for InkCap FastAPI web application."""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import sys
from pathlib import Path

import pikepdf
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.analytics import upload_touch  # noqa: E402
from app.config import Settings  # noqa: E402
from app.creem import CheckoutSession  # noqa: E402
from app.main import create_app  # noqa: E402


def _make_valid_pdf_bytes(pages: int = 2) -> bytes:
    pdf = pikepdf.Pdf.new()
    for _ in range(pages):
        pdf.add_blank_page(page_size=(432, 648))  # 6x9 in
    import io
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
        "total_fonts_seen": 2,
        "low_dpi_images": [],
        "searchable_word_count": 120,
        "max_tac_pct": 326.7,
        "p999_tac_pct": 310.0,
        "pct_pixels_over_240": 6.4,
        "tac_method": "mock",
        "errors": [
            "Max Total Ink Coverage is 326.7% (exceeds 240% IngramSpark limit).",
            "Missing PDF/X-1a:2001 OutputIntent.",
            "Found 4 object-level /ICCBased and 3 DeviceRGB color spaces.",
        ],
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
        "max_tac_pct": 238.4,
        "pct_pixels_over_240": 0.0,
        "errors": [],
        "warnings": [],
        "passed_strict_ingramspark": True,
    })
    return base


def _sign_creem(raw_body: bytes, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()


def _make_settings(tmp_path: Path, **overrides) -> Settings:
    defaults = dict(
        brand_name="InkCap",
        public_base_url="https://inkcap.test",
        data_dir=tmp_path / "data",
        db_path=tmp_path / "data" / "inkcap.sqlite3",
        agpl_source_url="https://github.com/tomyin1314/print-preflight-engine",
        support_email="hi@inkcap.test",
        price_usd_display="$9",
        max_upload_bytes=1 * 1024 * 1024,  # 1 MB for fast size-limit test
        max_pages=10,
        max_page_dim_in=24.0,
        max_page_area_sq_in=320.0,
        max_concurrent_jobs=2,
        inspect_timeout_sec=30,
        fix_timeout_sec=30,
        rate_limit_per_hour=5,
        file_ttl_hours=24,
        client_ip_header="",
        ip_hash_salt="test_salt_123",
        creem_api_key="creem_test_key",
        creem_product_id="prod_test_9usd",
        creem_webhook_secret="whsec_super_secret",
        creem_api_base="https://test-api.creem.io",
        admin_metrics_token="admin_secret_123",
        gs_bin=None,
    )
    defaults.update(overrides)
    return Settings(**defaults)


@pytest.mark.parametrize("source,medium", [
    ("reddit", "social"), ("booklife", "referral"), ("partner01", "partner"),
    ("partner201", "partner"), ("saashub", "referral"), ("edu_uw", "referral"),
])
def test_full_e2e_upload_checkout_webhook_fix_download_and_metrics(tmp_path, source, medium):
    settings = _make_settings(tmp_path)
    fixed_calls = []

    def fake_inspect(pdf_path: Path, **kw):
        if pdf_path.name == "output.pdf":
            return _fake_inspect_pass(pdf_path, **kw)
        return _fake_inspect_fail(pdf_path, **kw)

    def fake_fix(*, input_pdf: Path, output_pdf: Path, bleed_mode: str, color_mode: str, **_kw):
        fixed_calls.append({"bleed_mode": bleed_mode, "color_mode": color_mode})
        output_pdf.write_bytes(_make_valid_pdf_bytes(2))
        return {"elapsed_sec": 1.2, "bleed_mode": bleed_mode, "color_mode": color_mode}

    async def fake_checkout(*, job_id: str, preset: str, success_url: str, **_kw):
        assert job_id in success_url and "paid=1" in success_url
        return CheckoutSession(checkout_id=f"ch_{job_id[:8]}", checkout_url=f"https://checkout.creem.io/ch_{job_id[:8]}")

    app = create_app(settings=settings, inspect_fn=fake_inspect, fix_fn=fake_fix, checkout_fn=fake_checkout)

    with TestClient(app) as client:
        # 1. Check the landing pages, AGPL footer, structured data and discovery files.
        seo_paths = (
            "/",
            "/fix-ingramspark-240-ink-limit",
            "/drivethrurpg-ink-coverage-checker",
            "/canva-to-pdf-x-1a-2001",
            "/fix-ingramspark-icc-profile-rejected",
            "/inkcap-vs-adobe-acrobat-preflight",
            "/canva-kdp-alternating-bleed-zero-gutter",
            "/free-ingramspark-pdf-preflight-checker",
            "/ingramspark-pdf-rejection-checker",
        )
        for path in seo_paths:
            r = client.get(f"{path}?lang=en")
            assert r.status_code == 200, path
            assert "AGPLv3" in r.text and "preflight-tool" in r.text
            assert "application/ld+json" in r.text and "SoftwareApplication" in r.text and "FAQPage" in r.text
            r_zh = client.get(f"{path}?lang=zh")
            assert r_zh.status_code == 200, f"{path}?lang=zh"
            for page in (r, r_zh):
                assert page.text.count('id="notice-input"') == 1
                assert page.text.index('/static/rejection.js') < page.text.index('/static/app.js')
                assert 'id="notice-review"' in page.text
                assert 'id="report-next"' in page.text and 'id="report-jump"' in page.text
                assert page.text.count('id="local-check"') == 1
                assert 'id="local-offer" hidden' in page.text and 'id="local-close"' in page.text
                assert 'id="local-upload"' in page.text
            assert "Check a rejection message" in r.text and "只检查退稿通知" in r_zh.text
            if path == "/canva-to-pdf-x-1a-2001":
                assert "Choose a Canva PDF" in r.text and "选择 Canva 导出的 PDF" in r_zh.text
            else:
                assert "Choose PDF · Check locally" in r.text and "选择 PDF，在本机检查" in r_zh.text
        assert client.get("/static/local-check.js").status_code == 200
        assert client.get("/static/pdf-lib-1.17.1.min.js").status_code == 200
        assert client.get("/static/rejection.js").status_code == 200
        assert client.get("/robots.txt").status_code == 200
        llms = client.get("/llms.txt")
        assert llms.status_code == 200 and "PDF/X-1a:2001" in llms.text and "inkcap-vs-adobe-acrobat-preflight" in llms.text
        assert "$22.99" not in llms.text and "0-gutter" not in llms.text
        for lang, margin in (("en", "inside margin"), ("zh", "内侧边距")):
            compare = client.get(f"/inkcap-vs-adobe-acrobat-preflight?lang={lang}").text
            assert "US$19.99" in compare and "$22.99" not in compare and "country=US" in compare
            assert all(f'data-sample="{key}"' in compare for key in ("cover", "colour", "interior"))
            bleed = client.get(f"/canva-kdp-alternating-bleed-zero-gutter?lang={lang}").text
            assert margin in bleed and "6.125 × 9.25" in bleed and "kdp.amazon.com" in bleed
        sm = client.get("/sitemap.xml").text
        for path in seo_paths[1:]:
            assert path in sm

        # 2. Free PDF upload & inspection
        pdf_bytes = _make_valid_pdf_bytes(2)
        resp = client.post(
            "/api/inspect",
            files={"file": ("My Canva Cover.pdf", pdf_bytes, "application/pdf")},
            data={"preset": "ingramspark_cover", "touch": json.dumps({
                "source": source, "medium": medium, "campaign": "ink240",
                "referrer": "dialegein" if source == "partner201" else source,
                "landing": "/fix-ingramspark-240-ink-limit"})},
        )
        assert resp.status_code == 200
        job = resp.json()
        job_id, token = job["job_id"], job["token"]
        assert job["status"] == "inspected"
        assert job["pre_inspect"]["max_tac_pct"] == 326.7
        assert job["pre_inspect"]["passed_strict"] is False
        assert job["download_url"] is None

        # Wrong/missing token rejected
        assert client.get(f"/api/jobs/{job_id}").status_code == 403
        assert client.get(f"/api/jobs/{job_id}?token=wrong").status_code == 403
        assert client.get(f"/api/jobs/{job_id}/download?token={token}").status_code == 409

        # 3. Start $9 Creem checkout (switching preset to kdp_bw_interior)
        ck = client.post(
            f"/api/jobs/{job_id}/checkout?token={token}",
            json={"preset": "kdp_bw_interior", "confirmed": True},
        )
        assert ck.status_code == 200
        assert ck.json()["checkout_url"].startswith("https://checkout.creem.io/ch_")

        # 4. Webhook rejects bad/missing signature
        payload = {
            "id": "evt_1",
            "eventType": "checkout.completed",
            "object": {
                "id": f"ch_{job_id[:8]}",
                "status": "completed",
                "request_id": job_id,
                "product": {"id": settings.creem_product_id},
                "order": {"id": "ord_999", "status": "paid", "amount": 900, "currency": "USD"},
            },
        }
        raw = json.dumps(payload).encode("utf-8")
        assert client.post("/api/webhooks/creem", content=raw, headers={"creem-signature": "bad"}).status_code == 401
        assert client.post("/api/webhooks/creem", content=raw).status_code == 401

        # 5. Valid HMAC-SHA256 webhook unlocks, runs real fix_pdf(), and is idempotent on retries
        sig = _sign_creem(raw, settings.creem_webhook_secret)
        wh1 = client.post("/api/webhooks/creem", content=raw, headers={"creem-signature": sig})
        assert wh1.status_code == 200 and wh1.json()["status"] == "paid"
        wh2 = client.post("/api/webhooks/creem", content=raw, headers={"creem-signature": sig})
        assert wh2.status_code == 200 and wh2.json()["already_processed"] is True
        assert len(fixed_calls) == 1
        assert fixed_calls[0] == {"bleed_mode": "kdp_interior", "color_mode": "gray"}

        # 6. Job is now ready with post-fix verification + downloadable PDF
        st = client.get(f"/api/jobs/{job_id}?token={token}").json()
        assert st["status"] == "ready"
        assert st["post_inspect"]["passed_strict"] is True
        assert st["post_inspect"]["max_tac_pct"] == 238.4
        assert st["download_url"] == f"/api/jobs/{job_id}/download?token={token}"

        dl = client.get(st["download_url"])
        assert dl.status_code == 200
        assert dl.content.startswith(b"%PDF-")
        assert "My_Canva_Cover_bw_pdfx1a.pdf" in dl.headers["content-disposition"]

        # 7. Admin metrics require Bearer token and accurately count all funnel stages
        assert client.get("/api/admin/metrics").status_code == 401
        m = client.get("/api/admin/metrics", headers={"Authorization": "Bearer admin_secret_123"}).json()
        assert m["events"]["inspect_completed"] == 1
        assert m["events"]["checkout_started"] == 1
        assert m["events"]["payment_completed"] == 1
        assert m["events"]["fix_completed"] == 1
        assert m["events"]["download_completed"] == 1
        assert m["inspections_with_defects"] == 1
        row = next(row for row in m["by_channel"] if row["source"] == source)
        assert row["medium"] == medium
        assert row["inspect_attempt"] == row["inspections"] == row["payments"] == 1
        assert row["campaign"] == "ink240"
        referral = next(r for r in m["by_referral"] if r.get("payments"))
        assert referral["source"] == source
        assert referral["referrer"] == {"partner201": "dialegein", "partner01": "other"}.get(source, source)
        assert referral["inspections"] == referral["checkouts"] == referral["payments"] == 1
        assert row["eligible"] == row["eligible_checkouts"] == row["eligible_payments"] == 1
        assert row["fixes"] == row["downloads"] == row["deliveries"] == 1
        assert m["paid_and_sent_jobs"] == 1
        assert m["unique_eligible_ips"] == m["unique_checkout_ips"] == 1

        # 8. 24h TTL cleanup wipes files from disk while retaining funnel metrics
        future = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=25)
        cleaned = app.state.service.cleanup_expired_jobs(now=future)
        assert cleaned == 1
        assert not app.state.service.job_dir(job_id).exists()
        assert client.get(f"/api/jobs/{job_id}/download?token={token}").status_code == 409


def test_security_guardrails_size_magic_pages_and_rate_limit(tmp_path):
    # 3 rejected attempts (big/fake/too_many) + 2 valid uploads = 5 attempts before 6th hits 429
    settings = _make_settings(tmp_path, max_upload_bytes=100 * 1024, max_pages=3, rate_limit_per_hour=5)
    app = create_app(settings=settings, inspect_fn=_fake_inspect_fail)

    with TestClient(app) as client:
        # 1. Reject oversized upload with 413
        big = b"%PDF-1.7\n" + (b"0" * (120 * 1024))
        assert client.post("/api/inspect", files={"file": ("big.pdf", big, "application/pdf")}).status_code == 413

        # 2. Reject non-PDF magic bytes with 400
        assert client.post("/api/inspect", files={"file": ("fake.pdf", b"<html>not pdf</html>", "application/pdf")}).status_code == 400

        # 3. Reject >max_pages PDF with 400
        too_many = _make_valid_pdf_bytes(pages=5)
        r_pages = client.post("/api/inspect", files={"file": ("long.pdf", too_many, "application/pdf")})
        assert r_pages.status_code == 400 and "exceeding" in r_pages.json()["detail"]

        # 4. Enforce per-IP hourly rate limit (2 ok, 3rd -> 429)
        ok_pdf = _make_valid_pdf_bytes(pages=1)
        assert client.post("/api/inspect", files={"file": ("a.pdf", ok_pdf, "application/pdf")}).status_code == 200
        assert client.post("/api/inspect", files={"file": ("b.pdf", ok_pdf, "application/pdf")}).status_code == 200
        assert client.post("/api/inspect", files={"file": ("c.pdf", ok_pdf, "application/pdf")}).status_code == 429


def test_real_preflight_engine_inspect_through_fastapi_on_canva_hell_pdf(tmp_path):
    """Zero-mock test: upload a real Canva Rejection Hell PDF through POST /api/inspect using real preflight_engine."""
    import generate_hell_pdf as ghp

    hell_pdf = tmp_path / "canva_hell_2p.pdf"
    ghp.build_hell_pdf(hell_pdf, pages=2)
    settings = _make_settings(tmp_path, max_upload_bytes=10 * 1024 * 1024, max_pages=20)
    app = create_app(settings=settings)  # Real inspect_pdf!

    with TestClient(app) as client:
        resp = client.post(
            "/api/inspect",
            files={"file": ("canva_hell_2p.pdf", hell_pdf.read_bytes(), "application/pdf")},
            data={"preset": "ingramspark_cover"},
        )
        assert resp.status_code == 200
        body = resp.json()
        pre = body["pre_inspect"]
        assert pre["passed_strict"] is False
        assert pre["has_canva_metadata"] is True
        assert pre["max_tac_pct"] > 240.0
        assert pre["object_icc_count"] > 0
        assert pre["device_rgb_object_count"] > 0
        assert pre["transparency_issue_count"] > 0
        assert len(pre["unembedded_fonts"]) > 0
        assert pre["low_dpi_count"] >= 1


def test_creem_http_client_and_sync_fallback_when_webhook_delayed(tmp_path):
    import asyncio
    import httpx
    from app.creem import create_checkout_session, fetch_checkout_paid_status

    seen_requests = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen_requests.append((req.method, str(req.url), req.headers.get("x-api-key"), req.content.decode("utf-8")))
        if req.method == "POST":
            return httpx.Response(200, json={"id": "ch_live_123", "checkout_url": "https://checkout.creem.io/ch_live_123"})
        return httpx.Response(200, json={"id": "ch_live_123", "status": "completed", "order": {"id": "ord_sync_1", "status": "paid"}})

    async def run_http():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as http:
            sess = await create_checkout_session(
                api_base="https://api.creem.io",
                api_key="creem_live_abc",
                product_id="prod_9usd",
                job_id="job_xyz",
                preset="ingramspark_cover",
                success_url="https://inkcap.test/?job=job_xyz&token=t&paid=1",
                client=http,
            )
            assert sess.checkout_id == "ch_live_123" and sess.checkout_url == "https://checkout.creem.io/ch_live_123"
            paid, oid = await fetch_checkout_paid_status(
                api_base="https://api.creem.io",
                api_key="creem_live_abc",
                checkout_id="ch_live_123",
                client=http,
            )
            assert paid is True and oid == "ord_sync_1"

    asyncio.run(run_http())
    post_req = seen_requests[0]
    assert post_req[0] == "POST" and post_req[1] == "https://api.creem.io/v1/checkouts" and post_req[2] == "creem_live_abc"
    post_body = json.loads(post_req[3])
    assert post_body["product_id"] == "prod_9usd" and post_body["request_id"] == "job_xyz"

    # End-to-end sync=1 fallback unlocks without webhook and runs fix_pdf exactly once
    settings = _make_settings(tmp_path)
    fix_runs = []

    def fake_fix(*, input_pdf: Path, output_pdf: Path, **_kw):
        fix_runs.append(1)
        output_pdf.write_bytes(_make_valid_pdf_bytes(1))
        return {"ok": True}

    async def fake_checkout(*, job_id: str, **_kw):
        return CheckoutSession(checkout_id="ch_sync_test", checkout_url="https://checkout.creem.io/ch_sync_test")

    async def fake_status(*, checkout_id: str, **_kw):
        assert checkout_id == "ch_sync_test"
        return True, "ord_from_sync"

    def fake_inspect(pdf_path: Path, **kw):
        return _fake_inspect_pass(pdf_path) if pdf_path.name == "output.pdf" else _fake_inspect_fail(pdf_path)

    app = create_app(
        settings=settings,
        inspect_fn=fake_inspect,
        fix_fn=fake_fix,
        checkout_fn=fake_checkout,
        checkout_status_fn=fake_status,
    )
    with TestClient(app) as client:
        r = client.post("/api/inspect", files={"file": ("doc.pdf", _make_valid_pdf_bytes(1), "application/pdf")})
        jid, tok = r.json()["job_id"], r.json()["token"]
        assert client.post(f"/api/jobs/{jid}/checkout?token={tok}", json={"preset": "ingramspark_cover", "confirmed": True}).status_code == 200
        # No webhook sent; client polls with sync=1 -> transitions to paid -> background runs fix_pdf -> ready
        s1 = client.get(f"/api/jobs/{jid}?token={tok}&sync=1")
        assert s1.status_code == 200
        s2 = client.get(f"/api/jobs/{jid}?token={tok}&sync=1")
        assert s2.json()["status"] == "ready"
        assert len(fix_runs) == 1


def test_bilingual_en_default_and_zh_switch_with_cookie(tmp_path):
    settings = _make_settings(tmp_path)
    app = create_app(settings=settings, inspect_fn=_fake_inspect_fail)
    with TestClient(app) as client:
        # Default stays English for overseas SEO
        r_en = client.get("/")
        assert r_en.status_code == 200
        assert '<html lang="en">' in r_en.text
        assert "KDP or IngramSpark rejected your PDF?" in r_en.text

        # Switching to ?lang=zh renders full Chinese and persists cookie across SEO pages
        r_zh = client.get("/?lang=zh")
        assert r_zh.status_code == 200
        assert '<html lang="zh-CN">' in r_zh.text
        assert "书稿 PDF 被 KDP 或 IngramSpark 退回了？" in r_zh.text
        assert r_zh.cookies.get("inkcap_lang") == "zh"

        r_seo_zh = client.get("/fix-ingramspark-240-ink-limit")
        assert r_seo_zh.status_code == 200
        assert '<html lang="zh-CN">' in r_seo_zh.text
        assert "找出墨量超过 240% 的页面" in r_seo_zh.text

        # Switching back to ?lang=en works
        r_back = client.get("/?lang=en")
        assert r_back.status_code == 200
        assert '<html lang="en">' in r_back.text


def test_quality_gate_blocks_false_green_pass_when_post_inspect_fails(tmp_path):
    settings = _make_settings(tmp_path)

    def fake_fix(*, input_pdf: Path, output_pdf: Path, **_kw):
        output_pdf.write_bytes(_make_valid_pdf_bytes(1))
        return {"ok": True}

    # Both pre and post fail strict check -> service MUST NOT mark job "ready"!
    app = create_app(settings=settings, inspect_fn=_fake_inspect_fail, fix_fn=fake_fix)
    with TestClient(app) as client:
        r = client.post("/api/inspect", files={"file": ("stubborn.pdf", _make_valid_pdf_bytes(1), "application/pdf")})
        assert r.status_code == 200
        jid, tok = r.json()["job_id"], r.json()["token"]

        payload = {
            "id": "evt_qgate_1",
            "eventType": "checkout.completed",
            "object": {
                "id": "ch_qgate",
                "request_id": jid,
                "status": "completed",
                "product": {"id": settings.creem_product_id},
                "order": {"id": "ord_qgate", "status": "paid"},
                "metadata": {"job_id": jid},
            },
        }
        raw = json.dumps(payload).encode("utf-8")
        sig = hmac.new(settings.creem_webhook_secret.encode(), raw, hashlib.sha256).hexdigest()
        assert client.post("/api/webhooks/creem", content=raw, headers={"creem-signature": sig}).status_code == 200

        st = client.get(f"/api/jobs/{jid}?token={tok}").json()
        assert st["status"] == "failed"
        assert st["download_url"] is None
        assert "quality gate" in (st["error_message"] or "").lower()
        assert jid in (st["error_message"] or "")


def test_order_recovery_returns_only_paid_orders_by_creem_order_id(tmp_path):
    settings = _make_settings(tmp_path)

    def fake_fix(*, input_pdf: Path, output_pdf: Path, **_kw):
        output_pdf.write_bytes(_make_valid_pdf_bytes(1))
        return {"ok": True}

    def fake_inspect(pdf_path: Path, **kw):
        return _fake_inspect_pass(pdf_path) if pdf_path.name == "output.pdf" else _fake_inspect_fail(pdf_path)

    async def fake_checkout(*, job_id: str, **_kw):
        return CheckoutSession(checkout_id="ch_unpaid_secret_99", checkout_url="https://checkout.creem.io/x")

    app = create_app(settings=settings, inspect_fn=fake_inspect, fix_fn=fake_fix, checkout_fn=fake_checkout)
    with TestClient(app) as client:
        # 1. Unpaid checkout MUST NOT be recoverable
        r1 = client.post("/api/inspect", files={"file": ("unpaid.pdf", _make_valid_pdf_bytes(1), "application/pdf")})
        j1, t1 = r1.json()["job_id"], r1.json()["token"]
        assert client.post(f"/api/jobs/{j1}/checkout?token={t1}", json={"preset": "ingramspark_cover", "confirmed": True}).status_code == 200
        assert client.post("/api/recover", json={"order_ref": "ch_unpaid_secret_99"}).status_code == 404

        # 2. Paid order IS cleanly recoverable by Creem Order ID
        payload = {
            "id": "evt_rec_1",
            "eventType": "checkout.completed",
            "object": {
                "id": "ch_unpaid_secret_99",
                "request_id": j1,
                "status": "completed",
                "product": {"id": settings.creem_product_id},
                "order": {"id": "ord_creem_paid_7788", "status": "paid"},
                "metadata": {"job_id": j1},
            },
        }
        raw = json.dumps(payload).encode("utf-8")
        sig = hmac.new(settings.creem_webhook_secret.encode(), raw, hashlib.sha256).hexdigest()
        assert client.post("/api/webhooks/creem", content=raw, headers={"creem-signature": sig}).status_code == 200

        rec = client.post("/api/recover", json={"order_ref": "ord_creem_paid_7788"})
        assert rec.status_code == 200
        rj = rec.json()
        assert rj["job_id"] == j1
        assert rj["token"] == t1
        assert rj["status"] == "ready"
        assert rj["download_url"] is not None


def test_probe1_xff_spoofing_blocked_and_failed_uploads_consume_rate_limit(tmp_path):
    """Probe 1 regression: rotating X-Forwarded-For cannot bypass rate limit; failed uploads consume quota."""
    settings = _make_settings(tmp_path, rate_limit_per_hour=3, client_ip_header="")
    app = create_app(settings=settings, inspect_fn=_fake_inspect_fail)
    ok_pdf = _make_valid_pdf_bytes(1)

    with TestClient(app) as client:
        # Attempt 1: corrupt/non-PDF with spoofed XFF still consumes quota
        r1 = client.post(
            "/api/inspect",
            files={"file": ("bad.pdf", b"not-a-pdf", "application/pdf")},
            headers={"X-Forwarded-For": "10.0.0.1"},
        )
        assert r1.status_code == 400
        # Attempts 2 & 3: valid uploads with rotating XFF headers succeed
        r2 = client.post(
            "/api/inspect",
            files={"file": ("ok1.pdf", ok_pdf, "application/pdf")},
            headers={"X-Forwarded-For": "10.0.0.2"},
        )
        r3 = client.post(
            "/api/inspect",
            files={"file": ("ok2.pdf", ok_pdf, "application/pdf")},
            headers={"X-Forwarded-For": "10.0.0.3"},
        )
        assert r2.status_code == 200 and r3.status_code == 200
        # Attempt 4: fresh spoofed XFF MUST STILL hit 429 because trust_proxy_headers=False
        r4 = client.post(
            "/api/inspect",
            files={"file": ("ok3.pdf", ok_pdf, "application/pdf")},
            headers={"X-Forwarded-For": "192.0.2.99"},
        )
        assert r4.status_code == 429


def test_probe2_paid_failed_job_cannot_double_charge_and_stays_recoverable(tmp_path):
    """Probe 2 regression: paid job that fails quality gate blocks re-checkout (409), ignores duplicate webhook, and remains recoverable."""
    settings = _make_settings(tmp_path)
    fix_calls = []
    checkout_calls = []

    def fake_fix(*, input_pdf: Path, output_pdf: Path, **_kw):
        fix_calls.append(1)
        output_pdf.write_bytes(_make_valid_pdf_bytes(1))
        return {"ok": True}

    async def fake_checkout(*, job_id: str, **_kw):
        checkout_calls.append(job_id)
        return CheckoutSession(checkout_id=f"ch_{len(checkout_calls)}", checkout_url="https://checkout.creem.io/x")

    app = create_app(settings=settings, inspect_fn=_fake_inspect_fail, fix_fn=fake_fix, checkout_fn=fake_checkout)
    with TestClient(app) as client:
        r = client.post("/api/inspect", files={"file": ("hard.pdf", _make_valid_pdf_bytes(1), "application/pdf")})
        jid, tok = r.json()["job_id"], r.json()["token"]
        assert client.post(f"/api/jobs/{jid}/checkout?token={tok}", json={"preset": "ingramspark_cover", "confirmed": True}).status_code == 200
        assert len(checkout_calls) == 1

        payload = {
            "id": "evt_p2_1",
            "eventType": "checkout.completed",
            "object": {
                "id": "ch_1",
                "request_id": jid,
                "status": "completed",
                "product": {"id": settings.creem_product_id},
                "order": {"id": "ord_paid_failed_42", "status": "paid"},
            },
        }
        raw = json.dumps(payload).encode("utf-8")
        sig = _sign_creem(raw, settings.creem_webhook_secret)
        assert client.post("/api/webhooks/creem", content=raw, headers={"creem-signature": sig}).status_code == 200
        assert len(fix_calls) == 1

        st = client.get(f"/api/jobs/{jid}?token={tok}").json()
        assert st["status"] == "failed"
        assert st["paid_at"] is not None
        assert st["order_id"] == "ord_paid_failed_42"

        # 1. Second checkout attempt on already-paid failed job MUST be rejected with 409 (no double charge!)
        ck2 = client.post(f"/api/jobs/{jid}/checkout?token={tok}", json={"preset": "ingramspark_cover", "confirmed": True})
        assert ck2.status_code == 409
        assert len(checkout_calls) == 1
        assert app.state.db.get_job(jid)["creem_checkout_id"] == "ch_1"

        # 2. Webhook retry on already-paid failed job MUST return already_processed=True without re-running fix
        wh_retry = client.post("/api/webhooks/creem", content=raw, headers={"creem-signature": sig})
        assert wh_retry.status_code == 200 and wh_retry.json()["already_processed"] is True
        assert len(fix_calls) == 1

        # 3. Order recovery MUST still return the paid failed job so user can retrieve Job ID / refund details
        rec = client.post("/api/recover", json={"order_ref": "ord_paid_failed_42"})
        assert rec.status_code == 200
        assert rec.json()["job_id"] == jid
        assert rec.json()["status"] == "failed"
        assert rec.json()["paid_at"] is not None
        assert rec.json()["order_id"] == "ord_paid_failed_42"


def test_probe3_creem_webhook_rejects_mismatched_product_id(tmp_path):
    """Probe 3 regression: signed Creem webhook for a different product_id MUST NOT unlock this job."""
    settings = _make_settings(tmp_path, creem_product_id="prod_inkcap_9usd")
    fix_calls = []

    def fake_fix(*, input_pdf: Path, output_pdf: Path, **_kw):
        fix_calls.append(1)
        output_pdf.write_bytes(_make_valid_pdf_bytes(1))
        return {"ok": True}

    def fake_inspect(pdf_path: Path, **kw):
        return _fake_inspect_pass(pdf_path) if pdf_path.name == "output.pdf" else _fake_inspect_fail(pdf_path)

    app = create_app(settings=settings, inspect_fn=fake_inspect, fix_fn=fake_fix)
    with TestClient(app) as client:
        r = client.post("/api/inspect", files={"file": ("doc.pdf", _make_valid_pdf_bytes(1), "application/pdf")})
        jid, tok = r.json()["job_id"], r.json()["token"]

        # Valid HMAC signature, but wrong product_id (e.g. a $1 product on the same Creem account)
        bad_prod_payload = {
            "id": "evt_wrong_prod",
            "eventType": "checkout.completed",
            "object": {
                "id": "ch_cheap",
                "request_id": jid,
                "status": "completed",
                "product": {"id": "prod_cheap_1usd"},
                "order": {"id": "ord_cheap_1", "status": "paid"},
            },
        }
        raw = json.dumps(bad_prod_payload).encode("utf-8")
        sig = _sign_creem(raw, settings.creem_webhook_secret)
        wh = client.post("/api/webhooks/creem", content=raw, headers={"creem-signature": sig})
        assert wh.status_code == 200
        assert wh.json().get("ignored_event") == "checkout.completed"
        assert len(fix_calls) == 0

        # Missing product_id completely must also be ignored
        no_prod_payload = {
            "id": "evt_no_prod",
            "eventType": "checkout.completed",
            "object": {
                "id": "ch_none",
                "request_id": jid,
                "status": "completed",
                "order": {"id": "ord_none_1", "status": "paid"},
            },
        }
        raw2 = json.dumps(no_prod_payload).encode("utf-8")
        sig2 = _sign_creem(raw2, settings.creem_webhook_secret)
        wh2 = client.post("/api/webhooks/creem", content=raw2, headers={"creem-signature": sig2})
        assert wh2.status_code == 200 and wh2.json().get("ignored_event") == "checkout.completed"
        assert len(fix_calls) == 0

        st = client.get(f"/api/jobs/{jid}?token={tok}").json()
        assert st["status"] == "inspected"
        assert st["paid_at"] is None


def test_quality_gate_blocks_nonstandard_font_substitution(tmp_path):
    """S3 regression: even if post-inspect sees embedded fonts, silent non-Base14 substitution MUST block delivery."""
    settings = _make_settings(tmp_path)

    def fake_fix(*, input_pdf: Path, output_pdf: Path, **_kw):
        output_pdf.write_bytes(_make_valid_pdf_bytes(1))
        return {
            "substituted_nonstandard_fonts": [
                {"original": "Montserrat-Bold", "substituted": "NimbusSans-Bold"}
            ]
        }

    def fake_inspect(pdf_path: Path, **kw):
        return _fake_inspect_pass(pdf_path) if pdf_path.name == "output.pdf" else _fake_inspect_fail(pdf_path)

    app = create_app(settings=settings, inspect_fn=fake_inspect, fix_fn=fake_fix)
    with TestClient(app) as client:
        r = client.post("/api/inspect", files={"file": ("custom_font.pdf", _make_valid_pdf_bytes(1), "application/pdf")})
        jid, tok = r.json()["job_id"], r.json()["token"]

        payload = {
            "id": "evt_font_1",
            "eventType": "checkout.completed",
            "object": {
                "id": "ch_font_1",
                "request_id": jid,
                "status": "completed",
                "product": {"id": settings.creem_product_id},
                "order": {"id": "ord_font_1", "status": "paid"},
            },
        }
        raw = json.dumps(payload).encode("utf-8")
        sig = _sign_creem(raw, settings.creem_webhook_secret)
        assert client.post("/api/webhooks/creem", content=raw, headers={"creem-signature": sig}).status_code == 200

        st = client.get(f"/api/jobs/{jid}?token={tok}").json()
        assert st["status"] == "failed"
        assert st["download_url"] is None
        assert "Montserrat-Bold" in (st["error_message"] or "")


def test_legal_pages_security_headers_restart_recovery_and_page_dim_limit(tmp_path):
    """Covers Creem /privacy & /terms pages, security headers (#14), 24in/320sqin limit (#12), and startup recovery (#10)."""
    import io
    settings = _make_settings(tmp_path, max_page_dim_in=24.0, max_page_area_sq_in=320.0)
    recovered_calls = []

    def fake_fix(*, input_pdf: Path, output_pdf: Path, **_kw):
        recovered_calls.append(input_pdf.parent.name)
        output_pdf.write_bytes(_make_valid_pdf_bytes(1))
        return {"source_low_dpi_warnings": [{"page": 1, "effective_dpi": 140.0}]}

    def fake_inspect(pdf_path: Path, **kw):
        return _fake_inspect_pass(pdf_path) if pdf_path.name == "output.pdf" else _fake_inspect_fail(pdf_path)

    app = create_app(settings=settings, inspect_fn=fake_inspect, fix_fn=fake_fix)
    with TestClient(app) as client:
        # 1. Privacy & Terms pages render in EN and ZH with security headers
        for path in ("/privacy", "/terms", "/privacy?lang=zh", "/terms?lang=zh"):
            resp = client.get(path)
            assert resp.status_code == 200
            assert resp.headers.get("referrer-policy") == "no-referrer"
            assert resp.headers.get("x-content-type-options") == "nosniff"
            assert resp.headers.get("x-frame-options") == "DENY"
        sm = client.get("/sitemap.xml").text
        assert "/privacy" in sm and "/terms" in sm

        # 2. Oversized billboard page (26x18 in = 468 sq in) rejected with HTTP 400
        giant = pikepdf.Pdf.new()
        giant.add_blank_page(page_size=(26 * 72, 18 * 72))
        buf = io.BytesIO()
        giant.save(buf)
        r_giant = client.post("/api/inspect", files={"file": ("poster.pdf", buf.getvalue(), "application/pdf")})
        assert r_giant.status_code == 400
        assert "exceeding" in r_giant.json()["detail"].lower()

        # 3. Simulate a paid job left stuck in 'processing' when server restarts -> lifespan must recover it
        r_ok = client.post("/api/inspect", files={"file": ("book.pdf", _make_valid_pdf_bytes(1), "application/pdf")})
        assert r_ok.status_code == 200
        stuck_id, stuck_tok = r_ok.json()["job_id"], r_ok.json()["token"]
        app.state.db.update_job(
            stuck_id,
            status="processing",
            paid_at="2026-01-01T00:00:00+00:00",
            creem_order_id="ord_restart_1",
        )

    # Boot a fresh FastAPI instance pointing at the same DB/data dir -> lifespan requeues & finishes stuck_id
    import time
    app2 = create_app(settings=settings, inspect_fn=fake_inspect, fix_fn=fake_fix)
    with TestClient(app2) as client2:
        st = None
        for _ in range(30):
            st = client2.get(f"/api/jobs/{stuck_id}?token={stuck_tok}").json()
            if st["status"] == "ready":
                break
            time.sleep(0.05)
        assert stuck_id in recovered_calls
        assert st is not None and st["status"] == "ready"
        assert st["source_low_dpi_warnings"] == [{"page": 1, "effective_dpi": 140.0}]


def test_probe5_unembedded_custom_font_blocked_before_checkout(tmp_path):
    """Probe 5 (Round 2 Issue A): missing custom font data MUST block checkout with HTTP 422 before payment."""
    settings = _make_settings(tmp_path)
    checkout_calls = []

    def inspect_with_missing_custom_font(pdf_path: Path, **_kw):
        rep = _fake_inspect_fail(pdf_path)
        rep["unembedded_fonts"] = ["Montserrat-Bold"]
        rep["unembedded_nonstandard_fonts"] = ["Montserrat-Bold"]
        return rep

    async def fake_checkout(*, job_id: str, **_kw):
        checkout_calls.append(job_id)
        return CheckoutSession(checkout_id="ch_never", checkout_url="https://checkout.creem.io/never")

    app = create_app(settings=settings, inspect_fn=inspect_with_missing_custom_font, checkout_fn=fake_checkout)
    with TestClient(app) as client:
        r = client.post("/api/inspect", files={"file": ("missing_font.pdf", _make_valid_pdf_bytes(1), "application/pdf")})
        assert r.status_code == 200
        body = r.json()
        assert body["pre_inspect"]["unembedded_nonstandard_fonts"] == ["Montserrat-Bold"]
        assert body["pre_inspect"]["can_auto_fix"] is False

        ck = client.post(
            f"/api/jobs/{body['job_id']}/checkout?token={body['token']}",
            json={"preset": "ingramspark_cover", "confirmed": True},
        )
        assert ck.status_code == 422
        assert "Montserrat-Bold" in ck.json()["detail"]
        assert len(checkout_calls) == 0
        metrics = app.state.db.experiment_metrics()
        assert metrics["totals"]["manual"] == 1
        assert metrics["unique_eligible_ips"] == 0


def test_directory_sources_survive_landing_and_upload(tmp_path):
    expected = {
        "selfpublishingstack.com": "selfpublishingstack",
        "unikist.com": "unikist",
        "insearchof.design": "insearchof",
        "toools.design": "toools",
        "dezignhunt.com": "dezignhunt",
        "askpdf.top": "askpdf",
        "booklife.com": "booklife",
        "author.directory": "authordirectory",
        "selfpublishingdirectory.com": "selfpublishingdirectory",
        "publishingdirectory.org": "publishingdirectory",
        "publishingmap.com": "publishingmap",
        "worktoolmap.com": "worktoolmap",
        "directory.colormyagenda.com": "boundleaf",
        "designsweets.co": "designsweets",
        "saashub.com": "saashub", "dialegein.com": "dialegein",
        "launch.ignlab.net": "ignlab", "ideacard.app": "ideacard", "itch.io": "itch",
        "library.uw.edu": "edu_uw", "library.ubc.ca": "edu_ubc",
        "campus.edu": "edu_us", "campus.ac.uk": "edu_uk", "campus.edu.au": "edu_au",
    }
    app = create_app(settings=_make_settings(tmp_path))
    with TestClient(app) as client:
        for domain, source in expected.items():
            page = client.get("/", headers={"referer": f"https://www.{domain}/private-path"})
            assert f'"source": "{source}"' in page.text and "private-path" not in page.text
            assert upload_touch(json.dumps({"source": source}))["source"] == source
            tagged = client.get("/", params={"utm_source": source, "utm_campaign": "preflight"})
            assert f'"source": "{source}"' in tagged.text
        for index in (1, 2, 3, 4, 5, 6, 25, 125, 99999):
            partner = f"partner{index:02d}"
            page = client.get("/", params={"utm_source": partner, "utm_medium": "partner"})
            assert f'"source": "{partner}"' in page.text
            assert upload_touch(json.dumps({"source": partner}))["source"] == partner
        override = client.get("/?utm_source=askpdf", headers={"referer": "https://booklife.com/"})
        assert '"source": "askpdf"' in override.text
        for host in ("notbooklife.com", "booklife.com.example.org"):
            assert '"source": "other"' in client.get("/", headers={"referer": f"https://{host}"}).text
        assert '"source": "direct"' in client.get("/").text
        assert upload_touch('{"source":"private-path"}')["source"] == "other"
        rows = app.state.db.experiment_metrics()["by_channel"]
        for source in expected.values():
            views = sum(r["page_view"] for r in rows
                        if r["source"] == source and r["medium"] == "referral")
            assert views == (3 if source == "askpdf" else 2)


def test_referral_labels_and_same_network_exclusion(tmp_path):
    app = create_app(settings=_make_settings(tmp_path))
    with TestClient(app) as client:
        for url in ("https://notsaashub.com", "https://uw.edu.example.net", "https://other.ca",
                    "https://invalid.edu@saashub.com", "https://[invalid", "ftp://uw.edu"):
            assert '"referrer": "other"' in client.get("/", headers={"referer": url}).text
        page = client.get("/?utm_source=partner201&utm_medium=partner",
                          headers={"referer": "https://Print.UW.edu.:443/path?name=hidden-author"})
        assert '"referrer": "edu_uw"' in page.text and '"source": "partner201"' in page.text
        assert "hidden-author" not in page.text
        assert upload_touch('{"referrer":"secret@unlisted.com"}')["referrer"] == "other"
        db = app.state.db
        tag = dict(source="partner202", referrer="dialegein", medium="partner", landing="/")
        for job, ip in (("real", "net1"), ("overlap", "net2")):
            db.log_event("inspect_completed", job_id=job, client_ip_hash=ip, meta={"touch": tag})
            for _ in range(2):
                db.log_event("payment_completed", job_id=job, meta={"source": "transport"})
        db.log_event("page_view", client_ip_hash="net2", meta={"touch": dict(tag, campaign="qa")})
        m = db.experiment_metrics()
        r = next(x for x in m["by_referral"] if x["source"] == "partner202")
        assert r["referrer"] == "dialegein" and r["inspections"] == r["payments"] == 1
        assert m["totals"]["payments"] == 2  # The existing experiment remains unchanged.
        assert "hidden-author" not in json.dumps(m)
        assert "net1" not in json.dumps(m["by_referral"])


def test_referral_payment_uses_original_inspection_across_windows(tmp_path):
    app = create_app(settings=_make_settings(tmp_path))
    with TestClient(app) as client:
        data = {"touch": dict(source="directory70", medium="referral", referrer="dialegein", landing="/")}
        with app.state.db.connect() as conn:
            conn.executemany(
                "INSERT INTO funnel_events(event_type, job_id, meta_json, created_at) VALUES (?,?,?,?)",
                [("inspect_completed", "old", json.dumps(data), "2024-01-31T15:59:59+00:00"),
                 ("payment_completed", "old", "{}", "2024-01-31T16:00:00+00:00")])
        headers = {"Authorization": f"Bearer {app.state.settings.admin_metrics_token}"}
        r = client.get("/api/admin/metrics?start=2024-02-01", headers=headers).json()["by_referral"]
        assert len(r) == 1 and r[0]["source"] == "directory70" and r[0]["referrer"] == "dialegein"
        assert r[0]["payments"] == 1 and not r[0].get("inspections")


def test_dashboard_window_and_channel_boundaries(tmp_path):
    settings = _make_settings(tmp_path)
    app = create_app(settings=settings, inspect_fn=_fake_inspect_fail)
    headers = {"Authorization": f"Bearer {settings.admin_metrics_token}"}
    db = app.state.db
    with TestClient(app) as client:
        shell = client.get("/admin/dashboard")
        assert shell.status_code == 200 and settings.admin_metrics_token not in shell.text
        assert shell.headers["cache-control"] == "no-store"
        assert client.get("/api/admin/metrics?start=2099-12-01", headers=headers).status_code == 422
        page = client.get("/?utm_campaign=private-name", headers={"referer": "https://old.reddit.com/r/a?private-name"})
        assert '"source": "reddit"' in page.text and "private-name" not in page.text
        with db.connect() as conn:
            conn.executemany(
                "INSERT INTO funnel_events(event_type,job_id,client_ip_hash,meta_json,created_at) VALUES (?,?,?,?,?)",
                [(kind, job, "one-ip", json.dumps(meta), date + "+00:00") for kind, job, meta, date in [
                    ("inspect_completed", "old", {"touch": {"source": "google"}}, "2024-01-31T15:59:59"),
                    ("payment_completed", "old", {"source": "sync_fallback"}, "2024-01-31T16:00:00"),
                    ("inspect_completed", "first", {"passed_strict": False, "repair_scope": "fixable"}, "2024-02-01T01:00:00"),
                    ("inspect_completed", "second", {"passed_strict": False, "repair_scope": "fixable"}, "2024-02-01T02:00:00"),
                    ("checkout_started", "first", {}, "2024-02-01T03:00:00"),
                    ("checkout_started", "first", {}, "2024-02-01T04:00:00"),
                    ("inspect_completed", "legacy", {"passed_strict": False}, "2024-02-14T15:59:59"),
                    ("payment_completed", "first", {}, "2024-02-14T16:00:00"),
                ]])
        response = client.get("/api/admin/metrics?start=2024-02-01", headers=headers)
        assert response.headers["cache-control"] == "no-store"
        m = response.json()
        assert m["window"]["end"] == "2024-02-14" and m["window"]["complete"]
        assert len(m["daily"]) == 14 and m["daily"][-1]["unclassified"] == 1
        assert m["events"]["checkout_started"] == 2 and m["totals"]["checkouts"] == 1
        assert m["unique_eligible_ips"] == 1 and m["totals"]["eligible"] == 2
        assert m["totals"]["payments"] == 1 and not m["totals"].get("eligible_payments")
        assert m["by_channel"][0]["source"] == "google" and m["by_channel"][0]["payments"] == 1
        assert "one-ip" not in response.text and "sync_fallback" not in response.text


def test_stop_requires_distinct_eligible_ips_and_closed_window(tmp_path):
    db = create_app(settings=_make_settings(tmp_path)).state.db
    with db.connect() as conn:
        conn.executemany(
            "INSERT INTO funnel_events(event_type,job_id,client_ip_hash,meta_json,created_at) VALUES (?,?,?,?,?)",
            [("inspect_completed", str(i), f"ip{i}", json.dumps({"passed_strict": False, "repair_scope": "fixable" if i < 50 else "manual"}),
              "2024-02-01T00:00:00+00:00") for i in range(51)])
    start = dt.date(2024, 2, 1)
    assert db.experiment_metrics(start)["decision"] == "review_stop"
    with db.connect() as conn:
        conn.execute("UPDATE funnel_events SET client_ip_hash='ip0' WHERE job_id='1'")
    assert db.experiment_metrics(start)["decision"] == "collecting"


def test_current_window_intent_is_not_payment_and_legacy_fonts(tmp_path):
    db = create_app(settings=_make_settings(tmp_path)).state.db
    for i in range(50):
        db.log_event("inspect_completed", job_id=str(i), client_ip_hash=f"ip{i}",
                     meta={"passed_strict": False, "repair_scope": "fixable"})
    assert db.experiment_metrics()["decision"] == "collecting"
    for i in range(8):
        db.log_event("checkout_started", job_id=str(i))
    assert db.experiment_metrics()["decision"] == "intent"
    for i in range(2):
        db.log_event("payment_completed", job_id=str(i))
        db.log_event("payment_completed", job_id=str(i))
        db.create_job(job_id=f"old{i}", access_token="test", original_filename="old.pdf",
                      file_size_bytes=1000, page_count=1, preset="ingramspark_cover",
                      inspect_report={"unembedded_nonstandard_fonts": ["Custom"] if i else []},
                      client_ip_hash="legacy", ttl_hours=24)
        db.log_event("inspect_completed", job_id=f"old{i}", client_ip_hash="legacy",
                     meta={"passed_strict": False})
    m = db.experiment_metrics()
    assert m["decision"] == "paid" and m["totals"]["payments"] == 2
    assert m["totals"]["blocked"] == 1 and m["totals"]["eligible"] == 50
    assert m["totals"]["unclassified"] == 1
    assert m["by_channel"][0]["source"] == "unknown"


def test_probe1b_client_ip_header_prevents_cross_header_spoofing(tmp_path):
    """Probe 1b (Round 2 Issue C): trusting one platform header MUST ignore spoofed headers from other platforms."""
    ok_pdf = _make_valid_pdf_bytes(1)

    # 1. Fly.io mode: ONLY Fly-Client-IP is trusted; rotating CF-Connecting-IP or XFF still hits 429
    fly_settings = _make_settings(tmp_path / "fly", rate_limit_per_hour=2, client_ip_header="fly-client-ip")
    app_fly = create_app(settings=fly_settings, inspect_fn=_fake_inspect_fail)
    with TestClient(app_fly) as client:
        for i in range(2):
            r = client.post(
                "/api/inspect",
                files={"file": (f"a{i}.pdf", ok_pdf, "application/pdf")},
                headers={"Fly-Client-IP": "198.51.100.10", "CF-Connecting-IP": f"203.0.113.{i}", "X-Forwarded-For": f"10.0.0.{i}"},
            )
            assert r.status_code == 200
        r3 = client.post(
            "/api/inspect",
            files={"file": ("a3.pdf", ok_pdf, "application/pdf")},
            headers={"Fly-Client-IP": "198.51.100.10", "CF-Connecting-IP": "203.0.113.99", "X-Forwarded-For": "10.0.0.99"},
        )
        assert r3.status_code == 429

    # 2. Nginx/Caddy XFF mode: ONLY rightmost XFF is trusted; rotating CF/Fly headers still hits 429
    xff_settings = _make_settings(tmp_path / "xff", rate_limit_per_hour=2, client_ip_header="x-forwarded-for")
    app_xff = create_app(settings=xff_settings, inspect_fn=_fake_inspect_fail)
    with TestClient(app_xff) as client:
        for i in range(2):
            r = client.post(
                "/api/inspect",
                files={"file": (f"b{i}.pdf", ok_pdf, "application/pdf")},
                headers={"X-Forwarded-For": f"1.1.1.{i}, 198.51.100.20", "CF-Connecting-IP": f"203.0.113.{i}", "Fly-Client-IP": f"192.0.2.{i}"},
            )
            assert r.status_code == 200
        r3 = client.post(
            "/api/inspect",
            files={"file": ("b3.pdf", ok_pdf, "application/pdf")},
            headers={"X-Forwarded-For": "9.9.9.9, 198.51.100.20", "CF-Connecting-IP": "203.0.113.88", "Fly-Client-IP": "192.0.2.88"},
        )
        assert r3.status_code == 429


def test_probe2b_duplicate_second_order_is_logged_for_refund_audit(tmp_path):
    """Probe 2b (Round 2 Issue D): a second paid order on the same job MUST log duplicate_payment for refund reconciliation."""
    settings = _make_settings(tmp_path)
    fix_calls = []

    def fake_fix(*, input_pdf: Path, output_pdf: Path, **_kw):
        fix_calls.append(1)
        output_pdf.write_bytes(_make_valid_pdf_bytes(1))
        return {"ok": True}

    def fake_inspect(pdf_path: Path, **kw):
        return _fake_inspect_pass(pdf_path) if pdf_path.name == "output.pdf" else _fake_inspect_fail(pdf_path)

    app = create_app(settings=settings, inspect_fn=fake_inspect, fix_fn=fake_fix)
    with TestClient(app) as client:
        r = client.post("/api/inspect", files={"file": ("dup.pdf", _make_valid_pdf_bytes(1), "application/pdf")})
        jid = r.json()["job_id"]

        def _send_wh(order_id: str, evt_id: str):
            raw = json.dumps({
                "id": evt_id,
                "eventType": "checkout.completed",
                "object": {
                    "id": f"ch_{evt_id}",
                    "request_id": jid,
                    "status": "completed",
                    "product": {"id": settings.creem_product_id},
                    "order": {"id": order_id, "status": "paid"},
                },
            }).encode("utf-8")
            sig = _sign_creem(raw, settings.creem_webhook_secret)
            return client.post("/api/webhooks/creem", content=raw, headers={"creem-signature": sig})

        w1 = _send_wh("ord_FIRST_100", "evt_1")
        assert w1.status_code == 200 and w1.json()["status"] == "paid"
        # Same order retry: already_processed=True, duplicate_payment=False
        w1_retry = _send_wh("ord_FIRST_100", "evt_1_retry")
        assert w1_retry.status_code == 200 and w1_retry.json()["duplicate_payment"] is False
        # Different order ID on same already-paid job: duplicate_payment=True + audit event logged!
        w2 = _send_wh("ord_SECOND_200", "evt_2")
        assert w2.status_code == 200
        assert w2.json()["already_processed"] is True
        assert w2.json()["duplicate_payment"] is True
        assert len(fix_calls) == 1

        m = client.get("/api/admin/metrics", headers={"Authorization": "Bearer admin_secret_123"}).json()
        assert m["events"].get("duplicate_payment") == 1
        with app.state.db.connect() as conn:
            row = conn.execute("SELECT meta_json FROM funnel_events WHERE event_type = 'duplicate_payment'").fetchone()
            assert row is not None
            meta = json.loads(row["meta_json"])
            assert meta == {"existing_order_id": "ord_FIRST_100", "duplicate_order_id": "ord_SECOND_200"}


def test_ip_salt_persists_across_restarts_and_ignores_placeholders(tmp_path, monkeypatch):
    """Round 2 Issue F: placeholder IP_HASH_SALT is rejected and a random salt persists under data_dir/.ip_salt."""
    from app.config import _load_or_create_ip_salt

    monkeypatch.setenv("IP_HASH_SALT", "change_me_random_32_hex_chars")
    s1 = _load_or_create_ip_salt(tmp_path)
    assert not s1.startswith("change_me") and len(s1) == 64
    s2 = _load_or_create_ip_salt(tmp_path)
    assert s2 == s1
    assert (tmp_path / ".ip_salt").exists()








def test_checkout_lock_and_expiry_accounting(tmp_path):
    calls = []
    async def checkout(**kw):
        calls.append(kw["preset"])
        return CheckoutSession(checkout_id="ck_ok", checkout_url="https://example.test/1")

    app = create_app(settings=_make_settings(tmp_path), inspect_fn=_fake_inspect_fail, checkout_fn=checkout)
    db = app.state.db
    with TestClient(app) as client:
        def new():
            r = client.post("/api/inspect", files={"file": ("fixture.pdf", _make_valid_pdf_bytes(2), "application/pdf")}).json()
            return r["job_id"], f"/api/jobs/{r['job_id']}/checkout?token={r['token']}"
        job, url = new()
        assert client.post(url, json={"preset":"kdp_bw_interior", "confirmed": True}).status_code == 200
        assert client.post(url, json={"preset":"ingramspark_cover"}).status_code == 409
        assert client.post(url, json={"preset":"kdp_bw_interior", "confirmed": True}).status_code == 200
        assert calls == ["kdp_bw_interior"] and db.get_job(job)["preset"] == "kdp_bw_interior"
        late, url2 = new()
        with db.connect() as conn:
            conn.execute("UPDATE jobs SET expires_at=? WHERE id=?", ((dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=90)).isoformat(), late))
        assert client.post(url2, json={"preset":"kdp_bw_interior", "confirmed": True}).status_code == 410
        db.mark_paid_if_unpaid(job,"ord_active")
        db.claim_paid_for_processing(job)
        app.state.service.cleanup_expired_jobs(dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=25))
        assert db.get_job(job)["status"] == "processing"
        assert app.state.service.input_pdf_path(job).exists()
        ok, record = db.mark_paid_if_unpaid(late,"ord_late")
        assert not ok and record["paid_at"] and record["status"] == "expired"
        db.mark_paid_if_unpaid(late,"ord_late")
        assert db.experiment_metrics()["events"]["refund_required"] == 1


def test_inkcap_scan_coverage_and_pdfx_declarations(tmp_path):
    import preflight_engine as pe
    pdf = pikepdf.Pdf.new()
    for i in range(21):
        page = pdf.add_blank_page(page_size=(144,144))
        page.obj.TrimBox = pikepdf.Array([9,9,135,135])
        page.obj.BleedBox = pikepdf.Array([0,0,144,144])
        page.obj.Contents = pdf.make_stream(b"1 1 1 1 k 12 12 100 100 re f" if i==10 else b"0 0 0 1 k 12 12 100 100 re f")
    pdf.Root.OutputIntents = pikepdf.Array([pikepdf.Dictionary(S=pikepdf.Name("/GTS_PDFX"), OutputConditionIdentifier="Test")])
    path=tmp_path/"fixture.pdf"
    pdf.save(path,force_version="1.7")
    rep=pe.inspect_pdf(path, tac_sample_pages=20)
    assert not rep.passed_strict_ingramspark and not rep.pdfx_checks_passed
    assert len(rep.tac_pages)==20
    full=pe.inspect_pdf(path)
    assert len(full.tac_pages)==21 and full.max_tac_pct==400 and full.tac_pages[10]["page"]==11
    assert any("GTS_PDFX" in e for e in full.errors)


def test_sample_separate_from_real_jobs_and_preview_peak_page(tmp_path):
    def inspect(path, **kwargs):
        return dict(_fake_inspect_fail(path, **kwargs), page_count=2, tac_pages=[
            dict(page=1, max_tac_pct=250, flags=["RGB", "ink"]),
            dict(page=2, max_tac_pct=380, flags=["ink"]),
        ])

    calls = []

    async def preview(path, page, preset):
        calls.append((page, preset))
        return {"page": page, "passed": True}

    app = create_app(settings=_make_settings(tmp_path), inspect_fn=inspect)
    app.state.service.preview = preview
    with TestClient(app) as client:
        demo = client.get("/api/sample").json()
        assert demo["status"] == "demo" and "job_id" not in demo
        assert client.get("/api/sample").json() == demo
        assert not app.state.db.experiment_metrics()["totals"]
        job = client.post("/api/inspect", files={"file": ("proof.pdf", _make_valid_pdf_bytes(2), "application/pdf")}).json()
        assert job["pre_inspect"]["tac_pages"][1]["flags"] == ["ink"]
        proof = client.post(f"/api/jobs/{job['job_id']}/preview", headers={"X-Job-Token": job["token"]},
                            json={"preset": "kdp_color_interior"})
        assert proof.json()["page"] == 2
        assert calls == [(1, "ingramspark_cover"), (2, "kdp_color_interior")]
        assert app.state.db.get_job(job["job_id"])["status"] == "inspected"


def test_preview_funnel_consent_visibility_and_retry(tmp_path):
    app = create_app(settings=_make_settings(tmp_path), inspect_fn=_fake_inspect_fail)
    results = iter((False, True, True))

    async def preview(path, page, preset):
        return {"page": page, "passed": next(results)}

    app.state.service.preview = preview
    with TestClient(app) as client:
        for campaign in ("preflight", "qa"):
            job = client.post("/api/inspect", files={"file": ("ok.pdf", _make_valid_pdf_bytes(1), "application/pdf")},
                              data={"touch": json.dumps({"campaign": campaign, "landing": "/"})}).json()
            headers = {"X-Job-Token": job["token"]}
            payload = {"event": "preview_visible", "job_id": job["job_id"], "platform": "other"}
            assert client.post("/api/events", json=payload).is_error
            assert client.post("/api/events", headers=headers, json=dict(payload, platform="bad")).status_code == 422
            assert client.post("/api/events", headers=headers, json=dict(payload, event="preview_passed")).status_code == 422
            for platform in ("other", "ingram"):
                event = dict(payload, event="report_viewed", platform=platform)
                assert client.post("/api/events", headers=headers, json=event).status_code == 204
            for kind in ("preview_visible", "preview_visible", "preview_clicked", "checkout_offered",
                         "checkout_visible", "checkout_enabled", "checkout_clicked"):
                assert client.post("/api/events", headers=headers, json=dict(payload, event=kind)).status_code == 204
            for passed in ([False, True] if campaign == "preflight" else [True]):
                response = client.post(f"/api/jobs/{job['job_id']}/preview", headers=headers,
                                       json={"preset": job["preset"], "platform": "other"})
                assert response.json()["passed"] is passed
                if not passed:
                    assert not app.state.db.experiment_metrics()["totals"].get("preview_passed")
        with app.state.db.connect() as conn:
            meta = conn.execute("SELECT meta_json FROM funnel_events WHERE event_type='preview_clicked'").fetchone()[0]
            assert json.loads(meta) == {"platform": "other", "guidance": job["pre_inspect"]["guidance"]["other"]}
        m = app.state.db.experiment_metrics()
        for key in ("reports", "report_" + job["pre_inspect"]["guidance"]["other"],
                    "preview_visible", "preview_clicks", "preview_attempts", "previews", "preview_passed",
                    "offers", "checkout_visible", "checkout_enabled", "checkout_clicks"):
            assert m["totals"][key] == m["qa"][key] == 1


def test_anonymous_funnel_and_qa_separation(tmp_path):
    app = create_app(settings=_make_settings(tmp_path), inspect_fn=_fake_inspect_fail)
    with TestClient(app) as client:
        def run(campaign):
            touch = json.dumps(dict(source="partner25", medium="partner", campaign=campaign, landing="/"))
            for event in ("sample_viewed", "file_selected"):
                assert client.post("/api/events", json={"event": event, "touch": touch}).status_code == 204
            assert client.post("/api/inspect", files={"file": ("bad.pdf", b"not PDF", "application/pdf")},
                               data={"touch": touch}).is_error
            job = client.post("/api/inspect", files={"file": ("ok.pdf", _make_valid_pdf_bytes(1), "application/pdf")},
                              data={"touch": touch}).json()
            for event in ("report_viewed", "report_viewed", "checkout_clicked"):
                assert client.post("/api/events", json={"event": event, "job_id": job["job_id"]},
                                   headers={"X-Job-Token": job["token"]}).status_code == 204
        run("preflight")
        run("qa")
        m = app.state.db.experiment_metrics()
        assert len(m["by_channel"]) == 1 and m["by_channel"][0]["source"] == "partner25"
        for key in ("inspections", "sample_viewed", "file_selected", "reports", "checkout_clicks", "inspect_failed"):
            assert m["totals"][key] == m["qa"][key] == 1
        assert not m["totals"]["payments"]
        assert upload_touch('{"source":"partner000"}')["source"] == "other"
        assert upload_touch('{"source":"partner0012"}')["source"] == "partner12"


def test_print_studies_and_downloadable_evidence(tmp_path):
    import pymupdf as fitz

    paths = ("/inkcap-vs-printpdfx", "/flatten-pdf-transparency-keep-text")
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client:
        sitemap = client.get("/sitemap.xml").text
        links = client.get("/llms.txt").text
        for path in paths:
            assert sitemap.count(path + "</loc>") == 1 and path in links
            assert upload_touch(json.dumps({"landing": path}))["landing"] == path
        for lang in ("en", "zh"):
            home, comparison, layers = [
                client.get(path + "?lang=" + lang).raise_for_status().text for path in ("/", *paths)
            ]
            suffix = "?lang=zh" if lang == "zh" else ""
            assert "1,068" in home and all(f'href="{path}{suffix}"' in home for path in paths)
            assert comparison.count('<th scope="row">') == 7
            assert "1,149 / 1,200" in comparison and "6.36 MB" in comparison
            for name, counts in (("source", [22, 22]), ("inkcap", [19, 17])):
                url = f"/static/layer-study-{name}.pdf"
                assert f'href="{url}" download' in layers
                with fitz.open(stream=client.get(url).raise_for_status().content, filetype="pdf") as doc:
                    assert [len(page.get_text("words")) for page in doc] == counts
                    assert ["LIVE TYPE" in page.get_text() for page in doc] == [True, name == "source"]
        for number in (1, 2):
            image = fitz.Pixmap(client.get(f"/static/layer-study-{number}.jpg").raise_for_status().content)
            assert (image.width, image.height) == (720, 200)


def test_indexnow_proof_requires_opt_in_and_verified_host(tmp_path):
    from app import indexnow

    cfg = _make_settings(tmp_path, public_base_url=indexnow.ORIGIN)
    key = "ab" * 16
    assert indexnow.load_key(cfg) is None
    cfg.data_dir.mkdir(exist_ok=True)
    path = cfg.data_dir / "indexnow.key"
    path.write_text(key, encoding="utf-8")
    assert indexnow.load_key(_make_settings(tmp_path)) is None
    with TestClient(create_app(settings=cfg)) as client:
        proof = client.get(f"/{key}.txt")
        assert proof.status_code == 200 and proof.text == key
        assert proof.headers["content-type"].startswith("text/plain")
        assert client.get("/indexnow.key").status_code == 404
        assert key not in client.get("/sitemap.xml").text


def test_indexnow_submits_public_changes_only(tmp_path, monkeypatch):
    import asyncio
    import httpx
    from app import indexnow

    cfg = _make_settings(tmp_path, public_base_url=indexnow.ORIGIN)
    cfg.data_dir.mkdir(exist_ok=True)
    key = "cd" * 16
    sent = []
    status = 202
    proof = "wrong key"

    def respond(request):
        if request.method == "GET":
            assert str(request.url) == f"{indexnow.ORIGIN}/{key}.txt"
            return httpx.Response(200, text=proof)
        assert str(request.url) == indexnow.ENDPOINT
        body = json.loads(request.content)
        assert body["host"] == "inkcappdf.com" and body["key"] == key
        sent.append(body["urlList"])
        return httpx.Response(status)

    client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: client(transport=httpx.MockTransport(respond), **kw))
    asyncio.run(indexnow.submit_changes(cfg, key))
    assert not sent
    proof = key
    asyncio.run(indexnow.submit_changes(cfg, key))
    asyncio.run(indexnow.submit_changes(cfg, key))
    assert len(sent) == 1
    assert set(sent[0]) == {indexnow.ORIGIN + "/", *(indexnow.ORIGIN + "/" + slug for slug in indexnow.SEO_COPY["en"])}
    slug = "drivethrurpg-ink-coverage-checker"
    monkeypatch.setitem(indexnow.SEO_COPY["en"][slug], "title", "Changed title")
    status = 429
    asyncio.run(indexnow.submit_changes(cfg, key))
    status = 200
    asyncio.run(indexnow.submit_changes(cfg, key))
    asyncio.run(indexnow.submit_changes(cfg, key))
    assert sent[1:] == [[indexnow.ORIGIN + "/" + slug]] * 2


def test_trust_pages_and_local_failure_categories(tmp_path):
    import sqlite3

    settings = _make_settings(tmp_path, file_ttl_hours=12)
    with TestClient(create_app(settings=settings)) as client:
        for suffix, identity, retention in (
            ("", "independently operated by Jun Yin", "Job records remain"),
            ("?lang=zh", "Jun Yin 个人独立运营", "数据库仍保留任务记录"),
        ):
            for path in ("/about", "/contact", "/privacy", "/terms", "/universities"):
                html = client.get(path + suffix).raise_for_status().text
                assert identity.lower() in html.lower()
                assert f'href="/contact{suffix}"' in html
                if path == "/universities":
                    for tool in ("research-poster-size-checker", "pdf-page-size-checker"):
                        assert f'href="/{tool}{suffix}"' in html
                    assert 'type="file"' not in html
                if path == "/privacy":
                    assert retention in html
                    assert ("12 小时" if suffix else "12 hours") in html
                if path == "/contact":
                    assert 'href="mailto:hi@inkcap.test"' in html.split("</main>")[0]
        for reason in ("timeout", "locked", "invalid", "unavailable", "unreadable", "pages", "size", "oversized"):
            payload = {"event": "local_failed", "reason": reason, "filename": "private.pdf"}
            assert client.post("/api/events", json=payload).status_code == 204
        assert client.post("/api/events", json={"event": "local_failed"}).status_code == 204
        assert client.post("/api/events", json={"event": "local_failed", "reason": "private.pdf"}).status_code == 422
        db = sqlite3.connect(settings.db_path)
        try:
            rows = db.execute("SELECT meta_json FROM funnel_events WHERE event_type='local_failed'").fetchall()
        finally:
            db.close()
        assert len(rows) == 9 and all("private.pdf" not in row[0] for row in rows)
        assert sum(json.loads(row[0]).get("reason") == "timeout" for row in rows) == 1


def test_localized_sitemap_and_issue_links(tmp_path):
    import xml.etree.ElementTree as ET
    from app.i18n import SEO_COPY

    with TestClient(create_app(settings=_make_settings(tmp_path))) as client:
        root = ET.fromstring(client.get("/sitemap.xml").raise_for_status().content)
        urls = {item.findtext("{*}loc"): item.findtext("{*}lastmod") for item in root}
        paths = ["/", "/pricing", "/privacy", "/terms", "/about", "/contact", "/universities",
                 *("/" + key for key in SEO_COPY["en"])]
        assert len(root) == len(urls) == 2 * len(paths)
        for path in paths:
            en = "https://inkcap.test" + path
            zh = en + "?lang=zh"
            for url in (en, zh):
                assert url in urls
                client.cookies.clear()
                html = client.get(url).raise_for_status().text
                assert f'rel="canonical" href="{url}"' in html
                for language, target in (("en", en), ("zh-CN", zh), ("x-default", en)):
                    assert f'hreflang="{language}" href="{target}"' in html
                if path == "/":
                    links = html.split('<nav class="issue-links"', 1)[1].split("</nav>", 1)[0]
                    assert links.count("<a ") == 23
                    assert links.count("?lang=zh") == (23 if url == zh else 0)
                    assert 'href="/canva-to-ingramspark-pdf-checker' in links
                    assert 'href="/bookvault-pdf-size-checker' in links
                    assert 'href="/ingramspark-black-text-checker' in links
                    assert 'href="/ingramspark-cover-size-checker' in links
                    for slug in (
                        "kdp-bleed-calculator", "pdf-font-embedding-checker", "pdf-dpi-checker",
                        "pdf-to-pdf-x-1a-converter", "pdf-cmyk-checker", "pdf-page-size-checker",
                        "research-poster-size-checker", "split-pdf-spreads",
                    ):
                        assert f'href="/{slug}' in links
                        academic = slug in ("research-poster-size-checker", "pdf-page-size-checker", "split-pdf-spreads")
                        expected = "2026-12-31" if slug == "pdf-dpi-checker" else ("2026-12-27" if academic else "2026-12-26")
                        assert urls[url.split("?")[0] + slug + ("?lang=zh" if url == zh else "")] == expected
                if path in ("/", "/kdp-cover-size-checker"):
                    assert urls[url] == ("2026-12-27" if path == "/" else "2026-12-26")
        assert "hreflang=" not in client.get("/redeem").text


def test_localized_tool_discovery_and_bleed_chart(tmp_path):
    import re
    from decimal import Decimal

    from app.i18n import SEO_COPY

    with TestClient(create_app(settings=_make_settings(tmp_path))) as client:
        for lang, suffix in (("en", ""), ("zh", "?lang=zh")):
            pages = SEO_COPY[lang]
            tools = {f"/{s}{suffix}" for s, entry in pages.items() if entry.get("tool")}
            home = client.get("/" + suffix).raise_for_status().text
            for slug, entry in pages.items():
                url = f"/{slug}{suffix}"
                assert f'href="{url}"' in home
                if not entry.get("tool"):
                    page = client.get(url).raise_for_status().text
                    nav = page.split('<nav class="next-checks"', 1)[1].split("</nav>", 1)[0]
                    links = re.findall(r'href="([^"]+)"', nav)
                    assert 2 <= len(links) <= 3 and set(links) <= tools
            page = client.get("/kdp-bleed-calculator" + suffix).raise_for_status().text
            chart = page.split('id="bleed-chart"', 1)[1].split("</table>", 1)[0]
            rows = re.findall(r'<th scope="row">([^<]+)</th>\s*<td>([^<]+)</td>\s*<td>([^<]+)</td>', chart)
            assert len(rows) == 16
            for trim, inches, mm in rows:
                w, h = map(Decimal, trim.split(" × "))
                expected = [w + Decimal("0.125"), h + Decimal("0.25")]
                assert list(map(Decimal, inches.split(" × "))) == expected
                assert list(map(Decimal, mm.split(" × "))) == [n * Decimal("25.4") for n in expected]


def test_page_color_signals(tmp_path):
    from app.color_scan import scan_colors

    path = tmp_path / "signals.pdf"
    with pikepdf.Pdf.new() as pdf:
        def sheet(data):
            p = pdf.add_blank_page()
            p.Contents = pdf.make_stream(data)
            return p

        sheet(b"0 1 1 0 k 10 10 20 20 re f")
        sheet(b"0.2 G 10 10 20 20 re S")
        sheet(b"0 1 0 rg 10 10 20 20 re f 1 1 0 0 K 10 10 20 20 re S")
        sheet(b"")
        profile = pdf.make_stream(bytes(16) + b"RGB ")
        profile.N = 3
        page = sheet(b"/Photo Do")
        photo = pdf.make_stream(b"\0\0\0")
        photo.Subtype = pikepdf.Name.Image
        photo.ColorSpace = pikepdf.Array([pikepdf.Name.ICCBased, profile])
        page.Resources.XObject = pikepdf.Dictionary(Photo=photo)
        page = sheet(b"/Inside Do")
        form = pdf.make_stream(b"0.1 0.4 0.8 rg")
        form.Subtype = pikepdf.Name.Form
        page.Resources.XObject = pikepdf.Dictionary(Inside=form)
        lab = pdf.make_stream(bytes(16) + b"Lab ")
        lab.N = 3
        page = sheet(b"/LabProfile cs")
        page.Resources.ColorSpace = pikepdf.Dictionary(LabProfile=pikepdf.Array([pikepdf.Name.ICCBased, lab]))
        pdf.save(path)
    assert scan_colors(path) == {"CMYK": [1, 3], "Gray": [2], "RGB": [3, 5, 6],
                                 "Mixed": [3], "Unknown": [4], "ICC": [5, 7], "Lab": [7]}


def test_page_editor_print_copies(tmp_path):
    """Verify real downloads with two independent readers and no upload endpoint."""
    import fitz
    from urllib.parse import urlsplit
    pw = pytest.importorskip("playwright.sync_api")
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client, pw.sync_playwright() as runtime:
        if not Path(runtime.chromium.executable_path).exists():
            pytest.skip("Chromium is not installed")
        browser = runtime.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.set_default_timeout(8000)
            unexpected, errors = [], []
            page.on("pageerror", lambda exc: errors.append(str(exc)[:120]))

            def respond(route):
                req = route.request
                url = urlsplit(req.url)
                if url.netloc != "inkcap.test" or req.method != "GET" or "private-marker" in req.url:
                    unexpected.append(url.path)
                    route.abort()
                    return
                res = client.get(req.url)
                route.fulfill(status=res.status_code, body=res.content, content_type=res.headers["content-type"])

            page.context.route("**/*", respond)

            def load(data):
                page.set_input_files("#ed-file", dict(name="private-marker.pdf",
                                     mimeType="application/pdf", buffer=data))

            def ready():
                page.locator("#ed-save:enabled").wait_for()
                assert page.is_hidden("#ed-start") and page.locator("#ed-preview canvas").first.is_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

            def download():
                ready()
                with page.expect_download() as transfer:
                    page.click("#ed-save")
                target = tmp_path / transfer.value.suggested_filename
                transfer.value.save_as(target)
                with pikepdf.open(target) as pdf:
                    assert not pdf.check_pdf_syntax()
                assert page.is_visible("#ed-next")
                sample = page.inner_text("#ed-name") in ("TIDELINES.pdf", "TIDELINES-A3.pdf")
                assert page.is_visible("#ed-own") == sample
                assert page.is_visible("#ed-check") != sample
                assert page.inner_text("#ed-output")
                if not sample:
                    path = "pdf-dpi-checker" if "make-pdf-pages" in page.url else ""
                    suffix = "?lang=zh" if "lang=zh" in page.url else ""
                    assert page.get_attribute("#ed-check a", "href") == f"/{path}{suffix}#preflight-tool"
                return fitz.open(target)

            page.goto("https://inkcap.test/make-pdf-pages-same-size")
            load(b"not a PDF")
            page.locator("#ed-status.error").wait_for()
            assert page.is_hidden("#ed-work")
            with fitz.open() as src:
                for width, height in [(432,648), (612,792), (432,648)]:
                    sheet = src.new_page(width=width, height=height)
                    sheet.insert_text((30,70), "private-marker")
                load(src.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="test", user_pw="test"))
                page.locator("#ed-status.error").wait_for()
                assert page.is_hidden("#ed-work")
                load(src.tobytes())
            ready()
            assert page.input_value("#ed-page") == "1" and page.is_hidden("#ed-custom")
            assert "70.59%" in page.inner_text("#ed-detail") and "425" in page.inner_text("#ed-detail")
            with download() as doc:
                assert len(doc) == 3 and all(p.rect == fitz.Rect(0,0,432,648) for p in doc)
                assert all("private-marker" in p.get_text() for p in doc)
                rect = doc[1].search_for("private-marker")[0]
                assert abs(rect.x0 - 30*432/612) < .02 and rect.y0 > 80
            page.select_option("#ed-size", "custom")
            page.fill("#ed-w", "0")
            assert page.is_disabled("#ed-save") and page.is_hidden("#ed-next")
            page.fill("#ed-w", "210")
            with download() as doc:
                assert abs(doc[0].rect.width - 210*72/25.4) < .01
            page.click("#ed-reset")
            assert page.is_hidden("#ed-work") and not page.locator("#ed-preview canvas").count()

            # A real two-page production sample with live text, images and graphics.
            page.set_input_files("#ed-file", ROOT / "app/static/layer-study-source.pdf")
            ready()
            page.select_option("#ed-size", "215.9,279.4")
            page.select_option("#ed-fit", "shrink")
            with fitz.open(ROOT / "app/static/layer-study-source.pdf") as original, download() as doc:
                assert len(doc) == len(original) == 2
                for i, sheet in enumerate(doc):
                    assert sheet.rect == fitz.Rect(0,0,612,792)
                    assert sheet.get_text().strip() == original[i].get_text().strip()
                    assert len(sheet.get_images()) == len(original[i].get_images()) > 0
                    # Centering a 432 × 648 pt original on Letter adds 90 pt and 72 pt.
                    center = sheet.get_pixmap(clip=fitz.Rect(90,72,522,720))
                    assert hashlib.sha256(center.samples).digest() == hashlib.sha256(original[i].get_pixmap().samples).digest()

            page.goto("https://inkcap.test/remove-crop-marks-from-pdf?lang=zh")
            page.click("#ed-demo")
            ready()
            assert page.input_value("#ed-box") == "bleed" and page.is_hidden("#ed-custom")
            with download() as doc:
                assert doc[0].rect == fitz.Rect(0,0,450,666)
                assert doc[0].trimbox == fitz.Rect(9,9,441,657)
                assert "TIDELINES" in doc[0].get_text()
            page.select_option("#ed-box", "trim")
            with download() as doc:
                assert doc[0].rect == fitz.Rect(0,0,432,648)
            page.click("#ed-reset")
            with fitz.open() as src:
                sheet = src.new_page(width=504, height=720)
                sheet.draw_rect((0,0,504,720), fill=(0,0,0))
                sheet.draw_rect((35,35,469,685), color=None, fill=(1,1,1))
                sheet.insert_text((70,100), "retained")
                load(src.tobytes())
            page.locator("#ed-status.error").wait_for()
            assert page.input_value("#ed-box") == "manual" and page.is_disabled("#ed-save")
            page.fill("#ed-l", "190")
            assert page.is_disabled("#ed-save")
            for edge in "lrtb":
                page.fill("#ed-"+edge, "12.7")
            with download() as doc:
                assert doc[0].rect == fitz.Rect(0,0,432,648)
                pix = doc[0].get_pixmap()
                for x,y in [(0,0), (431,0), (0,647), (431,647)]:
                    assert min(pix.pixel(x,y)) == 255
                assert "retained" in doc[0].get_text()

            page.goto("https://inkcap.test/split-pdf-spreads?lang=en")
            page.click("#ed-a3")
            page.locator("#ed-another").wait_for()
            assert page.inner_text("#ed-save") == "Download sample PDF"
            with download() as a3:
                assert len(a3) == 2
                for half in a3:
                    assert half.rect.width * 25.4 / 72 == pytest.approx(210, abs=.01)
                    assert half.rect.height * 25.4 / 72 == pytest.approx(297, abs=.01)
            page.click("#ed-reset")
            with fitz.open() as src:
                for title in ["Front", "Inside", "Back"]:
                    sheet = src.new_page(width=760, height=544)
                    sheet.insert_text((60,80), title+" West")
                    sheet.insert_text((440,80), title+" East")
                    sheet.set_cropbox(fitz.Rect(20,20,740,524))
                load(src.tobytes())
            ready()
            page.check("#ed-first")
            page.check("#ed-last")
            page.select_option("#ed-page", "1")
            page.select_option("#ed-order", "rtl")
            page.fill("#ed-overlap", "2.54")
            with download() as doc:
                assert len(doc) == 4 and doc[0].rect.width == doc[3].rect.width == 720
                assert abs(doc[1].rect.width - 367.2) < .01 and abs(doc[1].trimbox.width - 360) < .01
                assert "East" in doc[1].get_text() and "West" not in doc[1].get_text()
                assert "West" in doc[2].get_text() and "East" not in doc[2].get_text()
            page.click("#ed-reset")
            with fitz.open() as src:
                for angle in (90,270):
                    sheet = src.new_page(width=360,height=720)
                    sheet.insert_text((45,80), "Top")
                    sheet.insert_text((45,500), "Bottom")
                    sheet.set_rotation(angle)
                load(src.tobytes())
            with download() as doc:
                assert len(doc) == 4 and all(p.rect == fitz.Rect(0,0,360,360) for p in doc)
                assert [p.get_text().strip() for p in doc] == ["Bottom","Top","Top","Bottom"]
            assert not errors and not unexpected
        finally:
            browser.close()


def test_ingram_cover_local_comparison(tmp_path):
    import io
    from urllib.parse import urlsplit
    pw = pytest.importorskip("playwright.sync_api")
    path = "/ingramspark-cover-size-checker"

    def document(width=23, *, angle=0, crop=False, boxes=False, locked=False, pages=1):
        with pikepdf.Pdf.new() as pdf:
            for _ in range(pages):
                sheet = pdf.add_blank_page(page_size=(width * 72, 1044))
                sheet.obj.Rotate = angle
                if crop:
                    sheet.obj.CropBox = [9, 9, 1647, 1035]
                if boxes:
                    sheet.obj.TrimBox = [9, 9, 1647, 1035]
                    sheet.obj.BleedBox = [0, 0, 1656, 1044]
            buf = io.BytesIO()
            pdf.save(buf, encryption=pikepdf.Encryption(owner="owner", user="reader") if locked else False)
            return dict(name="local-test.pdf", mimeType="application/pdf", buffer=buf.getvalue())

    with TestClient(create_app(settings=_make_settings(tmp_path))) as client, pw.sync_playwright() as runtime:
        for suffix in ("", "?lang=zh"):
            for parent in ("/", "/ingramspark-pdf-rejection-checker", "/canva-to-pdf-x-1a-2001", "/pdf-page-size-checker"):
                assert f'href="{path}{suffix}"' in client.get(parent + suffix).text
        client.cookies.clear()
        browser = runtime.chromium.launch()
        errors = []
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.set_default_timeout(6000)
            page.on("pageerror", lambda err: errors.append(str(err)[:120]))

            def respond(route):
                req = route.request
                url = urlsplit(req.url)
                if url.netloc != "inkcap.test" or req.method != "GET" or "local-test" in req.url:
                    errors.append(req.method + " " + url.path[:60])
                    return route.abort()
                res = client.get(url.path + ("?" + url.query if url.query else ""))
                route.fulfill(body=res.content, content_type=res.headers["content-type"], status=res.status_code)

            page.context.route("**/*", respond)
            page.goto("https://inkcap.test" + path)
            page.click("#ic-example")
            assert "-0.125 in" in page.inner_text("#ic-readings")
            page.select_option("#ic-unit", "mm")
            assert "-3.18 mm" in page.inner_text("#ic-readings")
            page.select_option("#ic-unit", "in")
            page.fill("#ic-width", "21")
            assert page.input_value("#ic-height") == ""
            assert "MediaBox" not in page.inner_text("#ic-readings")
            page.click("#ic-spine summary")
            page.fill("#ic-spine-art", "0.625")
            page.click("#ic-spine summary")
            page.set_input_files("#ic-reference-file", document())
            page.locator("#ic-confirm").wait_for()
            page.set_input_files("#ic-cover-file", document(boxes=True))
            page.locator("#ic-file-note").filter(has_text="local-test").wait_for()
            assert page.input_value("#ic-spine-art") == "0.625"
            page.click("#ic-spine summary")
            page.fill("#ic-spine-ref", "0.625")
            page.click("#ic-spine summary")
            assert page.is_hidden("#ic-next")
            page.check("#ic-confirm")
            assert page.is_visible("#ic-next")
            assert "0.125 / 0.125 / 0.125 / 0.125" in page.inner_text("#ic-readings")
            page.click("#ic-spine summary")
            page.fill("#ic-spine-ref", "0.625")
            page.fill("#ic-spine-art", "0.5")
            assert page.is_hidden("#ic-next") and "Spine widths differ" in page.inner_text("#ic-review")
            page.fill("#ic-spine-art", "0.625")
            assert page.is_visible("#ic-next")
            page.fill("#ic-width", "22")
            assert not page.is_checked("#ic-confirm") and page.is_hidden("#ic-next")
            page.fill("#ic-width", "23")
            page.check("#ic-confirm")
            page.fill("#ic-spine-ref", "")
            page.fill("#ic-spine-art", "")
            for data, msg in [(document(angle=90), "Rotation"), (document(crop=True), "CropBox"),
                              (document(22.875), "Page size differs"), (document(pages=2), "single-page PDF"),
                              (document(locked=True), "unlocked PDF"),
                              (dict(name="bad.pdf", mimeType="application/pdf", buffer=b"bad"), "Could not read")]:
                page.set_input_files("#ic-cover-file", data)
                page.locator("#ic-review,#ic-state,#ic-file-note").filter(has_text=msg).wait_for()
                assert page.is_hidden("#ic-next")
            page.set_input_files("#ic-reference-file", document(crop=True))
            page.locator("#ic-ref-note").filter(has_text="manually").wait_for()
            assert page.input_value("#ic-width") == ""
            page.click("#ic-reset")
            assert not page.inner_text("#ic-readings")
            page.goto("https://inkcap.test" + path + "?lang=zh")
            page.click("#ic-example")
            assert "尺寸不符" in page.inner_text("#ic-state")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not errors
        finally:
            browser.close()


def test_print_tools_in_browser(tmp_path):
    """Use real PDF bytes and the free inspection endpoint, without external requests."""
    import fitz
    from urllib.parse import urlsplit
    pw = pytest.importorskip("playwright.sync_api")
    with fitz.open() as doc:
        sheet = doc.new_page(width=432, height=648)
        sheet.insert_text((45, 70), "Font check", fontname="helv")
        image = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 300, 150), False)
        image.clear_with(150)
        sheet.insert_image(fitz.Rect(30, 90, 174, 162), pixmap=image)
        sample = dict(name="tool-test.pdf", mimeType="application/pdf", buffer=doc.tobytes())
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client, pw.sync_playwright() as runtime:
        if not Path(runtime.chromium.executable_path).exists():
            pytest.skip("Chromium is not installed")
        browser = runtime.chromium.launch()
        uploads, errors = [], []
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.set_default_timeout(10000)
            page.on("pageerror", lambda exc: errors.append(str(exc)[:120]))

            def respond(route):
                req = route.request
                url = urlsplit(req.url)
                assert url.netloc == "inkcap.test"
                if req.method == "GET":
                    response = client.get(req.url)
                elif url.path == "/api/inspect":
                    uploads.append(url.path)
                    response = client.post(url.path, content=req.post_data_buffer,
                                           headers={"Content-Type": req.headers["content-type"]})
                else:
                    assert url.path == "/api/events"
                    route.fulfill(status=204)
                    return
                route.fulfill(status=response.status_code, body=response.content,
                              content_type=response.headers["content-type"])

            page.context.route("**/*", respond)
            page.goto("https://inkcap.test/kdp-bleed-calculator")
            assert page.inner_text("#bleed-output") == "6.125 × 9.25 in"
            assert page.inner_text("#bleed-mm") == "155.575 × 234.95 mm"
            page.select_option("#bleed-trim", "8.5x11")
            assert page.inner_text("#bleed-output") == "8.625 × 11.25 in"
            page.select_option("#bleed-trim", "6x9")
            page.select_option("#bleed-mode", "none")
            page.set_input_files("#pdf-input", sample)
            assert "Page 1 size matches" in page.inner_text(".interior-comparison")
            page.goto("https://inkcap.test/pdf-page-size-checker")
            page.set_input_files("#pdf-input", dict(name="bad.pdf", mimeType="application/pdf", buffer=b"bad"))
            page.locator("#local-result .local-warning").wait_for()
            assert not page.is_visible("#local-upload")
            page.click("#local-close")
            page.set_input_files("#pdf-input", sample)
            assert "0/1" in page.inner_text("#local-result .paper-review p")
            dims = page.inner_text(".paper-groups")
            assert "432 × 648 pt" in dims and "152.4 × 228.6 mm" in dims
            page.click("#local-close")
            page.click(".paper-demo summary")
            assert "2/3" in page.inner_text(".paper-demo .paper-review p")
            assert page.locator(".paper-leaf.mismatch").count() == 1
            page.select_option(".paper-demo [data-orientation]", "portrait")
            assert "1/3" in page.inner_text(".paper-demo .paper-review p")
            assert page.locator(".paper-leaf.mismatch").count() == 2
            assert "1/3" in page.inner_text("#thesis-result")
            with page.expect_file_chooser() as choose:
                page.click(".paper-demo button")
            choose.value.set_files(sample)
            page.locator("#local-result .paper-review").wait_for()
            assert page.input_value("#local-result [data-orientation]") == "portrait"
            page.click("#local-close")
            page.goto("https://inkcap.test/research-poster-size-checker")
            assert page.inner_text("#po-scale") == "200%"
            assert page.inner_text("#po-resolution") == "150"
            page.click("#po-native")
            assert page.inner_text("#po-scale") == "100%"
            assert page.inner_text("#po-resolution") == "300"
            page.click("#po-reset")
            page.set_input_files("#po-file", sample)
            page.locator("#po-canvas").wait_for()
            assert page.inner_text("#po-original") == "6 × 9 in"
            assert page.inner_text("#po-resolution") == "—"
            page.select_option("#po-size", "48,72")
            assert page.is_visible("#po-width.warn")
            page.fill("#po-w", "0")
            assert page.is_hidden("#po-paper")
            page.click("#po-reset")
            assert page.is_visible("#po-example")
            assert not uploads
            page.goto("https://inkcap.test/canva-300-dpi-checker")
            assert page.inner_text("#dpi-result") == "200 DPI"
            page.select_option("#dpi-unit", "25.4")
            assert page.input_value("#dpi-w") == "152.4"
            page.fill("#dpi-x", "0")
            assert page.inner_text("#dpi-result") == "—"
            page.fill("#dpi-x", "")
            page.fill("#dpi-y", "")
            assert "1800 × 2700" in page.inner_text("#dpi-target")
            page.goto("https://inkcap.test/ingramspark-low-resolution-images")
            page.fill("#notice-input", "INTERIOR: LOW RESOLUTION IMAGES IN FILE")
            page.click("#notice-analyze")
            assert "Resolution" in page.inner_text("#notice-result")
            assert not uploads
            for slug, name in (("pdf-font-embedding-checker", "Helvetica"), ("pdf-dpi-checker", "150 DPI"),
                                ("pdf-cmyk-checker", "RGB"), ("canva-pdf-to-cmyk", "RGB"),
                                ("pdf-to-pdf-x-1a-converter", "Output intent")):
                page.goto("https://inkcap.test/" + slug)
                before = len(uploads)
                page.set_input_files("#pdf-input", sample)
                page.locator("#local-upload").wait_for()
                assert len(uploads) == before
                page.click("#local-upload")
                page.locator("#focus-scan").wait_for()
                assert len(uploads) == before + 1
                assert name in page.inner_text("#focus-items")
                if slug == "pdf-dpi-checker":
                    assert "600 × 300 px" in page.inner_text("#focus-items")
                if slug in ("pdf-cmyk-checker", "canva-pdf-to-cmyk"):
                    assert page.locator("#focus-items li").filter(has_text="RGB").locator("strong").inner_text() == "Page 1"
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not errors, errors[:1]
        finally:
            browser.close()


def test_kdp_cover_checker_routes(tmp_path):
    path = "/kdp-cover-size-checker"
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client:
        assert client.get("/sitemap.xml").text.count(path + "</loc>") == 1
        assert path in client.get("/llms.txt").text
        assert upload_touch(json.dumps({"landing": path}))["landing"] == path
        for lang, label in (("en", "Interior pages"), ("zh", "内页总页数")):
            home = client.get(f"/?lang={lang}").text
            suffix = "?lang=zh" if lang == "zh" else ""
            assert f'href="{path}{suffix}"' in home and 'id="kdp-cover"' not in home
            page = client.get(f"{path}?lang={lang}").raise_for_status().text
            assert f'rel="canonical" href="https://inkcap.test{path}{suffix}"' in page
            assert 'defaultPreset: "no_bleed_cmyk"' in page
            assert page.index('id="kdp-cover"') < page.index('id="upload-panel"')
            assert label in page and "12.7004" in page and "FAQPage" in page
            assert "kdp.amazon.com/en_US/cover-calculator" in page
            assert 'id="cover-target"' in page and 'id="local-check"' in page


def test_mixam_ink_checker_uses_own_guidance_and_keeps_technical_preset(tmp_path):
    path = "/mixam-ink-coverage-checker"
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client:
        assert client.get("/sitemap.xml").text.count(path + "</loc>") == 1
        assert path in client.get("/llms.txt").text
        for lang, label in (("en", "Find pages above 250%"), ("zh", "峰值超过 250%")):
            suffix = "?lang=zh" if lang == "zh" else ""
            assert f'href="{path}{suffix}"' in client.get(f"/?lang={lang}").text
            page = client.get(f"{path}?lang={lang}").text
            assert f'rel="canonical" href="https://inkcap.test{path}{suffix}"' in page
            assert 'defaultPreset: "no_bleed_cmyk"' in page
            assert page.index('id="mixam-ink"') < page.index('id="upload-panel"')
            assert 'id="mixam-report"' in page and label in page
            assert "150%" in page and "240%" in page and "mixam.com/support/ink" in page
            assert "FAQPage" in page
        assert 'id="mixam-ink"' not in client.get("/drivethrurpg-ink-coverage-checker").text
        assert upload_touch(json.dumps({"landing": path}))["landing"] == path


def test_lulu_bleed_checker_routes_and_attribution(tmp_path):
    path = "/lulu-white-bleed-margin-checker"
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client:
        assert client.get("/sitemap.xml").text.count(path + "</loc>") == 1
        assert path in client.get("/llms.txt").text
        for lang, label in (("en", "Compare page 1"), ("zh", "非敏感内页")):
            suffix = "?lang=zh" if lang == "zh" else ""
            assert f'href="{path}{suffix}"' in client.get(f"/?lang={lang}").text
            page = client.get(f"{path}?lang={lang}").text
            assert f'rel="canonical" href="https://inkcap.test{path}{suffix}"' in page
            assert 'defaultPreset: "no_bleed_cmyk"' in page
            assert page.index('id="lulu-size"') < page.index('id="upload-panel"')
            assert 'id="lulu-report"' in page and label in page
            assert "6.25 × 9.25" in page and "help.lulu.com" in page
            assert "FAQPage" in page
        assert 'id="lulu-size"' not in client.get("/").text
        assert upload_touch(json.dumps({"landing": path}))["landing"] == path


def test_map_proof_and_lulu_warning_paths(tmp_path):
    from app.i18n import SEO_COPY

    with TestClient(create_app(settings=_make_settings(tmp_path))) as client:
        for suffix in ("", "?lang=zh"):
            client.cookies.clear()
            atlas = client.get("/drivethrurpg-ink-coverage-checker" + suffix).raise_for_status().text
            assert atlas.count('id="show-ink"') == 1
            assert "309.8%" in atlas and "226.3%" in atlas
            for asset in ("atlas-before.jpg", "atlas-after.jpg", "atlas-mask.png"):
                assert client.get("/static/print-study/" + asset).raise_for_status().content
            lulu = client.get("/lulu-white-bleed-margin-checker" + suffix).raise_for_status().text
            target = "/flatten-pdf-transparency-keep-text" + suffix
            assert f'href="{target}#lulu-transparency"' in lulu
            warning = client.get(target).raise_for_status().text
            assert warning.count('id="lulu-transparency"') == 1
            assert warning.count('name="lulu-proof"') == 3
            assert ("无需付费修复" if suffix else "does not require a paid fix") in warning
            assert 'href="#study-title"' in warning
            for slug, html in [("ingramspark-black-text-checker", atlas), ("pdf-dpi-checker", atlas),
                               ("lulu-white-bleed-margin-checker", warning), ("pdf-font-embedding-checker", warning)]:
                assert slug in SEO_COPY["en"] and f'href="/{slug}{suffix}"' in html
            assert 'id="map-ink"' not in warning and 'id="lulu-transparency"' not in atlas


def test_drivethru_ink_checker_keeps_dimensions_and_tracks_landing(tmp_path):
    path = "/drivethrurpg-ink-coverage-checker"
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client:
        assert client.get("/sitemap.xml").text.count(path + "</loc>") == 1
        assert path in client.get("/llms.txt").text
        for lang, prompt in (("en", "Drop a map"), ("zh", "拖入一页")):
            suffix = "?lang=zh" if lang == "zh" else ""
            assert f'href="{path}{suffix}"' in client.get(f"/?lang={lang}").text
            page = client.get(f"{path}?lang={lang}").text
            assert f'rel="canonical" href="https://inkcap.test{path}{suffix}"' in page
            assert 'defaultPreset: "no_bleed_cmyk"' in page
            assert prompt in page and "240%" in page
            assert "help.drivethrupartners.com" in page
            assert page.index('id="upload-panel"') < page.index('id="notice-panel"')
        assert upload_touch(json.dumps({"landing": path}))["landing"] == path


def test_ingram_rejection_checker_starts_with_notice_and_keeps_attribution(tmp_path):
    path = "/ingramspark-pdf-rejection-checker"
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client:
        assert path in client.get("/sitemap.xml").text
        assert path in client.get("/llms.txt").text
        home = client.get("/").text
        assert f'href="{path}"' in home
        assert home.index('id="upload-panel"') < home.index('id="notice-panel"')
        assert 'open data-ingram' not in home
        for lang in ("en", "zh"):
            page = client.get(f"{path}?lang={lang}").text
            suffix = "?lang=zh" if lang == "zh" else ""
            assert f'rel="canonical" href="https://inkcap.test{path}{suffix}"' in page
            assert 'id="notice-panel" open data-ingram' in page
            assert page.count('id="notice-input"') == page.count('id="pdf-input"') == 1
            assert page.index('id="notice-input"') < page.index('id="upload-panel"')
            assert 'value="ingram" selected' in page
        assert upload_touch(json.dumps({"landing": path}))["landing"] == path


def test_canva_export_guide_and_free_preview(tmp_path):
    """The Canva guide keeps its landing URL and runs the existing PDF/X check."""
    from app.i18n import SEO_COPY
    slug = "canva-to-pdf-x-1a-2001"
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client:
        for lang, suffix in (("en", ""), ("zh", "?lang=zh")):
            client.cookies.clear()
            page = client.get("/" + slug + suffix).raise_for_status().text
            assert f'rel="canonical" href="https://inkcap.test/{slug}{suffix}"' in page
            assert SEO_COPY[lang][slug]["default_preset"] == "no_bleed_cmyk"
            assert page.count('id="try-sample"') == page.count('id="local-upload"') == 1
            assert 'data-tool="pdfx"' in page and 'data-check="pdfx"' in page
            assert 'id="preview-button"' in page and 'href="#canva-export"' in page
            assert page.index('id="canva-export"') < page.index('class="next-checks"')
            assert "PDF Print" in page and "5 → 0" in page and "24 → 0" in page
            assert "297 × 210 mm" in page and "TIDELINES" not in page.split('class="print-example">')[1].split("</aside>")[0]
            for link in ("remove-crop-marks-from-pdf", "pdf-page-size-checker"):
                assert f'href="/{link}{suffix}"' in page
            assert "/samples/real_canva" not in page
            assert ('id="canva-print-paths"' in page) == (lang == "en")
            if lang == "en":
                paths = page.split('id="canva-print-paths"')[1].split("</div>")[0]
                assert 'href="/canva-kdp-alternating-bleed-zero-gutter"' in paths
                assert 'href="/kdp-cover-size-checker"' in paths
            other = client.get("/pdf-to-pdf-x-1a-converter" + suffix).raise_for_status().text
            assert "TIDELINES" in other and 'id="canva-export"' not in other


def test_print_guides_match_visible_faqs_and_link_to_each_other(tmp_path):
    import html
    import re

    paths = ["fix-ingramspark-240-ink-limit", "canva-to-pdf-x-1a-2001",
             "fix-ingramspark-icc-profile-rejected", "free-ingramspark-pdf-preflight-checker"]
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client:
        for lang in ("en", "zh"):
            for slug in [*paths, "ingramspark-pdf-rejection-checker", "drivethrurpg-ink-coverage-checker",
                         "inkcap-vs-printpdfx", "flatten-pdf-transparency-keep-text", "canva-pdf-to-cmyk"]:
                response = client.get(f"/{slug}?lang={lang}")
                assert response.status_code == 200
                page = response.text
                if slug in paths:
                    assert "file-creation-guide.pdf" in page and "error-quote" not in page
                    guides = page.split('<nav class="seo-explain" ')[1].split("</nav>")[0]
                    for target in paths:
                        suffix = "?lang=zh" if lang == "zh" else ""
                        assert (f'href="/{target}{suffix}"' in guides) == (target != slug)
                data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)[1])
                faq = next(node for node in data["@graph"] if node["@type"] == "FAQPage")
                visible = html.unescape(page.split("</head>")[1])
                assert len(faq["mainEntity"]) >= 2
                for item in faq["mainEntity"]:
                    assert item["name"] in visible and item["acceptedAnswer"]["text"] in visible
                if "icc-profile" in slug:
                    assert "pdf contains icc color profiles" in visible.lower()
                    if lang == "en":
                        assert "<title>Fix IngramSpark’s “PDF Contains ICC Color Profiles” Error</title>" in page
                        assert "<h1>Find ICC profiles in your IngramSpark PDF</h1>" in visible
                        assert 'name="description" content="Still seeing an IngramSpark ICC error after exporting in CMYK?' in page
                        hero = visible.split('id="preflight-tool"', 1)[0]
                        assert 'href="#preflight-tool">Check My PDF for Free</a>' in hero
                        assert "Preview a converted page for free if eligible" in hero
                        assert "Optional PDF/X-1a conversion" in hero
                        assert "Open Technical scan" in hero
                        assert visible.count("Open Technical scan") == 1
                if lang == "en" and slug == "free-ingramspark-pdf-preflight-checker":
                    assert "<title>Free IngramSpark PDF Checker for Covers and Interiors</title>" in page
                    assert "<h1>Free IngramSpark PDF preflight checker</h1>" in visible
                    assert "Check the cover and interior as separate PDFs." in visible
                    assert 'name="description" content="Check an IngramSpark cover or interior PDF for ink over 240%' in page
                if lang == "en" and slug == "canva-to-pdf-x-1a-2001":
                    assert "<title>Canva PDF Print to PDF/X-1a:2001 | Free Check &amp; Preview</title>" in page
                    assert "<h1>Convert Canva PDF Print to PDF/X-1a:2001</h1>" in visible
                    assert 'name="description" content="Does your printer require PDF/X-1a?' in page
                    assert "Free check · One-page preview if eligible" in visible
                if lang != "en" or "icc-profile" not in slug:
                    assert "Check My PDF for Free" not in visible
                if lang == "en" and slug in (paths[2], paths[3]):
                    assert "IngramSpark" in page.split("<title>")[1].split("</title>")[0]
                    assert "Technical scan" in visible
                    assert "one page" in visible or "one-page PDF" in visible


def test_partial_fix_requires_consent_and_stays_out_of_eligible_metrics(tmp_path):
    def inspect(path, **kw):
        return dict(_fake_inspect_fail(path), low_dpi_images=[
            {"page": 2, "effective_dpi": 200, "severity": "warning"}])

    calls = []

    async def checkout(**kwargs):
        calls.append(kwargs["preset"])
        return CheckoutSession(checkout_id="fixture", checkout_url="https://example.test/fix")

    app = create_app(settings=_make_settings(tmp_path), inspect_fn=inspect, checkout_fn=checkout)
    with TestClient(app) as client:
        job = client.post("/api/inspect", files={"file": ("book.pdf", _make_valid_pdf_bytes())}).json()
        pre = job["pre_inspect"]
        assert set(pre["guidance"].values()) == {"partial"}
        assert not pre["can_auto_fix"] and not pre["critical_dpi"]
        url = f"/api/jobs/{job['job_id']}/checkout"
        headers = {"X-Job-Token": job["token"]}
        body = {"preset": "no_bleed_cmyk", "confirmed": True, "optional_conversion": True}
        assert client.post(url, headers=headers, json=body).status_code == 422
        assert not calls
        body["acknowledged_low_dpi"] = True
        assert client.post(url, headers=headers, json=body).status_code == 200
        app.state.db.log_event("inspect_completed", job_id="pre-upgrade", client_ip_hash="legacy",
                               meta={"passed_strict": False, "can_auto_fix": True})
        metrics = app.state.db.experiment_metrics()
        assert metrics["totals"]["partial"] == metrics["totals"]["partial_checkouts"] == 1
        assert metrics["totals"]["unclassified"] == 1
        assert metrics["unique_eligible_ips"] == metrics["unique_checkout_ips"] == 0


def test_source_and_optional_are_not_repair_candidates():
    from app.service import summarize_issues

    photo = [{"page": 1, "effective_dpi": 100}]
    for extra, expected in [({}, "manual"), ({"object_icc_count": 1}, "partial"),
                            ({"max_tac_pct": 320}, "partial"),
                            ({"unembedded_nonstandard_fonts": ["X"], "object_icc_count": 1}, "manual")]:
        pre = summarize_issues(dict(pdfx_checks_passed=True, low_dpi_images=photo, **extra))
        assert pre["guidance"]["ingram"] == expected
        assert not pre["can_auto_fix"]
    assert not summarize_issues({"pdfx_checks_passed": False})["can_auto_fix"]


def test_checkout_requires_separate_consent_for_critical_dpi_beyond_summary(tmp_path):
    def inspect(path, **kwargs):
        report = _fake_inspect_fail(path)
        report["low_dpi_images"] = [{"page": 2, "effective_dpi": 200, "severity": "warning"}] * 10
        report["low_dpi_images"].append({"page": 1, "effective_dpi": 25, "severity": "critical"})
        return report

    calls = []

    async def checkout(**kwargs):
        calls.append(kwargs["preset"])
        return CheckoutSession(checkout_id="fixture", checkout_url="https://example.test/fix")

    app = create_app(settings=_make_settings(tmp_path), inspect_fn=inspect, checkout_fn=checkout)
    with TestClient(app) as client:
        job = client.post("/api/inspect", files={"file": ("book.pdf", _make_valid_pdf_bytes(2), "application/pdf")}).json()
        assert job["pre_inspect"]["critical_dpi"] == {"page": 1, "dpi": 25, "count": 1}
        url = f"/api/jobs/{job['job_id']}/checkout"
        headers = {"X-Job-Token": job["token"]}
        body = {"preset": "no_bleed_cmyk", "confirmed": True}
        assert client.post(url, headers=headers, json=body).status_code == 422
        assert calls == []
        body["acknowledged_low_dpi"] = True
        assert client.post(url, headers=headers, json=body).status_code == 200
        assert client.post(url, headers=headers, json={"preset": body["preset"]}).status_code == 200
        assert calls == ["no_bleed_cmyk"]


def test_guidance_and_optional_conversion(tmp_path):
    def metadata_only(path, **kwargs):
        return dict(_fake_inspect_pass(path), passed_strict_ingramspark=False, page_count=24,
                    low_dpi_images=[], pdfx_checks_passed=False, pdfx_version=None,
                    errors=["Missing PDF/X declarations."])

    calls = []

    async def checkout(**kwargs):
        calls.append(kwargs["preset"])
        return CheckoutSession(checkout_id="fixture", checkout_url="https://example.test/fix")

    app = create_app(settings=_make_settings(tmp_path, max_pages=30), inspect_fn=metadata_only, checkout_fn=checkout)
    with TestClient(app) as client:
        job = client.post("/api/inspect", files={"file": ("book.pdf", _make_valid_pdf_bytes(24), "application/pdf")}).json()
        assert job["preset"] == "no_bleed_cmyk"
        pre = job["pre_inspect"]
        assert pre["guidance"]["kdp"] == pre["guidance"]["ingram"] == "optional"
        url = f"/api/jobs/{job['job_id']}/checkout"
        h = {"X-Job-Token": job["token"]}
        body = {"preset": "no_bleed_gray", "platform": "kdp"}
        assert client.post(url, headers=h, json=body).status_code == 422
        body["confirmed"] = True
        assert client.post(url, headers=h, json=body).status_code == 422
        assert calls == []
        body["optional_conversion"] = True
        assert client.post(url, headers=h, json=body).status_code == 200
        assert calls == ["no_bleed_gray"]
        assert app.state.db.experiment_metrics()["totals"]["optional_checkouts"] == 1


def test_platform_guidance_and_no_sale_for_clean_or_dpi_only(tmp_path):
    from app.service import summarize_issues
    path = tmp_path / "clean.pdf"
    path.write_bytes(_make_valid_pdf_bytes(1))
    report = dict(_fake_inspect_pass(path), low_dpi_images=[], pdfx_checks_passed=True)
    assert summarize_issues(report)["guidance"]["kdp"] == "clear"
    ink = summarize_issues(dict(report, max_tac_pct=310, passed_strict_ingramspark=False))
    assert ink["guidance"] == dict(kdp="optional", ingram="fixable", other="optional")
    assert summarize_issues(dict(report, unembedded_nonstandard_fonts=["Missing"]))["guidance"]["kdp"] == "manual"
    app = create_app(settings=_make_settings(tmp_path), inspect_fn=lambda p, **kw: report)
    with TestClient(app) as client:
        for photos in ([], [{"page": 1, "effective_dpi": 120}]):
            report["low_dpi_images"] = photos
            j = client.post("/api/inspect", files={"file": ("book.pdf", path.read_bytes(), "application/pdf")}).json()
            assert j["pre_inspect"]["guidance"]["kdp"] == ("manual" if photos else "clear")
            r = client.post(f"/api/jobs/{j['job_id']}/checkout", headers={"X-Job-Token": j["token"]},
                            json={"preset": "no_bleed_cmyk", "confirmed": True, "optional_conversion": True})
            assert r.status_code == 422


def test_colour_sample_has_tagged_artwork_and_live_transparency(tmp_path):
    from app.preview import sample
    import preflight_engine as pe

    path = tmp_path / "colour.pdf"
    sample(path, colour=True)
    report = pe.inspect_pdf(path)
    assert not report.has_pdfx_output_intent
    assert report.object_icc_count > 0 and report.transparency_issue_count > 0
    assert {"ICC", "RGB", "transparency"} <= set(report.tac_pages[1]["flags"])
    with pikepdf.open(path) as pdf:
        image = next(iter(pdf.pages[1].Resources.XObject.items()))[1]
        cs = image.ColorSpace
        assert cs[0] == pikepdf.Name.ICCBased and cs[1].N == 3
        assert cs[1].read_bytes()[36:40] == b"acsp"


def test_sample_scenarios_and_checkout_attribution(tmp_path):
    async def checkout(**kwargs):
        return CheckoutSession(checkout_id="example", checkout_url="https://example.test/order")

    async def proof(path, page, preset):
        return dict(page=page, preset=preset, passed=True)

    app = create_app(settings=_make_settings(tmp_path, rate_limit_per_hour=30),
                     inspect_fn=_fake_inspect_fail, checkout_fn=checkout)
    app.state.service.preview = proof
    with TestClient(app) as client:
        for scenario, page, preset in (("cover", 1, "ingramspark_cover"),
                                       ("interior", 2, "kdp_color_interior"),
                                       ("colour", 2, "no_bleed_cmyk")):
            sample = client.get("/api/sample", params={"scenario": scenario}).json()
            assert sample["scenario"] == scenario
            assert sample["preview"] == dict(page=page, preset=preset, passed=True)
        assert not app.state.db.experiment_metrics()["totals"]
        for campaign in ("preflight", "qa"):
            touch = json.dumps(dict(source="partner06", campaign=campaign, medium="partner", landing="/"))
            job = client.post("/api/inspect", files={"file": ("book.pdf", _make_valid_pdf_bytes(), "application/pdf")},
                              data={"after_sample": "interior", "touch": touch}).json()
            url = f"/api/jobs/{job['job_id']}"
            h = {"X-Job-Token": job["token"]}
            body = dict(preset="no_bleed_gray", platform="kdp", confirmed=True)
            assert client.post(url + "/preview", headers=h, json=body).status_code == 200
            assert client.post(url + "/checkout", headers=h, json=body).status_code == 200
            assert client.post(url + "/checkout", headers=h, json=body).status_code == 200
        metrics = app.state.db.experiment_metrics()
        for field in ("after_sample_inspections", "after_sample_checkouts", "after_preview_checkouts",
                      "fixable_checkouts", "checkouts"):
            assert metrics["totals"][field] == metrics["qa"][field] == 1
            assert metrics["by_channel"][0][field] == 1
        assert not metrics["totals"]["payments"]


def test_view_quality_and_job_funnel(tmp_path):
    import re

    app = create_app(settings=_make_settings(tmp_path), inspect_fn=_fake_inspect_fail)
    db = app.state.db
    with TestClient(app) as client:
        def visit(url="/", agent="Mozilla/5.0"):
            page = client.get(url, headers={"User-Agent": agent})
            touch = json.loads(re.search(r"touch: (\{.*?\}),", page.text)[1])
            return touch

        def event(touch, name):
            r = client.post("/api/events", json={"event": name, "touch": json.dumps(touch)})
            assert r.status_code == 204

        normal = visit()
        idle = visit()
        assert normal["view"] != idle["view"]
        assert "view" not in upload_touch('{"view":"invalid"}')
        for _ in range(2):
            event(normal, "view_engaged")
        event(visit(agent="Googlebot/2.1 private-marker"), "view_engaged")
        for touch in [normal, visit("/?utm_campaign=qa")]:
            event(touch, "file_selected")
            job = client.post("/api/inspect", data={"touch": json.dumps(touch)},
                              files={"file": ("book.pdf", _make_valid_pdf_bytes(2), "application/pdf")}).json()
            for stage in ("checkout_started", "payment_completed", "fix_completed",
                          "download_completed", "delivery_sent", "delivery_sent"):
                db.log_event(stage, job_id=job["job_id"])
        m = db.experiment_metrics()
        assert m["totals"]["page_view"] == 3
        assert m["traffic"]["effective"] == m["traffic"]["unconfirmed"] == 1
        assert m["traffic"]["declared_bot"] == m["traffic"]["suspected"] == 1
        assert m["traffic"]["qa_network_overlap"] == 3
        assert m["by_channel"][0]["suspected"] == m["by_landing"][0]["effective"] == 1
        assert m["qa"]["page_view"] == m["qa"]["payments"] == m["qa"]["deliveries"] == 1
        assert len(m["view_funnel"]) == 9 and set(m["view_funnel"].values()) == {1}
        assert normal["view"] not in json.dumps(m)
        with db.connect() as conn:
            assert not conn.execute("SELECT 1 FROM funnel_events WHERE meta_json LIKE '%private-marker%'").fetchone()


@pytest.mark.parametrize("path", ["/", "/kdp-cover-size-checker"])
def test_local_check_requires_explicit_upload(tmp_path, path):
    """Exercise the real worker offline when Playwright and Chromium are installed."""
    pw = pytest.importorskip("playwright.sync_api")
    from urllib.parse import urlsplit

    posts = []
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client, pw.sync_playwright() as runtime:
        if not Path(runtime.chromium.executable_path).exists():
            pytest.skip("Chromium is not installed")
        browser = runtime.chromium.launch()
        try:
            page = browser.new_page()
            page.set_default_timeout(8000)

            def respond(route):
                req = route.request
                url = urlsplit(req.url)
                assert url.netloc == "inkcap.test" and "private-draft" not in req.url
                if req.method == "POST":
                    posts.append((url.path, req.post_data_buffer or b""))
                    route.fulfill(status=204 if url.path == "/api/events" else 400)
                else:
                    response = client.get(url.path)
                    route.fulfill(body=response.content, content_type=response.headers["content-type"])

            page.context.route("**/*", respond)
            page.goto("https://inkcap.test" + path)
            if path != "/":
                assert page.inner_text("#cover-target") == "—"
                page.click("#cover-example")
                assert "Width short by 0.25 in" in page.inner_text("#cover-analysis")
                assert "0.125 in bleed" in page.inner_text("#cover-analysis")
                assert page.input_value("#cover-mode") == "paper"
                page.click("#cover-apply")
                assert page.inner_text("#cover-target") == "12.75 × 9.25 in"
                assert page.locator("#cover-result").is_hidden()
                assert page.locator("#cover-next").is_hidden()
                for invalid in ("expected cover size 1x2", "expected cover size is 45x20 but submitted file size is 12x9",
                                "expected cover size is 12x9 cm but submitted file size is 10x9 cm"):
                    page.fill("#cover-error", invalid)
                    assert page.locator("#cover-apply").is_hidden()
                page.fill("#cover-error", "Your expected cover size is 12,75 × 9,25 but the submitted file size is 12.50 X 9.25.")
                assert "Check the spine" in page.inner_text("#cover-analysis")
                page.click("#cover-reset")
                assert page.inner_text("#cover-analysis") == ""
                assert page.inner_text("#cover-target") == "12.75 × 9.25 in"
                page.select_option("#cover-mode", "paper")
                page.fill("#cover-pages", "199")
                assert "200" in page.inner_text("#cover-note")
                for stock, width in (("cream", 12.75), ("ground", 12.72), ("premium", 12.7194),
                                     ("standard", 12.7004), ("white", 12.7004)):
                    page.select_option("#cover-stock", stock)
                    assert page.inner_text("#cover-target") == f"{width} × 9.25 in"
                page.select_option("#cover-stock", "standard")
                page.select_option("#cover-trim", "8.27x11.69")
                assert page.inner_text("#cover-target") == "—"
                page.select_option("#cover-mode", "exact")
                page.fill("#cover-width", "12.25")
                page.fill("#cover-height", "9.25")
            picker = page.locator("#pdf-input")
            draft = dict(name="private-draft.pdf", mimeType="application/pdf", buffer=_make_valid_pdf_bytes())
            for attempt in range(2):
                if attempt and path != "/":
                    draft["buffer"] = _make_valid_pdf_bytes(1)
                retry = path == "/" and attempt == 0
                if retry:
                    page.evaluate("() => {window.savedWorker = Worker; window.Worker = class { constructor(){ throw Error('offline'); } }}")
                picker.set_input_files(draft)
                if retry:
                    page.locator("#local-retry").wait_for()
                    page.evaluate("() => {window.Worker = window.savedWorker}")
                    page.click("#local-retry")
                page.locator("#local-check[open] .local-dimensions").wait_for()
                assert page.locator("#local-retry").is_hidden()
                assert "6 × 9 in" in page.inner_text("#local-result")
                if path != "/":
                    assert ("Width short by 6.25 in" if attempt else "Found 2 pages") in page.inner_text("#local-result")
                assert all(path == "/api/events" and b"private-draft" not in body and b"%PDF-" not in body
                           for path, body in posts)
                if attempt == 0:
                    page.click("#local-close")
                    page.wait_for_function("document.getElementById('local-heading').textContent === ''")
            with page.expect_request("**/api/inspect"):
                page.click("#local-upload")
            page.locator("#error-panel").wait_for()
            uploads = [body for path, body in posts if path == "/api/inspect"]
            assert len(uploads) == 1 and draft["buffer"] in uploads[0]
        finally:
            browser.close()


def test_kdp_cover_inline_continuation_keeps_file_until_explicit_upload(tmp_path):
    """Closing the local dialog after a blank-page check keeps the PDF ready inline without auto-uploading."""
    pw = pytest.importorskip("playwright.sync_api")
    from urllib.parse import urlsplit

    posts = []
    with TestClient(create_app(settings=_make_settings(tmp_path))) as client, pw.sync_playwright() as runtime:
        if not Path(runtime.chromium.executable_path).exists():
            pytest.skip("Chromium is not installed")
        browser = runtime.chromium.launch()
        try:
            page = browser.new_page()
            page.set_default_timeout(8000)

            def respond(route):
                req = route.request
                url = urlsplit(req.url)
                assert url.netloc == "inkcap.test" and "kdp-secret-cover" not in req.url
                if req.method == "POST":
                    posts.append((url.path, req.post_data_buffer or b""))
                    route.fulfill(status=204 if url.path == "/api/events" else 400)
                else:
                    response = client.get(url.path)
                    route.fulfill(body=response.content, content_type=response.headers["content-type"])

            page.context.route("**/*", respond)
            page.goto("https://inkcap.test/kdp-cover-size-checker")
            assert page.locator("#cover-next").is_hidden()

            # 1) Drop 1-page PDF BEFORE filling Interior pages
            draft = dict(name="kdp-secret-cover.pdf", mimeType="application/pdf", buffer=_make_valid_pdf_bytes(1))
            page.locator("#pdf-input").set_input_files(draft)
            page.locator("#local-check[open] .local-dimensions").wait_for()
            assert "stays ready below" in page.inner_text("#local-result")
            page.click("#local-close")
            page.wait_for_function("document.getElementById('local-heading').textContent === ''")

            # Inline continuation bar appears with zero uploads and zero filename leakage
            page.locator("#cover-next").wait_for(state="visible")
            assert all(p == "/api/events" and b"kdp-secret-cover" not in b and b"%PDF-" not in b for p, b in posts)

            # 2) Fill page count -> inline result and CTA pitch update automatically
            page.fill("#cover-pages", "200")
            assert "12.7004 × 9.25 in" in page.inner_text("#cover-result")
            assert "resize the canvas" in page.inner_text("#cover-next-copy").lower()

            # 3) Clicking Clear discards the file cleanly with zero uploads
            page.click("#cover-clear")
            assert page.locator("#cover-next").is_hidden()
            assert page.locator("#cover-result").is_hidden()

            # 4) Re-select exact-match size (exact mode 6 x 9 in), close dialog, then upload inline in 1 click
            page.select_option("#cover-mode", "exact")
            page.fill("#cover-width", "6")
            page.fill("#cover-height", "9")
            page.locator("#pdf-input").set_input_files(draft)
            page.locator("#local-check[open] .local-dimensions").wait_for()
            assert "Both dimensions match" in page.inner_text("#local-result")
            page.click("#local-close")
            page.locator("#cover-next").wait_for(state="visible")
            assert "Dimensions match" in page.inner_text("#cover-next-copy")

            with page.expect_request("**/api/inspect"):
                page.click("#cover-upload")
            page.locator("#error-panel").wait_for()
            assert page.locator("#cover-next").is_hidden()

            uploads = [b for p, b in posts if p == "/api/inspect"]
            assert len(uploads) == 1 and draft["buffer"] in uploads[0]
            event_names = [json.loads(b)["event"] for p, b in posts if p == "/api/events"]
            assert "local_kdp_no_target" in event_names
            assert "local_kdp_match" in event_names
            assert "upload_confirmed" in event_names
            assert "cover_inline_upload" in event_names
        finally:
            browser.close()


def test_upload_entry_separates_exposure_cancellation_and_qa(tmp_path):
    import re

    app = create_app(settings=_make_settings(tmp_path))
    db = app.state.db
    with TestClient(app) as client:
        def visit(agent="Mozilla", path="/"):
            html = client.get(path, headers={"User-Agent": agent}).text
            return json.loads(re.search(r"touch: (\{.*?\}),", html)[1])

        def send(touch, *names):
            for name in names:
                body = {"event": name, "touch": json.dumps(dict(touch, filename="private-marker"))}
                assert client.post("/api/events", json=body).status_code == 204

        idle = visit()
        send(idle, "script_ready", "upload_visible", "upload_visible")
        assert not db.experiment_metrics()["traffic"].get("effective")
        cancel = visit()
        send(cancel, "view_engaged", "engaged_input", "picker_opened", "picker_cancelled", "privacy_clicked")
        retry = visit()
        send(retry, "view_engaged", "engaged_timer", "picker_opened", "picker_cancelled",
             "picker_opened", "picker_selected", "file_selected", "local_checked", "upload_confirmed", "upload_network_error",
             "notice_opened", "sample_clicked", "sample_viewed")
        send(visit(), "file_dropped", "file_selected", "local_failed", "upload_http_error", "upload_response_error")
        send(visit("Googlebot/2.1"), "upload_visible", "picker_opened")
        send(visit(path="/?utm_campaign=qa"), "upload_visible", "picker_opened", "picker_cancelled")
        db.log_event("page_view", meta={"touch": {"view": "e" * 24}})
        send(dict(idle, view="e" * 24), "picker_opened")
        result = db.experiment_metrics()
        totals = result["totals"]
        assert totals["entry_pages"] == 4 and totals["entry_upload_visible"] == 1
        assert totals["entry_picker_opened"] == 2 and totals["entry_cancel_only"] == 1
        assert totals["entry_picker_selected"] == totals["entry_file_dropped"] == 1
        assert totals["entry_file_selected"] == 2 and totals["entry_sample_viewed"] == 1
        assert totals["entry_local_checked"] == totals["entry_local_failed"] == totals["entry_upload_confirmed"] == 1
        assert not totals.get("entry_inspect_attempt")
        assert totals["entry_upload_network_error"] == totals["entry_upload_http_error"] == 1
        assert totals["entry_upload_response_error"] == totals["entry_privacy_clicked"] == 1
        assert totals["entry_notice_opened"] == totals["entry_sample_clicked"] == 1
        assert totals["entry_engaged_input"] == totals["entry_engaged_timer"] == 1
        assert result["qa"]["picker_cancelled"] == 1
        assert sum(x.get("entry_picker_opened", 0) for x in result["by_landing"]) == 2
        assert sum(x.get("entry_cancel_only", 0) for x in result["by_channel"]) == 1
        assert idle["view"] not in json.dumps(result)
        with db.connect() as conn:
            assert not conn.execute("SELECT 1 FROM funnel_events WHERE meta_json LIKE '%private-marker%'").fetchone()


def test_rapid_views_and_legacy_boundaries(tmp_path):
    db = create_app(settings=_make_settings(tmp_path)).state.db
    for i in range(5):
        db.log_event("page_view", client_ip_hash="fast", meta={"path": f"/{i}"})
    db.log_event("page_view", client_ip_hash="other", meta={"path": "/"})
    db.log_event("page_view", client_ip_hash="fast", meta={"path": "/a", "touch": {"campaign": "qa"}})
    m = db.experiment_metrics()
    assert m["traffic"]["rapid"] == 5 and m["traffic"]["legacy"] == 1
    assert m["qa"]["page_view"] == 1 and m["totals"]["page_view"] == 6
    assert not m["view_funnel"]


def test_no_cross_job_or_cross_view_funnel(tmp_path):
    db = create_app(settings=_make_settings(tmp_path)).state.db
    for view in ("a"*24, "b"*24):
        meta = {"touch": {"view": view}}
        for kind in ("page_view", "file_selected", "inspect_attempt"):
            db.log_event(kind, meta=meta)
        db.log_event("inspect_completed", job_id=view[0], meta=meta)
    db.log_event("inspect_completed", job_id="c", meta=meta)
    db.log_event("checkout_started", job_id="a")
    db.log_event("checkout_started", job_id="b")
    db.log_event("payment_completed", job_id="c")
    result = db.experiment_metrics()
    assert result["view_funnel"]["checkout_started"] == 2
    assert not result["view_funnel"].get("payment_completed")
    assert result["totals"]["payments"] == 1


def test_layout_uploaded_job_and_page_image(tmp_path):
    import base64
    import io

    from PIL import Image

    app = create_app(settings=_make_settings(tmp_path), inspect_fn=_fake_inspect_pass)
    with TestClient(app) as client:
        original = _make_valid_pdf_bytes()
        job = client.post("/api/inspect", files={"file": ("book.pdf", original, "application/pdf")}).json()
        url = f"/api/jobs/{job['job_id']}/layout"
        headers = {"X-Job-Token": job["token"]}
        spec = dict(width=6, height=9, bleed=False)
        assert client.post(url, json=spec).status_code == 403
        for invalid in (dict(page=0), dict(page=3), dict(width=-1), dict(bleed="no")):
            assert client.post(url, headers=headers, json=spec | invalid).status_code == 422
        result = client.post(url, headers=headers, json=spec)
        assert result.headers["cache-control"] == "no-store"
        assert result.json()["pages"][1]["safe"] == [18, 18, 405, 630]
        assert result.json()["pages"][0]["issues"] == [{"kind": "manual"}]
        preview = client.post(url, headers=headers, json=dict(spec, page=2))
        assert preview.headers["cache-control"] == "no-store"
        with Image.open(io.BytesIO(base64.b64decode(preview.json()["image"]))) as image:
            assert image.size == (700, 1050)
            image.verify()
        path = app.state.service.input_pdf_path(job["job_id"])
        assert path.read_bytes() == original
        assert not app.state.service.output_pdf_path(job["job_id"]).exists()


def test_layout_same_canvas_different_art_and_text(tmp_path):
    import pymupdf as fitz

    from app.layout import check, gutter_points

    assert [gutter_points(n) for n in (24, 150, 151, 300, 301, 500, 501, 700, 701, 828)] == [
        27, 27, 36, 36, 45, 45, 54, 54, 63, 63]
    path = tmp_path / "book.pdf"
    with fitz.open() as doc:
        for n in range(4):
            p = doc.new_page(width=441, height=666)
            if n == 0:
                p.draw_rect((0, 9, 432, 657), color=None, fill=(0, 0.5, 0.5))
            elif n in (1, 2):
                p.draw_rect(p.rect, color=None, fill=(0, 0.5, 0.5))
            p.insert_text(([10, 404, 80, 80][n], 120), "Book")
        doc.save(path)
    result = check(path, 6, 9, True)
    assert "Book" not in json.dumps(result)
    a, b, c, d = result["pages"]
    assert a["trim"] == [0, 9, 432, 657] and b["trim"] == [9, 9, 441, 657]
    assert {(i["kind"], i["edge"]) for i in a["issues"]} == {
        ("gutter", "left"), ("bleed", "top"), ("bleed", "bottom"), ("bleed", "right")}
    assert a["issues"][0]["mm"] == 6 and a["issues"][0]["box"][0] == 10
    assert [(i["kind"], i["edge"]) for i in b["issues"]] == [("gutter", "right")]
    assert not c["issues"] and not d["issues"]
    assert all(r["issues"] == [{"kind": "size"}] and "safe" not in r
               for r in check(path, 6, 9, False)["pages"])


def test_layout_no_bleed_and_unsupported_geometry(tmp_path):
    import pymupdf as fitz

    from app.layout import check

    path = tmp_path / "no-bleed.pdf"
    with fitz.open() as doc:
        p = doc.new_page(width=432, height=648)
        p.insert_text((64, 15), "Heading")
        p.draw_rect((402, 250, 432, 400), color=None, fill=(0, 0, 0))
        doc.new_page(width=432, height=648).set_rotation(180)
        doc.save(path)
    first, second = check(path, 6, 9, False)["pages"]
    assert [(i["kind"], i["edge"]) for i in first["issues"]] == [("margin", "top"), ("edge", "right")]
    assert second["issues"] == [{"kind": "geometry"}] and "safe" not in second


def test_layout_white_padding_inside_full_page_image(tmp_path):
    import io

    import pymupdf as fitz
    from PIL import Image

    from app.layout import check

    path = tmp_path / "pictures.pdf"
    with fitz.open() as doc:
        for n in range(2):
            p = doc.new_page(width=441, height=666)
            art = Image.new("RGB", (441, 666), "#294868")
            if n:
                art.paste("white", (0, 0, 9, 666))
            buffer = io.BytesIO()
            art.save(buffer, format="PNG")
            p.insert_image(p.rect, stream=buffer.getvalue())
        doc.save(path)
    full, padded = check(path, 6, 9, True)["pages"]
    assert full["issues"] == [{"kind": "manual"}]
    assert [(i["kind"], i.get("edge")) for i in padded["issues"]] == [
        ("manual", None), ("bleed", "left")]


def test_checked_layout_controls_preview_and_checkout(tmp_path):
    orders = []

    async def checkout(**kwargs):
        orders.append(kwargs["preset"])
        return CheckoutSession(checkout_id="local", checkout_url="https://example.test/fix")

    async def preview(path, page, preset):
        assert preset == "no_bleed_cmyk"
        return dict(page=page, passed=True, size=[6, 9])

    app = create_app(settings=_make_settings(tmp_path), inspect_fn=_fake_inspect_fail, checkout_fn=checkout)
    app.state.service.preview = preview
    with TestClient(app) as client:
        job = client.post("/api/inspect", files={"file": ("book.pdf", _make_valid_pdf_bytes(), "application/pdf")}).json()
        url = f"/api/jobs/{job['job_id']}"
        headers = {"X-Job-Token": job["token"]}

        def post(action, **body):
            return client.post(url + "/" + action, headers=headers, json=body)

        body = dict(preset="no_bleed_cmyk", platform="kdp", confirmed=True)
        spec = dict(width=6, height=9, bleed=False)
        first = post("layout", **spec).json()["review"]
        assert not first["blocked"] and first["flagged"] == 2
        assert client.get(url, headers=headers).json()["layout_review"] == first
        assert post("checkout", **body).status_code == 409
        body["layout_id"] = first["id"]
        assert post("checkout", **body).status_code == 422
        body["acknowledged_layout"] = True
        assert post("preview", **body).status_code == 200
        for action in ["preview", "checkout"]:
            assert post(action, **dict(body, preset="kdp_color_interior")).status_code == 422

        wrong = post("layout", **dict(spec, width=5)).json()["review"]
        assert wrong["blocked"]
        assert post("checkout", **body).status_code == 409
        assert not app.state.db.reserve_checkout(job["job_id"], body["preset"], first["id"])
        body["layout_id"] = wrong["id"]
        for action in ["preview", "checkout"]:
            assert post(action, **body).status_code == 422
        assert not orders
        body["layout_id"] = post("layout", **spec).json()["review"]["id"]
        assert post("checkout", **body).status_code == 200
        assert post("checkout", **body).status_code == 200
        assert orders == ["no_bleed_cmyk"]


def test_layout_blocks_wrong_render_and_wrong_last_page(tmp_path):
    import pymupdf as fitz

    from app.service import _output_matches_layout

    async def preview(path, page, preset):
        return dict(page=page, passed=True, size=[6.125, 9.25])

    app = create_app(settings=_make_settings(tmp_path), inspect_fn=_fake_inspect_fail)
    app.state.service.preview = preview
    with TestClient(app) as client:
        job = client.post("/api/inspect", files={"file": ("book.pdf", _make_valid_pdf_bytes(), "application/pdf")}).json()
        url = f"/api/jobs/{job['job_id']}"
        headers = {"X-Job-Token": job["token"]}
        review = client.post(url + "/layout", headers=headers, json=dict(width=6, height=9, bleed=False)).json()["review"]
        body = dict(preset="no_bleed_gray", confirmed=True, layout_id=review["id"], acknowledged_layout=True)
        assert client.post(url + "/preview", headers=headers, json=body).status_code == 422
        assert client.get(url, headers=headers).json()["layout_review"]["blocked"]
        assert client.post(url + "/checkout", headers=headers, json=body).status_code == 409
        path = tmp_path / "output.pdf"
        with fitz.open() as doc:
            doc.new_page(width=432, height=648)
            doc.new_page(width=441, height=666)
            doc.save(path)
        assert not _output_matches_layout(path, review, 2)
        assert not _output_matches_layout(path, review, 1)
        assert _output_matches_layout(app.state.service.input_pdf_path(job["job_id"]), review, 2)


def test_kdp_add_requires_target_and_matching_preview(tmp_path):
    orders = []

    async def checkout(**kwargs):
        orders.append(kwargs["preset"])
        return CheckoutSession(checkout_id="local", checkout_url="https://example.test/fix")

    async def preview(path, page, preset):
        return dict(page=page, passed=True, size=[6.125, 9.25])

    app = create_app(settings=_make_settings(tmp_path), inspect_fn=_fake_inspect_fail, checkout_fn=checkout)
    app.state.service.preview = preview
    with TestClient(app) as client:
        job = client.post("/api/inspect", files={"file": ("book.pdf", _make_valid_pdf_bytes(), "application/pdf")}).json()
        url = f"/api/jobs/{job['job_id']}"
        headers = {"X-Job-Token": job["token"]}
        body = dict(preset="kdp_color_interior", platform="kdp", confirmed=True, acknowledged_layout=True)
        for action in ["/preview", "/checkout"]:
            assert client.post(url + action, headers=headers, json=body).status_code == 422
        review = client.post(url + "/layout", headers=headers, json=dict(width=6, height=9, bleed=True)).json()["review"]
        assert review["adjust"] and not review["blocked"]
        body["layout_id"] = review["id"]
        assert client.post(url + "/checkout", headers=headers, json=body).status_code == 422
        assert client.post(url + "/preview", headers=headers, json=body).status_code == 200
        gray = dict(body, preset="kdp_bw_interior")
        assert client.post(url + "/checkout", headers=headers, json=gray).status_code == 422
        assert not orders
        assert client.post(url + "/checkout", headers=headers, json=body).status_code == 200
        assert orders == ["kdp_color_interior"]


def test_manuscript_funnel_deduplicates_and_separates_qa(tmp_path):
    app = create_app(settings=_make_settings(tmp_path))
    db = app.state.db
    with TestClient(app):
        touch = {"view": "a" * 24, "source": "reddit", "campaign": "bleed"}
        qa = dict(touch, campaign="qa", view="b" * 24)
        for origin in (touch, touch, qa):
            db.log_event("notice_analyzed", meta={"touch": origin})
        for job, root, origin in [("a", "a", touch), ("b", "a", touch), ("c", "a", touch),
                                  ("d", "d", qa), ("e", "d", qa), ("f", "outside", touch)]:
            db.log_event("inspect_completed", job_id=job, meta={
                "touch": origin, "series": root, "revision": job != root,
                "after_notice": job == root, "repair_scope": "fixable"})
            for _ in range(2):
                db.log_event("layout_completed", job_id=job, meta={"flagged": int(job == root)})
            if job == root:
                continue
            for stage in ("checkout_offered", "checkout_started", "checkout_started"):
                db.log_event(stage, job_id=job)
        for stage in ("revision_clear", "revision_clear", "revision_new", "payment_completed"):
            db.log_event(stage, job_id="b")
        for stage in ("revision_remaining", "fix_completed", "delivery_sent"):
            db.log_event(stage, job_id="c")
        result = db.experiment_metrics()
        assert result["qa"]["layout_checks"] == 2 and result["qa"]["notice_analyzed"] == 1
        assert result["manuscripts"] == {
            "notice_views": 1, "notice_upload_views": 1, "originals": 1, "layout_originals": 1,
            "review_advised": 1, "revised": 1, "revised_after_advice": 1, "rechecked": 1,
            "offered": 1, "checkouts": 1, "payments": 1, "deliveries": 0,
            "revision_files": 2, "checked_files": 2, "comparable_files": 2, "cleared_files": 1,
            "new_risk_files": 1, "inconclusive_files": 0,
        }
        assert result["totals"]["inspections"] == 4  # Existing task-based counter remains independent.
        db.log_event("fix_completed", job_id="b")
        db.log_event("delivery_sent", job_id="b")
        assert db.experiment_metrics()["manuscripts"]["deliveries"] == 1
        db.log_event("refund_required", job_id="b")
        assert db.experiment_metrics()["manuscripts"]["deliveries"] == 0


def test_revision_link_and_anonymous_events(tmp_path):
    app = create_app(settings=_make_settings(tmp_path, rate_limit_per_hour=20), inspect_fn=_fake_inspect_fail)
    with TestClient(app) as client:
        db = app.state.db
        view = "a" * 24
        touch = json.dumps({"view": view, "source": "reddit", "message": "private-marker"})
        files = {"file": ("manuscript.pdf", _make_valid_pdf_bytes(), "application/pdf")}
        assert client.post("/api/events", json=dict(event="notice_analyzed", touch=touch)).status_code == 204
        first = client.post("/api/inspect", files=files, data=dict(touch=touch, after_notice="true")).json()
        ref = {"revision_of": first["job_id"]}
        header = {"X-Job-Token": first["token"]}
        assert client.post("/api/inspect", files=files, data=ref).status_code == 403
        assert client.post("/api/inspect", files=files, data=ref, headers=header).status_code == 409
        def check(job):
            res = client.post(f"/api/jobs/{job['job_id']}/layout", headers={"X-Job-Token":job["token"]},
                              json={"width":6, "height":9, "bleed":False})
            assert res.status_code == 200
        check(first)
        revised = client.post("/api/inspect", files=files, data=ref, headers=header).json()
        event = dict(event="revision_inconclusive", job_id=revised["job_id"])
        auth = {"X-Job-Token": revised["token"]}
        assert client.post("/api/events", json=event, headers=auth).status_code == 422
        check(revised)
        assert client.post("/api/events", json=event, headers=auth).status_code == 204
        metrics = db.experiment_metrics()
        assert metrics["manuscripts"]["notice_upload_views"] == 1
        assert metrics["manuscripts"]["inconclusive_files"] == 1
        assert metrics["by_channel"][0]["source"] == "reddit"
        assert metrics["by_channel"][0]["revision_layout_checks"] == 1
        with db.connect() as conn:
            assert not conn.execute("SELECT 1 FROM funnel_events WHERE meta_json LIKE '%private-marker%' OR meta_json LIKE '%manuscript.pdf%'").fetchone()
