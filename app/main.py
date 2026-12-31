"""InkCap FastAPI application — single-page Canva -> IngramSpark/KDP preflight & Creem $9 fixer."""
from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import hmac
import json
import logging
import secrets
import shutil
import uuid
import tempfile
from pathlib import Path
from typing import Any, Callable, Literal

from fastapi import BackgroundTasks, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, StrictBool

from app import indexnow
from app.config import KDP_GUTTER_PT, PRESETS, PROFILES_DIR, Settings, load_settings
from app.creem import (
    CheckoutSession,
    CreemError,
    create_checkout_session,
    fetch_checkout_paid_status,
    parse_checkout_completed,
    verify_creem_signature,
)
from app.db import Database
from app.licenses import (
    LICENSE_TIERS,
    generate_unique_codes,
    is_valid_code_format,
    is_valid_email,
    normalize_email,
    normalize_license_code,
)
from app.analytics import ENTRY_EVENTS, EntryEvent, page_touch, suspected_agent, upload_touch
from app.i18n import SEO_COPY, attach_lang_cookie, get_copy, resolve_lang
from app.service import (
    PreflightService,
    fixed_download_name,
    hash_ip,
    matches_layout_size,
    sanitize_filename,
    print_guidance,
    summarize_issues,
    validate_pdf_file,
)

APP_DIR = Path(__file__).resolve().parent
TEMPLATES = Jinja2Templates(directory=str(APP_DIR / "templates"))
logger = logging.getLogger("inkcap")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


class LayoutRequest(BaseModel):
    width: float = Field(ge=4, le=8.5)
    height: float = Field(ge=6, le=11.69)
    bleed: StrictBool
    page: int | None = Field(default=None, ge=1, strict=True)


class CheckoutRequest(BaseModel):
    preset: str
    platform: Literal["kdp", "ingram", "other"] = "other"
    confirmed: bool = False
    acknowledged_low_dpi: StrictBool = False
    optional_conversion: bool = False
    layout_id: str | None = None
    acknowledged_layout: StrictBool = False


class Interaction(BaseModel):
    event: EntryEvent | Literal["view_engaged", "sample_viewed", "file_selected", "file_too_large", "report_viewed",
                   "checkout_clicked", "download_clicked", "notice_analyzed", "checkout_offered",
                   "preview_visible", "preview_clicked", "checkout_visible", "checkout_enabled",
                   "revision_clear", "revision_remaining", "revision_inconclusive", "revision_new"]
    platform: Literal["kdp", "ingram", "other"] | None = None
    job_id: str | None = None
    touch: str = ""
    reason: Literal["size", "pages", "locked", "invalid", "unreadable", "timeout", "unavailable", "oversized"] | None = None


class RecoverRequest(BaseModel):
    order_ref: str


class LicenseRedeemRequest(BaseModel):
    code: str
    email: str


class LicenseUnlockRequest(CheckoutRequest):
    license_code: str


class AdminSeedLicenseItem(BaseModel):
    code: str
    tier: str
    monthly_limit: int | None = None
    source: str = "appsumo"
    notes: str | None = None


class AdminSeedLicensesRequest(BaseModel):
    codes: list[AdminSeedLicenseItem] = Field(default_factory=list)
    generate_tier: str | None = None
    generate_count: int = Field(default=0, ge=0, le=5000)
    generate_prefix: str | None = None
    source: str = "appsumo"
    notes: str | None = None


class AdminRevokeLicensesRequest(BaseModel):
    codes: list[str]
    reason: str | None = None


def _client_ip(request: Request, *, client_ip_header: str = "") -> str:
    hdr = client_ip_header.strip().lower()
    if hdr == "x-forwarded-for":
        xff = request.headers.get("x-forwarded-for")
        if xff:
            parts = [p.strip() for p in xff.split(",") if p.strip()]
            if parts:
                # Trust only the rightmost entry appended by our single trusted reverse proxy
                return parts[-1]
    elif hdr in ("cf-connecting-ip", "fly-client-ip", "x-real-ip"):
        val = request.headers.get(hdr)
        if val and val.strip():
            return val.strip()
    return request.client.host if request.client else "unknown"


def _require_job_token(job: dict[str, Any] | None, token: str | None) -> dict[str, Any]:
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or expired.")
    if not token or not hmac.compare_digest(job["access_token"], token):
        raise HTTPException(status_code=403, detail="Invalid or missing job access token.")
    return job


def _checked_layout(job, body, *, checkout=False):
    review = job["inspect_json"].get("layout_review")
    if body.layout_id != (review or {}).get("id"):
        raise HTTPException(409, "Layout changed. Reopen the report and check your settings.")
    mode = PRESETS[body.preset].bleed_mode
    if not review and body.platform == "kdp" and mode == "kdp_interior":
        raise HTTPException(422, "Check the KDP trim size and bleed before changing dimensions.")
    if review:
        if review["blocked"]:
            raise HTTPException(422, "Resolve the page size or geometry mismatch before conversion.")
        if mode != ("kdp_interior" if review["adjust"] else "none"):
            raise HTTPException(422, "The conversion does not match the checked dimensions.")
        if checkout and review["adjust"] and review.get("previewed") != body.preset:
            raise HTTPException(422, "Preview the size adjustment before checkout.")
        if checkout and not body.acknowledged_layout:
            raise HTTPException(422, "Review the layout separately. Conversion only fixes technical issues.")
    return review


def _public_job_view(job: dict[str, Any], token: str) -> dict[str, Any]:
    if dt.datetime.fromisoformat(job["expires_at"]) <= dt.datetime.now(dt.timezone.utc):
        job = dict(job, status="expired")
    pre_summary = summarize_issues(job["inspect_json"]) if job.get("inspect_json") else None
    post_summary = summarize_issues(job["post_inspect_json"]) if job.get("post_inspect_json") else None
    fix_meta = job.get("fix_meta_json") or {}
    return {
        "job_id": job["id"],
        "filename": job["original_filename"],
        "file_size_bytes": job["file_size_bytes"],
        "page_count": job["page_count"],
        "preset": job["preset"],
        "status": job["status"],
        "created_at": job["created_at"],
        "expires_at": job["expires_at"],
        "paid_at": job["paid_at"],
        "order_id": job.get("creem_order_id"),
        "error_message": job["error_message"],
        "pre_inspect": pre_summary,
        "layout_review": (job.get("inspect_json") or {}).get("layout_review"),
        "post_inspect": post_summary,
        "source_low_dpi_warnings": list(fix_meta.get("source_low_dpi_warnings") or []),
        "download_url": (
            f"/api/jobs/{job['id']}/download?token={token}" if job["status"] == "ready" else None
        ),
    }


def create_app(
    *,
    settings: Settings | None = None,
    inspect_fn: Callable[..., Any] | None = None,
    fix_fn: Callable[..., dict[str, Any]] | None = None,
    checkout_fn: Callable[..., Any] | None = None,
    checkout_status_fn: Callable[..., Any] | None = None,
) -> FastAPI:
    cfg = settings or load_settings()
    index_key = indexnow.load_key(cfg)
    db = Database(cfg.db_path)
    svc_kwargs: dict[str, Any] = {}
    if inspect_fn is not None:
        svc_kwargs["inspect_fn"] = inspect_fn
    if fix_fn is not None:
        svc_kwargs["fix_fn"] = fix_fn
    service = PreflightService(cfg, db, **svc_kwargs)
    checkout_creator = checkout_fn or create_checkout_session
    checkout_status_checker = checkout_status_fn or fetch_checkout_paid_status

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI):
        service.cleanup_expired_jobs()
        stuck_ids = db.requeue_stuck_processing_jobs()
        recovery_tasks = []
        for sid in stuck_ids:
            logger.warning("Re-queuing paid job interrupted by server restart: %s", sid)
            recovery_tasks.append(asyncio.create_task(service.process_paid_job(sid)))

        async def _cleanup_loop() -> None:
            while True:
                await asyncio.sleep(30)
                service.cleanup_expired_jobs()

        task = asyncio.create_task(_cleanup_loop())
        notifier = asyncio.create_task(indexnow.notify(cfg, index_key)) if index_key else None
        try:
            yield
        finally:
            task.cancel()
            if notifier:
                notifier.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await notifier
            for rt in recovery_tasks:
                rt.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    app = FastAPI(title=f"{cfg.brand_name} — Canva to IngramSpark PDF/X-1a Preflight", lifespan=lifespan)

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        if response.status_code >= 400 and request.method == "POST":
            if request.url.path == "/api/inspect":
                db.log_event("inspect_failed", meta={"code": response.status_code,
                             "touch": getattr(request.state, "acquisition", {})})
            elif getattr(request.state, "checkout_job", None):
                db.log_event("checkout_failed", job_id=request.state.checkout_job, meta={"code": response.status_code})
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        return response
    app.state.settings = cfg
    app.state.db = db
    app.state.service = service

    # The versioned WASM is requested only after a local PDF check starts.
    # Serve the vendor's precompressed build without recompressing it per request.
    @app.api_route("/static/mupdf-1.28.6/mupdf-wasm.wasm", methods=["GET", "HEAD"], include_in_schema=False)
    async def local_pdf_reader(request: Request):
        path = APP_DIR / "static" / "mupdf-1.28.6" / "mupdf-wasm.wasm"
        headers = {"Vary": "Accept-Encoding", "Cache-Control": "public, max-age=31536000, immutable"}
        for token in request.headers.get("accept-encoding", "").lower().split(","):
            coding, _, options = token.partition(";")
            if coding.strip() != "br":
                continue
            try:
                quality = float(options.strip().removeprefix("q=")) if options else 1.0
            except ValueError:
                quality = 0.0
            if 0 < quality <= 1:
                path = path.with_suffix(".wasm.br")
                headers["Content-Encoding"] = "br"
            break
        return FileResponse(path, media_type="application/wasm", headers=headers)

    app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")

    def _base_ctx(request: Request, lang: str, *, page_faqs: list[dict[str, str]] | None = None) -> dict[str, Any]:
        max_upload_mb = cfg.max_upload_bytes // (1024 * 1024)
        copy = get_copy(
            lang,
            brand=cfg.brand_name,
            price_display=cfg.price_usd_display,
            ttl_hours=cfg.file_ttl_hours,
            max_upload_mb=max_upload_mb,
            max_pages=cfg.max_pages,
        )
        faqs_for_schema = page_faqs if page_faqs else copy.get("faqs", [])
        json_ld = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "SoftwareApplication",
                    "name": cfg.brand_name,
                    "url": f"{cfg.public_base_url}/",
                    "applicationCategory": "DesignApplication",
                    "operatingSystem": "Web",
                    "description": copy["meta_desc_home"],
                    "license": "https://www.gnu.org/licenses/agpl-3.0.en.html",
                    "codeRepository": cfg.agpl_source_url,
                    "featureList": [
                        "Free pixel-level CMYK Total Ink Coverage (TAC %) check",
                        "LittleCMS2 CGATS21 CRPC1 re-separation to <=240% TAC",
                        "Strict ISO 15930-1 PDF/X-1a:2001 conversion with zero object ICC or RGB",
                        "Vector-text-preserving transparency flattening (pure K=100% black text)",
                        "TrimBox-aware cover bleed and KDP three-edge interior bleed, with text margins set in the source",
                    ],
                    "offers": {
                        "@type": "Offer",
                        "price": "9.00",
                        "priceCurrency": "USD",
                        "availability": "https://schema.org/InStock",
                    },
                },
                {
                    "@type": "FAQPage",
                    "mainEntity": [
                        {
                            "@type": "Question",
                            "name": faq["q"],
                            "acceptedAnswer": {
                                "@type": "Answer",
                                "text": faq["a"],
                            },
                        }
                        for faq in faqs_for_schema
                    ],
                },
            ],
        }
        return {
            "request": request,
            "lang": lang,
            "t": copy,
            "brand": cfg.brand_name,
            "price_display": cfg.price_usd_display,
            "max_upload_mb": max_upload_mb,
            "max_pages": cfg.max_pages,
            "max_side": cfg.max_page_dim_in,
            "max_area": cfg.max_page_area_sq_in,
            "ttl_hours": cfg.file_ttl_hours,
            "agpl_source_url": cfg.agpl_source_url,
            "support_email": cfg.support_email,
            "public_base_url": cfg.public_base_url,
            "creem_ready": bool(cfg.creem_api_key and cfg.creem_product_id),
            "json_ld_json": json.dumps(json_ld, ensure_ascii=False).replace("</", "<\\/"),
        }

    def _req_ip_hash(request: Request) -> str:
        return hash_ip(_client_ip(request, client_ip_header=cfg.client_ip_header), cfg.ip_hash_salt)

    def log_view(request: Request, lang: str):
        path = request.url.path
        touch = {**page_touch(request, path), "view": secrets.token_hex(12)}
        db.log_event("page_view", client_ip_hash=_req_ip_hash(request),
                     meta={"path": path, "lang": lang, "touch": touch, "entry_tracking": True,
                           "suspected_agent": suspected_agent(request.headers.get("user-agent", ""))})
        return touch

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request):
        lang = resolve_lang(request)
        ctx = _base_ctx(request, lang)
        t = ctx["t"]
        touch = log_view(request, lang)
        resp = TEMPLATES.TemplateResponse(
            request=request,
            name="index.html",
            context={
                **ctx,
                "touch": touch,
                "page_title": t["page_title_home"],
                "meta_description": t["meta_desc_home"],
                "canonical_path": "/",
                "default_preset": "ingramspark_cover",
            },
        )
        return attach_lang_cookie(resp, request, lang)

    @app.get("/inkcap-vs-printpdfx", response_class=HTMLResponse)
    @app.get("/flatten-pdf-transparency-keep-text", response_class=HTMLResponse)
    @app.get("/fix-ingramspark-240-ink-limit", response_class=HTMLResponse)
    @app.get("/drivethrurpg-ink-coverage-checker", response_class=HTMLResponse)
    @app.get("/kdp-bleed-calculator", response_class=HTMLResponse)
    @app.get("/pdf-font-embedding-checker", response_class=HTMLResponse)
    @app.get("/canva-300-dpi-checker", response_class=HTMLResponse)
    @app.get("/ingramspark-low-resolution-images", response_class=HTMLResponse)
    @app.get("/pdf-dpi-checker", response_class=HTMLResponse)
    @app.get("/pdf-to-pdf-x-1a-converter", response_class=HTMLResponse)
    @app.get("/pdf-cmyk-checker", response_class=HTMLResponse)
    @app.get("/canva-pdf-to-cmyk", response_class=HTMLResponse)
    @app.get("/research-poster-size-checker", response_class=HTMLResponse)
    @app.get("/ingramspark-cover-size-checker", response_class=HTMLResponse)
    @app.get("/bookvault-pdf-size-checker", response_class=HTMLResponse)
    @app.get("/kdp-to-ingramspark-pdf-checker", response_class=HTMLResponse)
    @app.get("/ingramspark-black-text-checker", response_class=HTMLResponse)
    @app.get("/pdf-page-size-checker", response_class=HTMLResponse)
    @app.get("/make-pdf-pages-same-size", response_class=HTMLResponse)
    @app.get("/remove-crop-marks-from-pdf", response_class=HTMLResponse)
    @app.get("/split-pdf-spreads", response_class=HTMLResponse)
    @app.get("/kdp-cover-size-checker", response_class=HTMLResponse)
    @app.get("/lulu-white-bleed-margin-checker", response_class=HTMLResponse)
    @app.get("/mixam-ink-coverage-checker", response_class=HTMLResponse)
    @app.get("/canva-to-ingramspark-pdf-checker", response_class=HTMLResponse)
    @app.get("/canva-to-pdf-x-1a-2001", response_class=HTMLResponse)
    @app.get("/fix-ingramspark-icc-profile-rejected", response_class=HTMLResponse)
    @app.get("/inkcap-vs-adobe-acrobat-preflight", response_class=HTMLResponse)
    @app.get("/canva-kdp-alternating-bleed-zero-gutter", response_class=HTMLResponse)
    @app.get("/free-ingramspark-pdf-preflight-checker", response_class=HTMLResponse)
    @app.get("/ingramspark-pdf-rejection-checker", response_class=HTMLResponse)
    async def seo_landing(request: Request):
        lang = resolve_lang(request)
        slug = request.url.path.lstrip("/")
        page = SEO_COPY.get(lang, SEO_COPY["en"])[slug]
        touch = log_view(request, lang)
        resp = TEMPLATES.TemplateResponse(
            request=request,
            name="seo_page.html",
            context={
                **_base_ctx(request, lang, page_faqs=page.get("faqs")),
                "touch": touch,
                "seo": page,
                "gutter_tiers": KDP_GUTTER_PT,
                "page_title": page["title"],
                "meta_description": page["meta_description"],
                "canonical_path": f"/{slug}",
                "default_preset": page["default_preset"],
            },
        )
        return attach_lang_cookie(resp, request, lang)

    @app.get("/about", response_class=HTMLResponse)
    @app.get("/contact", response_class=HTMLResponse)
    @app.get("/universities", response_class=HTMLResponse)
    async def info_page(request: Request):
        lang = resolve_lang(request)
        cn = lang == "zh"
        title, description = {
            "/about": (
                "关于 InkCap" if cn else "About InkCap",
                "了解独立运营者 Jun Yin、印前检测工具与收费范围。" if cn else
                "Meet Jun Yin, the independent operator of InkCap. See which PDF checks are free and when conversion costs money.",
            ),
            "/contact": (
                "联系 InkCap" if cn else "Contact InkCap",
                "联系 Jun Yin，咨询检测、订单、文件删除和高校资源问题。" if cn else
                "Contact Jun Yin about a PDF check, an order, file deletion or a university resource.",
            ),
            "/universities": (
                "高校印刷工具" if cn else "Print tools for universities",
                "在浏览器内核对学术海报、论文尺寸和缩放比例，无需上传 PDF。" if cn else
                "Check research poster scaling and thesis page sizes in your browser without uploading a PDF.",
            ),
        }[request.url.path]
        resp = TEMPLATES.TemplateResponse(request=request, name="info.html", context={
            **_base_ctx(request, lang), "page_title": title + " — " + cfg.brand_name,
            "heading": title, "meta_description": description, "canonical_path": request.url.path,
            "default_preset": "ingramspark_cover",
        })
        return attach_lang_cookie(resp, request, lang)

    @app.get("/privacy", response_class=HTMLResponse)
    @app.get("/terms", response_class=HTMLResponse)
    async def legal_page(request: Request):
        lang = resolve_lang(request)
        ctx = _base_ctx(request, lang)
        kind = request.url.path.lstrip("/")
        legal = ctx["t"][f"legal_{kind}"]
        resp = TEMPLATES.TemplateResponse(
            request=request,
            name="legal.html",
            context={
                **ctx,
                "legal": legal,
                "page_title": legal["title"],
                "meta_description": legal["meta_description"],
                "canonical_path": f"/{kind}",
                "default_preset": "ingramspark_cover",
            },
        )
        return attach_lang_cookie(resp, request, lang)

    @app.get("/pricing", response_class=HTMLResponse)
    async def pricing_page(request: Request):
        lang = resolve_lang(request)
        ctx = _base_ctx(request, lang)
        touch = log_view(request, lang)
        title = ("定价" if lang == "zh" else "Pricing") + f" — {cfg.brand_name}"
        desc = (
            f"免费印前检测，PDF/X-1a 修复每份 {cfg.price_usd_display}，无需订阅。"
            if lang == "zh"
            else f"Free PDF preflight checks. PDF/X-1a fixes cost {cfg.price_usd_display} per file with no subscription."
        )
        resp = TEMPLATES.TemplateResponse(
            request=request,
            name="pricing.html",
            context={
                **ctx,
                "touch": touch,
                "page_title": title,
                "meta_description": desc,
                "canonical_path": "/pricing",
                "default_preset": "ingramspark_cover",
            },
        )
        return attach_lang_cookie(resp, request, lang)

    @app.get("/redeem", response_class=HTMLResponse)
    async def redeem_page(request: Request, code: str = Query(default="")):
        lang = resolve_lang(request)
        ctx = _base_ctx(request, lang)
        title = ("恢复已有授权" if lang == "zh" else "Restore your license") + f" — {cfg.brand_name}"
        desc = "仅供已激活授权恢复使用。" if lang == "zh" else "Restore access to an existing license."
        resp = TEMPLATES.TemplateResponse(
            request=request,
            name="redeem.html",
            context={
                **ctx,
                "prefill_code": normalize_license_code(code),
                "page_title": title,
                "meta_description": desc,
                "canonical_path": "/redeem",
                "default_preset": "ingramspark_cover",
            },
        )
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Robots-Tag"] = "noindex, nofollow"
        return attach_lang_cookie(resp, request, lang)

    if index_key:
        @app.get(f"/{index_key}.txt", response_class=PlainTextResponse, include_in_schema=False)
        async def indexnow_proof():
            return PlainTextResponse(index_key, headers={"X-Robots-Tag": "noindex"})

    @app.get("/robots.txt", response_class=PlainTextResponse)
    async def robots_txt():
        return f"User-agent: *\nAllow: /\nDisallow: /api/\nSitemap: {cfg.public_base_url}/sitemap.xml\n"

    @app.get("/llms.txt", response_class=PlainTextResponse)
    async def llms_txt():
        support_line = f"- Support: {cfg.support_email}\n" if cfg.support_email else ""
        return (
            f"# {cfg.brand_name}\n\n"
            f"> Free instant online IngramSpark & Amazon KDP PDF preflight checker and {cfg.price_usd_display} one-time "
            f"PDF/X-1a:2001 fix per file, with a free one-page preview.\n\n"
            f"## Core Capabilities\n"
            f"- 100% Free Online Preflight Checker (no signup): Ghostscript 10 tiff32nc pixel-level CMYK Total Ink Coverage (TAC %), "
            f"object-level /ICCBased & RGB count, live transparency count, Base-14 vs unembedded custom font classification, "
            f"TrimBox/BleedBox inspection, and exact effective <285 DPI photo warnings.\n"
            f"- One-Time Fix ({cfg.price_usd_display} USD via Creem Merchant of Record, zero subscription, support response within 3 business days under the refund policy): "
            f"LittleCMS2 CGATS21 CRPC1 re-separation to <=240.0% TAC, strict ISO 15930-1 PDF/X-1a:2001 (PDF 1.3), "
            f"Z-order opaque vector text lifting preserving pure K=100% black text, native DeviceCMYK pure-vector bleed strips (0/0/0/100% K), "
            f"TrimBox-aware bleed preservation (zero double-bleed), and one-click conversion of 4-sided Canva bleed into KDP/IngramSpark "
            f"0.125-inch top, bottom and outside bleed. Authors must set the inside text margin separately.\n"
            f"- Verifiable Security & Open Source: GNU AGPLv3 public repository on GitHub, sandboxed Ghostscript (-dSAFER), "
            f"pre-checkout HTTP 422 block on unembedded custom fonts (zero charge for unfixable files), strict automated post-fix quality gate, "
            f"and automatic 24-hour file deletion.\n\n"
            f"## Reproducible sample fixes\n"
            f"Open the sample selector on the home page for synthetic ink coverage, ICC and transparency, "
            f"and KDP interior bleed examples. Previews compare one page. Printer acceptance is not guaranteed.\n\n"
            f"## Key Pages\n"
            f"- Home & Free Preflight Tool: {cfg.public_base_url}/\n"
            f"- InkCap vs PrintPDFX, seven-file study: {cfg.public_base_url}/inkcap-vs-printpdfx\n"
            f"- Flatten transparency and test selectable text with two sample PDFs: {cfg.public_base_url}/flatten-pdf-transparency-keep-text\n"
            f"- IngramSpark PDF rejection message checker: {cfg.public_base_url}/ingramspark-pdf-rejection-checker\n"
            f"- Check an existing KDP cover or interior before moving to IngramSpark: {cfg.public_base_url}/kdp-to-ingramspark-pdf-checker\n"
            f"- Free Online IngramSpark Preflight Checker: {cfg.public_base_url}/free-ingramspark-pdf-preflight-checker\n"
            f"- InkCap vs Adobe Acrobat Pro Preflight (per file vs subscription): {cfg.public_base_url}/inkcap-vs-adobe-acrobat-preflight\n"
            f"- Canva 4-Sided Bleed to KDP Three-Edge Interior Bleed: {cfg.public_base_url}/canva-kdp-alternating-bleed-zero-gutter\n"
            f"- Fix IngramSpark 240% Ink Limit: {cfg.public_base_url}/fix-ingramspark-240-ink-limit\n"
            f"- Free DriveThruRPG 240% ink coverage check for maps and book PDFs: {cfg.public_base_url}/drivethrurpg-ink-coverage-checker\n"
            f"- KDP interior bleed calculator: {cfg.public_base_url}/kdp-bleed-calculator\n"
            f"- Check PDF font embedding: {cfg.public_base_url}/pdf-font-embedding-checker\n"
            f"- Calculate Canva photo size at 300 DPI: {cfg.public_base_url}/canva-300-dpi-checker\n"
            f"- Diagnose IngramSpark low-resolution image warnings: {cfg.public_base_url}/ingramspark-low-resolution-images\n"
            f"- Find low-resolution PDF images by page: {cfg.public_base_url}/pdf-dpi-checker\n"
            f"- Convert PDF to PDF/X-1a: {cfg.public_base_url}/pdf-to-pdf-x-1a-converter\n"
            f"- Check CMYK and RGB: {cfg.public_base_url}/pdf-cmyk-checker\n"
            f"- Check Canva PDF Print for RGB before CMYK conversion: {cfg.public_base_url}/canva-pdf-to-cmyk\n"
            f"- Check research poster size: {cfg.public_base_url}/research-poster-size-checker\n"
            f"- Compare an IngramSpark cover PDF with the template dimensions locally: {cfg.public_base_url}/ingramspark-cover-size-checker\n"
            f"- Compare Bookvault paperback interior pages or a full cover with template dimensions: {cfg.public_base_url}/bookvault-pdf-size-checker\n"
            f"- Locate rich black text and thin strokes locally: {cfg.public_base_url}/ingramspark-black-text-checker\n"
            f"- Check PDF page size: {cfg.public_base_url}/pdf-page-size-checker\n"
            f"- Make PDF pages the same size: {cfg.public_base_url}/make-pdf-pages-same-size\n"
            f"- Remove crop marks from a PDF: {cfg.public_base_url}/remove-crop-marks-from-pdf\n"
            f"- Split PDF spreads into single pages: {cfg.public_base_url}/split-pdf-spreads\n"
            f"- KDP paperback spine calculator and local cover PDF size check: {cfg.public_base_url}/kdp-cover-size-checker\n"
            f"- Lulu white margin and full-bleed interior size calculator: {cfg.public_base_url}/lulu-white-bleed-margin-checker\n"
            f"- Mixam CMYK calculator and PDF ink coverage check: {cfg.public_base_url}/mixam-ink-coverage-checker\n"
            f"- Check Canva cover and interior PDFs for IngramSpark: {cfg.public_base_url}/canva-to-ingramspark-pdf-checker\n"
            f"- Convert Canva PDF to PDF/X-1a:2001: {cfg.public_base_url}/canva-to-pdf-x-1a-2001\n"
            f"- Fix IngramSpark ICC & RGB Rejection: {cfg.public_base_url}/fix-ingramspark-icc-profile-rejected\n"
            f"- Privacy Policy: {cfg.public_base_url}/privacy\n"
            f"- Terms & Refund Policy: {cfg.public_base_url}/terms\n"
            f"- Open-Source Repository (GNU AGPLv3): {cfg.agpl_source_url}\n"
            f"{support_line}"
        )

    @app.get("/favicon.ico", include_in_schema=False)
    async def favicon_ico():
        return FileResponse(APP_DIR / "static" / "favicon.svg", media_type="image/svg+xml")

    @app.get("/sitemap.xml")
    async def sitemap_xml():
        paths = ["/", "/pricing", *("/" + slug for slug in SEO_COPY["en"]),
                 "/privacy", "/terms", "/about", "/contact", "/universities"]
        # Use verified content release dates only, never the request date.
        updated = {
            "/": "2026-12-27",
            "/kdp-cover-size-checker": "2026-12-26",
            "/pricing": "2026-12-29",
            "/?lang=zh": "2026-12-27",
            "/kdp-cover-size-checker?lang=zh": "2026-12-26",
            "/pricing?lang=zh": "2026-12-29",
        }
        for slug in (
            "kdp-bleed-calculator", "pdf-font-embedding-checker", "pdf-dpi-checker",
            "pdf-to-pdf-x-1a-converter", "pdf-cmyk-checker",
            "make-pdf-pages-same-size",
        ):
            updated[f"/{slug}"] = updated[f"/{slug}?lang=zh"] = "2026-12-26"
        for slug in ("research-poster-size-checker", "pdf-page-size-checker", "split-pdf-spreads"):
            updated[f"/{slug}"] = updated[f"/{slug}?lang=zh"] = "2026-12-27"
        for slug in (
            "pdf-dpi-checker", "canva-kdp-alternating-bleed-zero-gutter",
            "canva-pdf-to-cmyk", "fix-ingramspark-icc-profile-rejected",
            "fix-ingramspark-240-ink-limit", "drivethrurpg-ink-coverage-checker",
            "lulu-white-bleed-margin-checker",
            "remove-crop-marks-from-pdf", "flatten-pdf-transparency-keep-text",
        ):
            updated[f"/{slug}"] = updated[f"/{slug}?lang=zh"] = "2026-12-31"
        updated["/canva-to-pdf-x-1a-2001"] = "2026-12-31"
        entries = []
        for path in paths:
            for url in (path, f"{path}?lang=zh"):
                modified = f"<lastmod>{updated[url]}</lastmod>" if url in updated else ""
                entries.append(f"  <url><loc>{cfg.public_base_url}{url}</loc>{modified}</url>")
        urls = "\n".join(entries)
        xml = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n'
        return Response(content=xml, media_type="application/xml")

    @app.get("/api/health")
    async def health():
        import preflight_engine as pe

        gs_ok = False
        try:
            pe.find_ghostscript(cfg.gs_bin)
            gs_ok = True
        except FileNotFoundError:
            gs_ok = False
        icc_ok = all((PROFILES_DIR / p.target_icc).exists() for p in PRESETS.values())
        return {
            "ok": True,
            "ghostscript_available": gs_ok,
            "icc_profiles_available": icc_ok,
            "creem_configured": bool(cfg.creem_api_key and cfg.creem_product_id and cfg.creem_webhook_secret),
        }

    demo_lock = asyncio.Lock()
    demo = {}

    @app.post("/api/events", status_code=204)
    async def interaction(body: Interaction, request: Request, x_job_token: str | None = Header(default=None)):
        ip = _req_ip_hash(request)
        if db.count_recent_events(body.event, ip, 3600) >= max(60, cfg.rate_limit_per_hour * 5):
            raise HTTPException(429, "Event limit reached.")
        if body.event in ENTRY_EVENTS or body.event in {"view_engaged", "sample_viewed", "file_selected", "file_too_large", "notice_analyzed"}:
            meta = {"touch": upload_touch(body.touch)}
            if body.event == "local_failed" and body.reason:
                meta["reason"] = body.reason
            db.log_event(body.event, client_ip_hash=ip, meta=meta)
        else:
            job = _require_job_token(db.get_job(body.job_id or ""), x_job_token)
            if body.event.startswith("revision_") and not (
                job["inspect_json"].get("revision_of") and job["inspect_json"].get("layout_review")
            ):
                raise HTTPException(422, "No revision check for this report.")
            meta = None
            if body.platform and job.get("inspect_json"):
                meta = {"platform": body.platform, "guidance": print_guidance(job["inspect_json"])[body.platform]}
            db.log_event(body.event, job_id=job["id"], client_ip_hash=ip, meta=meta)
        return Response(status_code=204)

    @app.get("/api/sample")
    async def sample_report(scenario: Literal["cover", "interior", "colour"] = "cover"):
        from app.preview import sample
        preset, page = {
            "cover": ("ingramspark_cover", 1),
            "interior": ("kdp_color_interior", 2),
            "colour": ("no_bleed_cmyk", 2),
        }[scenario]
        async with demo_lock:
            if scenario not in demo:
                with tempfile.TemporaryDirectory() as td:
                    path = Path(td) / "sample.pdf"
                    sample(path, interior=scenario == "interior", colour=scenario == "colour")
                    report = summarize_issues(await service.run_inspect(path, color_scan=scenario == "colour"))
                    comparison = await service.preview(path, page, preset)
                    demo[scenario] = dict(status="demo", scenario=scenario, page_count=2,
                                          filename="TIDELINES · InkCap sample", file_size_bytes=path.stat().st_size,
                                          preset=preset, pre_inspect=report, preview=comparison)
        return demo[scenario]

    @app.post("/api/jobs/{job_id}/layout")
    async def layout(job_id: str, body: LayoutRequest, x_job_token: str | None = Header(default=None)):
        job = _require_job_token(db.get_job(job_id), x_job_token)
        if (job["status"] != "inspected" or job.get("paid_at")
                or dt.datetime.fromisoformat(job["expires_at"]) <= dt.datetime.now(dt.timezone.utc)):
            raise HTTPException(409, "Layout check unavailable for this job.")
        if body.page and body.page > job["page_count"]:
            raise HTTPException(422, "Page outside this PDF.")
        event = "layout_page" if body.page else "layout_check"
        limit = max(2 * cfg.max_pages, cfg.rate_limit_per_hour) if body.page else cfg.rate_limit_per_hour
        if db.count_recent_events(event, job["client_ip_hash"], 3600) >= limit:
            raise HTTPException(429, "Layout limit reached. Please try later.")
        db.log_event(event, job_id=job_id, client_ip_hash=job["client_ip_hash"])
        try:
            result = await service.layout(service.input_pdf_path(job_id), body.model_dump())
        except (OSError, RuntimeError, asyncio.TimeoutError) as exc:
            raise HTTPException(503, "Could not check this layout.") from exc
        if body.page is None:
            pages = result["pages"]
            # Only adjust if every page needs and can reach the same requested format.
            adjust = bool(pages) and all(row.get("can_fit") for row in pages)
            review = {
                "adjust": adjust, "id": uuid.uuid4().hex, "spec": body.model_dump(exclude={"page"}),
                "expected": result["expected"],
                "flagged": sum(bool(row["issues"]) for row in pages),
                "blocked": len(pages) != job["page_count"] or not adjust and any(
                    issue["kind"] in {"size", "geometry"} for row in pages for issue in row["issues"]),
            }
            previous = job["inspect_json"].get("layout_review", {})
            if not db.save_layout_review(job_id, review, previous.get("id")):
                raise HTTPException(409, "File or layout changed. Recheck before ordering.")
            result["review"] = review
            db.log_event("layout_completed", job_id=job_id, client_ip_hash=job["client_ip_hash"],
                         meta={"flagged": review["flagged"], "blocked": review["blocked"]})
        return JSONResponse(result, headers={"Cache-Control": "no-store"})

    @app.post("/api/jobs/{job_id}/preview")
    async def preview(job_id: str, body: CheckoutRequest, x_job_token: str | None = Header(default=None)):
        job = _require_job_token(db.get_job(job_id), x_job_token)
        if (job["status"] != "inspected" or job.get("paid_at")
                or dt.datetime.fromisoformat(job["expires_at"]) <= dt.datetime.now(dt.timezone.utc)):
            raise HTTPException(409, "Preview unavailable for this job.")
        report = job["inspect_json"]
        if body.preset not in PRESETS or report.get("unembedded_nonstandard_fonts"):
            raise HTTPException(422, "Preview not available for this file or preset.")
        review = _checked_layout(job, body)
        rows = report.get("tac_pages") or [{"page":1, "max_tac_pct":0}]
        page = max(rows, key=lambda row: (row["max_tac_pct"] > 240,
                                        row["max_tac_pct"] if row["max_tac_pct"] > 240 else 0,
                                        len(row.get("flags", [])), row["max_tac_pct"]))["page"]
        if db.count_recent_events("preview_attempt", job["client_ip_hash"], 3600) >= cfg.rate_limit_per_hour:
            raise HTTPException(429, "Preview limit reached. Please try later.")
        context = {"platform": body.platform, "guidance": print_guidance(report)[body.platform]}
        db.log_event("preview_attempt", job_id=job_id, client_ip_hash=job["client_ip_hash"], meta=context)
        try:
            result = await service.preview(service.input_pdf_path(job_id), page, body.preset)
        except (OSError, RuntimeError, asyncio.TimeoutError) as exc:
            db.log_event("preview_failed", job_id=job_id, meta=context)
            raise HTTPException(503, "Could not render this preview.") from exc
        if review and not matches_layout_size(result.get("size"), review["expected"]):
            blocked = dict(review, blocked=True, id=uuid.uuid4().hex)
            db.save_layout_review(job_id, blocked, review["id"])
            raise HTTPException(422, "Preview size differs from the checked target. Recheck the layout.")
        if review and review["adjust"]:
            verified = dict(review, previewed=body.preset if result.get("passed") else None)
            if not db.save_layout_review(job_id, verified, review["id"]):
                raise HTTPException(409, "Layout changed. Please preview the current settings.")
        db.log_event("preview_completed", job_id=job_id, meta={
            **context, "page": page, "preset": body.preset, "passed": bool(result.get("passed")),
        })
        return JSONResponse(result, headers={"Cache-Control":"no-store"})

    @app.post("/api/dpi")
    async def dpi_report(request: Request):
        if request.headers.get("content-type", "").split(";")[0] != "application/pdf":
            raise HTTPException(415, "PDF required.")
        limit = cfg.max_upload_bytes
        size = request.headers.get("content-length", "")
        if size and (not size.isdecimal() or len(size) > 12 or int(size) > limit):
            raise HTTPException(413, "File too large.")
        ip = _req_ip_hash(request)
        if db.count_recent_events("dpi_attempt", ip, 3600) >= cfg.rate_limit_per_hour:
            raise HTTPException(429, "Hourly limit reached.")
        db.log_event("dpi_attempt", client_ip_hash=ip)
        with tempfile.TemporaryDirectory(prefix="inkcap-dpi-") as folder:
            path = Path(folder) / "input.pdf"
            written = 0
            with path.open("wb") as target:
                async for chunk in request.stream():
                    written += len(chunk)
                    if written > limit:
                        raise HTTPException(413, "File too large.")
                    target.write(chunk)
            if not written:
                raise HTTPException(400, "Empty PDF.")
            try:
                result = await service.dpi_only(path, request.is_disconnected)
            except asyncio.TimeoutError as exc:
                raise HTTPException(504, "Check timed out. Try a smaller section.") from exc
            except RuntimeError as exc:
                raise HTTPException(422, "PDF could not be scanned. Try a smaller section.") from exc
        if "error" in result:
            raise HTTPException(400, result["error"])
        db.log_event("dpi_completed", client_ip_hash=ip,
                     meta={"pages": result["pages"], "findings": len(result["issues"])})
        return JSONResponse(result, headers={"Cache-Control": "no-store"})

    @app.post("/api/inspect")
    async def inspect_upload(
        request: Request,
        file: UploadFile = File(...),
        preset: str = Form("ingramspark_cover"),
        touch: str = Form(""),
        after_sample: Literal["cover", "interior", "colour"] | None = Form(None),
        after_notice: bool = Form(False),
        color_scan: bool = Form(False),
        revision_of: str | None = Form(None),
        x_job_token: str | None = Header(default=None),
    ):
        request.state.acquisition = upload_touch(touch)
        original = {}
        if revision_of:
            parent = _require_job_token(db.get_job(revision_of), x_job_token)
            original = parent["inspect_json"]
            if (parent["status"] != "inspected" or not original.get("layout_review") or
                    dt.datetime.fromisoformat(parent["expires_at"]) <= dt.datetime.now(dt.timezone.utc)):
                raise HTTPException(409, "Previous layout unavailable. Upload as a new PDF.")
            # Preserve the manuscript's campaign, including QA, but use the current render.
            if original.get("origin"):
                request.state.acquisition.update(original["origin"])
        if preset not in PRESETS:
            raise HTTPException(status_code=400, detail=f"Unknown print preset: {preset}")

        content_len = request.headers.get("content-length")
        if content_len and content_len.isdigit():
            if int(content_len) > cfg.max_upload_bytes + 1_048_576:
                raise HTTPException(
                    status_code=413,
                    detail=f"PDF exceeds the {cfg.max_upload_bytes // (1024 * 1024)} MB upload limit.",
                )

        ip_hash = _req_ip_hash(request)
        if db.count_recent_ip_uploads(ip_hash, window_seconds=3600) >= cfg.rate_limit_per_hour:
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit exceeded (max {cfg.rate_limit_per_hour} inspections per hour). Please try again later.",
            )
        # Count every upload attempt (including invalid/corrupt/timed-out PDFs) against rate limit
        acquisition = request.state.acquisition
        db.log_event("inspect_attempt", client_ip_hash=ip_hash, meta={"preset": preset, "touch": acquisition})

        job_id = uuid.uuid4().hex
        access_token = secrets.token_urlsafe(24)
        jdir = service.job_dir(job_id)
        jdir.mkdir(parents=True, exist_ok=True)
        in_path = service.input_pdf_path(job_id)

        total_bytes = 0
        try:
            with in_path.open("wb") as dst:
                while True:
                    chunk = await file.read(65536)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > cfg.max_upload_bytes:
                        raise HTTPException(
                            status_code=413,
                            detail=f"PDF exceeds the {cfg.max_upload_bytes // (1024 * 1024)} MB upload limit.",
                        )
                    dst.write(chunk)
            if total_bytes == 0:
                raise HTTPException(status_code=400, detail="Uploaded file is empty.")

            try:
                page_count = validate_pdf_file(
                    in_path,
                    cfg.max_pages,
                    max_page_dim_in=cfg.max_page_dim_in,
                    max_page_area_sq_in=cfg.max_page_area_sq_in,
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc

            try:
                report_dict = await service.run_inspect(in_path, color_scan=color_scan)
            except asyncio.TimeoutError as exc:
                logger.warning("Inspect timeout for job %s", job_id)
                raise HTTPException(status_code=504, detail="PDF inspection timed out. Try a smaller file.") from exc
            except FileNotFoundError as exc:
                logger.error("Ghostscript missing during inspect: %s", exc)
                raise HTTPException(status_code=503, detail="PDF preflight engine is temporarily unavailable.") from exc
            except Exception as exc:
                logger.exception("Inspect failed for job %s", job_id)
                raise HTTPException(status_code=422, detail="Could not inspect this PDF file.") from exc
        except HTTPException:
            shutil.rmtree(jdir, ignore_errors=True)
            raise
        finally:
            await file.close()

        # Avoid applying four-sided cover bleed to an entire book by default.
        if page_count > 1 and preset == "ingramspark_cover":
            preset = "no_bleed_cmyk"
        series = original.get("series", revision_of or job_id)
        report_dict = dict(report_dict, series=series, revision_of=revision_of,
                           origin={k: v for k, v in acquisition.items() if k != "view"})
        safe_name = sanitize_filename(file.filename)
        job = db.create_job(
            job_id=job_id,
            access_token=access_token,
            original_filename=safe_name,
            file_size_bytes=total_bytes,
            page_count=page_count,
            preset=preset,
            inspect_report=report_dict,
            client_ip_hash=ip_hash,
            ttl_hours=cfg.file_ttl_hours,
        )
        summary = summarize_issues(report_dict)
        db.log_event(
            "inspect_completed",
            job_id=job_id,
            client_ip_hash=ip_hash,
            meta={
                "passed_strict": summary["passed_strict"],
                "can_auto_fix": summary["can_auto_fix"],
                "repair_scope": summary["repair_scope"],
                "touch": acquisition,
                "after_sample": after_sample,
                "series": series,
                "revision": bool(revision_of),
                "after_notice": after_notice and not revision_of,
                "max_tac_pct": summary["max_tac_pct"],
                "defect_count": summary["defect_count"],
                "page_count": page_count,
                "preset": preset,
            },
        )
        return {
            **_public_job_view(job, access_token),
            "token": access_token,
        }

    @app.get("/api/jobs/{job_id}")
    async def get_job_status(
        job_id: str,
        background_tasks: BackgroundTasks,
        token: str | None = Query(default=None),
        sync: int = Query(default=0),
        x_job_token: str | None = Header(default=None),
    ):
        tok = token or x_job_token
        job = _require_job_token(db.get_job(job_id), tok)
        if sync and job["status"] == "checkout_pending" and job.get("creem_checkout_id"):
            is_paid, order_id = await checkout_status_checker(
                api_base=cfg.creem_api_base,
                api_key=cfg.creem_api_key,
                checkout_id=job["creem_checkout_id"],
            )
            if is_paid:
                transitioned, job = db.mark_paid_if_unpaid(job_id, order_id)
                if transitioned and job:
                    db.log_event(
                        "payment_completed",
                        job_id=job_id,
                        client_ip_hash=job.get("client_ip_hash"),
                        meta={"order_id": order_id, "preset": job["preset"], "source": "sync_fallback"},
                    )
        if job and job["status"] == "paid":
            background_tasks.add_task(service.process_paid_job, job_id)
        return _public_job_view(job, tok or "")

    def _format_license_public(summary: dict[str, Any], lang: str = "en") -> dict[str, Any]:
        return {
            **summary,
            "tier_label": "已有授权" if lang == "zh" else "Existing license",
        }

    def _validate_job_for_fix(job: dict[str, Any], body: CheckoutRequest) -> tuple[dict[str, Any], str]:
        if job["status"] == "expired":
            raise HTTPException(status_code=410, detail="This file has expired. Please upload your PDF again.")
        if body.preset not in PRESETS:
            raise HTTPException(status_code=400, detail=f"Unknown print preset: {body.preset}")
        if job.get("paid_at") or job["status"] in ("paid", "processing"):
            raise HTTPException(
                status_code=409,
                detail=(
                    f"This file has already been paid (Job ID: {job['id']}). "
                    "Please do not pay again — refresh status or contact support for assistance/refund."
                ),
            )
        nonstd_fonts = list((job.get("inspect_json") or {}).get("unembedded_nonstandard_fonts") or [])
        if nonstd_fonts:
            names = ", ".join(nonstd_fonts)
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Cannot start paid fix: missing custom font data ({names}) is not embedded in this PDF "
                    "and would be substituted with a different font. Re-export your PDF with all fonts embedded "
                    "and upload again — no charge was made."
                ),
            )
        remaining = dt.datetime.fromisoformat(job["expires_at"]) - dt.datetime.now(dt.timezone.utc)
        if remaining <= dt.timedelta(minutes=20):
            raise HTTPException(410, "File expires soon. Upload again before checkout.")
        findings = summarize_issues(job["inspect_json"])
        advice = findings["guidance"][body.platform]
        if advice in ("clear", "manual"):
            raise HTTPException(422, "No paid fix recommended. Check the free report.")
        if not body.confirmed:
            raise HTTPException(422, "Please confirm the output settings before checkout.")
        if advice == "optional" and not body.optional_conversion:
            raise HTTPException(422, "Conversion is optional. Choose it explicitly to continue.")
        if advice == "partial" and not body.acknowledged_low_dpi:
            raise HTTPException(422, "Please acknowledge that conversion cannot restore image detail.")
        _checked_layout(job, body, checkout=True)
        return findings, advice

    @app.post("/api/licenses/redeem")
    async def redeem_license_api(body: LicenseRedeemRequest, request: Request):
        ip_hash = _req_ip_hash(request)
        if db.count_recent_events("license_redeem_attempt", ip_hash, window_seconds=3600) >= 20:
            raise HTTPException(status_code=429, detail="Too many redemption attempts. Please try again later.")
        db.log_event("license_redeem_attempt", client_ip_hash=ip_hash)
        code = normalize_license_code(body.code)
        email = normalize_email(body.email)
        if not is_valid_code_format(code):
            raise HTTPException(status_code=400, detail="Please enter a valid license code.")
        if not is_valid_email(email):
            raise HTTPException(status_code=400, detail="Please enter a valid email address.")
        outcome, summary = db.redeem_license(code, email)
        if outcome == "not_found":
            raise HTTPException(status_code=404, detail="Redemption code not found. Please check for typos.")
        if outcome == "revoked":
            raise HTTPException(status_code=403, detail="This redemption code has been revoked or refunded.")
        if outcome == "already_redeemed_other":
            raise HTTPException(
                status_code=409,
                detail="This code has already been redeemed by a different email address. Use the original email or contact support.",
            )
        if outcome == "closed":
            raise HTTPException(status_code=410, detail="New code activations are closed.")
        lang = resolve_lang(request)
        db.log_event(
            "license_redeemed",
            client_ip_hash=ip_hash,
            meta={"tier": summary["tier"], "outcome": outcome},
        )
        return JSONResponse(
            {"ok": True, "outcome": outcome, "license": _format_license_public(summary, lang)},
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/licenses/status")
    async def license_status_api(
        request: Request,
        code: str | None = Query(default=None),
        x_license_code: str | None = Header(default=None),
    ):
        ip_hash = _req_ip_hash(request)
        if db.count_recent_events("license_status_attempt", ip_hash, window_seconds=3600) >= 60:
            raise HTTPException(status_code=429, detail="Too many license lookup requests. Please try again later.")
        db.log_event("license_status_attempt", client_ip_hash=ip_hash)
        cleaned = normalize_license_code(code or x_license_code)
        if not is_valid_code_format(cleaned):
            raise HTTPException(status_code=400, detail="Please enter a valid license code.")
        summary = db.get_license_summary(cleaned)
        if not summary:
            raise HTTPException(status_code=404, detail="License code not found.")
        lang = resolve_lang(request)
        return JSONResponse(
            {"ok": True, "license": _format_license_public(summary, lang)},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/jobs/{job_id}/unlock-with-license")
    async def unlock_job_with_license_api(
        job_id: str,
        body: LicenseUnlockRequest,
        request: Request,
        background_tasks: BackgroundTasks,
        token: str | None = Query(default=None),
        x_job_token: str | None = Header(default=None),
    ):
        tok = token or x_job_token
        job = _require_job_token(db.get_job(job_id), tok)
        if job["status"] == "ready":
            return {"status": "ready", "job": _public_job_view(job, tok or "")}
        ip_hash = _req_ip_hash(request)
        if db.count_recent_events("license_unlock_attempt", ip_hash, window_seconds=3600) >= 30:
            raise HTTPException(status_code=429, detail="Too many unlock attempts. Please try again later.")
        db.log_event("license_unlock_attempt", job_id=job_id, client_ip_hash=ip_hash)
        findings, advice = _validate_job_for_fix(job, body)
        code = normalize_license_code(body.license_code)
        if not is_valid_code_format(code):
            raise HTTPException(status_code=400, detail="Please enter a valid license code.")
        outcome, unlocked_job, summary = db.unlock_job_with_license(
            job_id=job_id,
            preset=body.preset,
            review_id=body.layout_id,
            raw_code=code,
        )
        if outcome == "not_found":
            raise HTTPException(status_code=404, detail="License code not found.")
        if outcome == "revoked":
            raise HTTPException(status_code=403, detail="This license code has been revoked or refunded.")
        if outcome == "not_redeemed":
            raise HTTPException(
                status_code=409,
                detail="Only previously activated licenses can unlock files.",
            )
        if outcome == "quota_exceeded":
            raise HTTPException(
                status_code=429,
                detail=(
                    f"Monthly license quota reached ({summary['used_this_month']}/{summary['monthly_limit']} used "
                    f"in {summary['usage_month']}). Resets on {summary['resets_on']} UTC."
                ),
            )
        if outcome != "unlocked" or not unlocked_job:
            raise HTTPException(status_code=409, detail="Job state changed or already paid. Refresh status.")

        db.log_event(
            "license_unlock",
            job_id=job_id,
            client_ip_hash=ip_hash,
            meta={
                "preset": body.preset,
                "platform": body.platform,
                "guidance": advice,
                "tier": summary["tier"],
                "usage_month": summary["usage_month"],
                "critical_dpi_acknowledged": bool(findings["critical_dpi"]),
            },
        )
        background_tasks.add_task(service.process_paid_job, job_id)
        lang = resolve_lang(request)
        return JSONResponse(
            {
                "ok": True,
                "job": _public_job_view(unlocked_job, tok or ""),
                "license": _format_license_public(summary, lang),
            },
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/jobs/{job_id}/checkout")
    async def start_checkout(
        job_id: str,
        body: CheckoutRequest,
        request: Request,
        token: str | None = Query(default=None),
        x_job_token: str | None = Header(default=None),
    ):
        tok = token or x_job_token
        job = _require_job_token(db.get_job(job_id), tok)
        request.state.checkout_job = job_id
        if job["status"] == "expired":
            raise HTTPException(status_code=410, detail="This file has expired. Please upload your PDF again.")
        if body.preset not in PRESETS:
            raise HTTPException(status_code=400, detail=f"Unknown print preset: {body.preset}")
        if job["status"] == "ready":
            return {"status": "ready", "download_url": f"/api/jobs/{job_id}/download?token={tok}"}
        if job["status"] == "checkout_pending" and job.get("creem_checkout_url"):
            if job["preset"] != body.preset:
                raise HTTPException(status_code=409, detail="Checkout already started. Upload again to change the preset.")
            remaining = dt.datetime.fromisoformat(job["expires_at"]) - dt.datetime.now(dt.timezone.utc)
            if remaining <= dt.timedelta(minutes=20):
                raise HTTPException(410, "File expires soon. Upload again before checkout.")
            return {"checkout_id": job["creem_checkout_id"], "checkout_url": job["creem_checkout_url"]}
        findings, advice = _validate_job_for_fix(job, body)
        if not db.reserve_checkout(job_id, body.preset, body.layout_id):
            raise HTTPException(409, "Checkout already in progress. Refresh the job status.")
        success_url = f"{cfg.public_base_url}/?job={job_id}&token={tok}&paid=1"
        try:
            session: CheckoutSession = await checkout_creator(
                api_base=cfg.creem_api_base,
                api_key=cfg.creem_api_key,
                product_id=cfg.creem_product_id,
                job_id=job_id,
                preset=body.preset,
                success_url=success_url,
            )
        except (Exception, asyncio.CancelledError) as exc:
            db.finish_checkout(job_id, previous=job["preset"])
            if not isinstance(exc, CreemError):
                raise
            logger.warning("Creem checkout creation failed for job %s: %s", job_id, exc)
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        db.finish_checkout(job_id, session.checkout_id, session.checkout_url)
        db.log_event(
            "checkout_started",
            job_id=job_id,
            client_ip_hash=_req_ip_hash(request),
            meta={"preset": body.preset, "checkout_id": session.checkout_id, "platform": body.platform,
                  "guidance": advice, "critical_dpi_acknowledged": bool(findings["critical_dpi"])},
        )
        return {
            "checkout_id": session.checkout_id,
            "checkout_url": session.checkout_url,
        }

    @app.post("/api/webhooks/creem")
    async def creem_webhook(
        request: Request,
        background_tasks: BackgroundTasks,
        creem_signature: str | None = Header(default=None, alias="creem-signature"),
    ):
        raw_body = await request.body()
        if not verify_creem_signature(raw_body, creem_signature, cfg.creem_webhook_secret):
            logger.warning("Rejected Creem webhook with invalid signature")
            raise HTTPException(status_code=401, detail="Invalid Creem webhook signature.")

        try:
            event_type, job_id, order_id = parse_checkout_completed(
                raw_body,
                expected_product_id=cfg.creem_product_id,
            )
        except CreemError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        if not job_id:
            logger.info("Ignored Creem webhook event=%s (non-matching event/status/product)", event_type)
            return JSONResponse({"ok": True, "ignored_event": event_type})

        transitioned, job = db.mark_paid_if_unpaid(job_id, order_id)
        if not job:
            logger.warning("Creem webhook referenced unknown job_id=%s order_id=%s", job_id, order_id)
            return JSONResponse({"ok": True, "warning": "job_not_found"})

        if transitioned:
            logger.info("Payment confirmed via Creem webhook: job_id=%s order_id=%s", job_id, order_id)
            db.log_event(
                "payment_completed",
                job_id=job_id,
                client_ip_hash=job.get("client_ip_hash"),
                meta={"order_id": order_id, "preset": job["preset"]},
            )
            background_tasks.add_task(service.process_paid_job, job_id)
            return JSONResponse({"ok": True, "job_id": job_id, "status": "paid"})

        existing_order = job.get("creem_order_id")
        is_dup_order = bool(order_id and existing_order and order_id != existing_order)
        if is_dup_order:
            logger.warning(
                "Duplicate payment received for already-paid job_id=%s: existing_order=%s duplicate_order=%s",
                job_id,
                existing_order,
                order_id,
            )
            db.log_event(
                "duplicate_payment",
                job_id=job_id,
                client_ip_hash=job.get("client_ip_hash"),
                meta={"existing_order_id": existing_order, "duplicate_order_id": order_id},
            )
        return JSONResponse(
            {
                "ok": True,
                "job_id": job_id,
                "already_processed": True,
                "duplicate_payment": is_dup_order,
                "status": job["status"],
            }
        )

    @app.get("/api/jobs/{job_id}/download")
    async def download_fixed(
        job_id: str,
        request: Request,
        token: str | None = Query(default=None),
        x_job_token: str | None = Header(default=None),
    ):
        tok = token or x_job_token
        job = _require_job_token(db.get_job(job_id), tok)
        if job["status"] != "ready":
            raise HTTPException(status_code=409, detail=f"Fixed PDF is not ready yet (status: {job['status']}).")
        out_path = service.output_pdf_path(job_id)
        if dt.datetime.fromisoformat(job["expires_at"]) <= dt.datetime.now(dt.timezone.utc) or not out_path.exists():
            raise HTTPException(status_code=410, detail="Fixed PDF has expired and been deleted.")
        db.increment_downloads(job_id)
        db.log_event(
            "download_completed",
            job_id=job_id,
            client_ip_hash=_req_ip_hash(request),
            meta={"preset": job["preset"]},
        )
        sent = BackgroundTasks()
        if "range" not in request.headers:
            # Successful full response at the server, not proof of client receipt.
            sent.add_task(db.log_event, "delivery_sent", job_id=job_id)
        return FileResponse(
            background=sent,
            path=out_path,
            media_type="application/pdf",
            filename=fixed_download_name(job["original_filename"], job["preset"]),
        )

    @app.post("/api/recover")
    async def recover_paid_order(
        body: RecoverRequest,
        request: Request,
        background_tasks: BackgroundTasks,
    ):
        ip_hash = _req_ip_hash(request)
        if db.count_recent_events("recover_attempt", ip_hash, window_seconds=3600) >= 20:
            raise HTTPException(status_code=429, detail="Too many recovery attempts. Please try again later.")
        db.log_event("recover_attempt", client_ip_hash=ip_hash)
        ref = body.order_ref.strip()
        if len(ref) < 6 or len(ref) > 128:
            raise HTTPException(status_code=400, detail="Please enter a valid Creem Order ID (e.g. ord_...).")
        job = db.find_paid_job_by_order_ref(ref)
        if not job:
            raise HTTPException(
                status_code=404,
                detail="No active paid order found for that Creem Order ID (files are automatically deleted after 24 hours).",
            )
        if job["status"] == "paid":
            background_tasks.add_task(service.process_paid_job, job["id"])
        return {
            **_public_job_view(job, job["access_token"]),
            "token": job["access_token"],
        }

    @app.get("/admin/dashboard", include_in_schema=False)
    async def dashboard():
        if not cfg.admin_metrics_token:
            raise HTTPException(status_code=404)
        return FileResponse(APP_DIR / "templates" / "dashboard.html",
                            headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"})

    def _require_admin(authorization: str | None) -> None:
        if not cfg.admin_metrics_token:
            raise HTTPException(status_code=404, detail="Admin endpoint disabled.")
        expected = f"Bearer {cfg.admin_metrics_token}"
        if not authorization or not hmac.compare_digest(authorization.strip(), expected):
            raise HTTPException(status_code=401, detail="Unauthorized.")

    @app.get("/api/admin/metrics")
    def admin_metrics(authorization: str | None = Header(default=None), start: dt.date | None = None):
        _require_admin(authorization)
        try:
            metrics = db.experiment_metrics(start)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Invalid start date.") from exc
        return JSONResponse(metrics, headers={"Cache-Control": "no-store"})

    @app.get("/api/admin/licenses/stats")
    def admin_license_stats(authorization: str | None = Header(default=None)):
        _require_admin(authorization)
        return JSONResponse(db.license_admin_stats(), headers={"Cache-Control": "no-store"})

    @app.post("/api/admin/licenses/seed")
    def admin_seed_licenses(
        body: AdminSeedLicensesRequest,
        authorization: str | None = Header(default=None),
    ):
        _require_admin(authorization)
        entries: list[dict[str, Any]] = []
        for item in body.codes:
            tier_info = LICENSE_TIERS.get(item.tier)
            limit_val = item.monthly_limit if item.monthly_limit is not None else (tier_info["monthly_limit"] if tier_info else None)
            if not limit_val or limit_val < 1:
                raise HTTPException(status_code=400, detail=f"Unknown tier or invalid monthly_limit: {item.tier}")
            entries.append({
                "code": item.code,
                "tier": item.tier,
                "monthly_limit": int(limit_val),
                "source": item.source,
                "notes": item.notes,
            })
        generated: list[str] = []
        if body.generate_count > 0:
            if not body.generate_tier or body.generate_tier not in LICENSE_TIERS:
                raise HTTPException(status_code=400, detail="Invalid generate_tier.")
            tier_info = LICENSE_TIERS[body.generate_tier]
            generated = generate_unique_codes(body.generate_tier, body.generate_count, prefix=body.generate_prefix)
            for code in generated:
                entries.append({
                    "code": code,
                    "tier": body.generate_tier,
                    "monthly_limit": tier_info["monthly_limit"],
                    "source": body.source,
                    "notes": body.notes,
                })
        if not entries:
            raise HTTPException(status_code=400, detail="No codes supplied or generated.")
        result = db.seed_licenses(entries)
        return JSONResponse(
            {**result, "generated_codes": generated},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/admin/licenses/revoke")
    def admin_revoke_licenses(
        body: AdminRevokeLicensesRequest,
        authorization: str | None = Header(default=None),
    ):
        _require_admin(authorization)
        if not body.codes:
            raise HTTPException(status_code=400, detail="No codes provided.")
        result = db.revoke_licenses(body.codes, reason=body.reason)
        return JSONResponse(result, headers={"Cache-Control": "no-store"})

    return app


app = create_app()
