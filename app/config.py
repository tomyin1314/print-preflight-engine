"""Runtime configuration and print preset definitions for InkCap."""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, replace
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
PROFILES_DIR = ROOT_DIR / "profiles"

# Inclusive paperback page ceiling and minimum inside margin in PDF points.
KDP_GUTTER_PT = ((150, 27), (300, 36), (500, 45), (700, 54), (828, 63))


@dataclass(frozen=True)
class PrintPreset:
    id: str
    label: str
    subtitle: str
    bleed_mode: str
    color_mode: str
    target_icc: str
    source_cmyk_icc: str
    condition_id: str
    condition_desc: str
    max_tac_pct: float


PRESETS: dict[str, PrintPreset] = {
    "ingramspark_cover": PrintPreset(
        id="ingramspark_cover",
        label="IngramSpark / KDP Cover (Color CMYK)",
        subtitle='Adds 0.125" mirror bleed on all 4 sides · PDF/X-1a:2001 · ≤240% TAC · No crop marks',
        bleed_mode="all4",
        color_mode="cmyk",
        target_icc="CGATS21_CRPC1.icc",
        source_cmyk_icc="GRACoL2006_Coated1v2.icc",
        condition_id="CGATS21_CRPC1",
        condition_desc="CGATS21 CRPC1 (240% max ink limit)",
        max_tac_pct=240.0,
    ),
    "kdp_color_interior": PrintPreset(
        id="kdp_color_interior",
        label="KDP / IngramSpark Color Interior",
        subtitle='Alternating 0.125" outer/top/bottom bleed (no bleed at binding) · PDF/X-1a:2001 · ≤240% TAC',
        bleed_mode="kdp_interior",
        color_mode="cmyk",
        target_icc="CGATS21_CRPC1.icc",
        source_cmyk_icc="GRACoL2006_Coated1v2.icc",
        condition_id="CGATS21_CRPC1",
        condition_desc="CGATS21 CRPC1 (240% max ink limit)",
        max_tac_pct=240.0,
    ),
    "kdp_bw_interior": PrintPreset(
        id="kdp_bw_interior",
        label="KDP / IngramSpark B&W Interior (Pure K=100%)",
        subtitle='DeviceGray PDF/X-1a:2001 · Solid 100% black vector text · 0.125" outer bleed',
        bleed_mode="kdp_interior",
        color_mode="gray",
        target_icc="CGATS21_CRPC1.icc",
        source_cmyk_icc="GRACoL2006_Coated1v2.icc",
        condition_id="CGATS21_CRPC1",
        condition_desc="CGATS21 CRPC1 (B&W DeviceGray K=100%)",
        max_tac_pct=240.0,
    ),
    "no_bleed_cmyk": PrintPreset(
        id="no_bleed_cmyk",
        label="Already Sized With Bleed (Keep Dimensions)",
        subtitle="Preserves exact TrimBox/MediaBox · Converts to PDF/X-1a:2001 · ≤240% TAC · Strips ICC/RGB",
        bleed_mode="none",
        color_mode="cmyk",
        target_icc="CGATS21_CRPC1.icc",
        source_cmyk_icc="GRACoL2006_Coated1v2.icc",
        condition_id="CGATS21_CRPC1",
        condition_desc="CGATS21 CRPC1 (240% max ink limit)",
        max_tac_pct=240.0,
    ),
}


PRESETS["no_bleed_gray"] = replace(
    PRESETS["kdp_bw_interior"], id="no_bleed_gray", bleed_mode="none",
    label="Black & white · Keep dimensions", subtitle="Preserve page size and convert to grayscale.",
)


ALLOWED_CLIENT_IP_HEADERS: frozenset[str] = frozenset(
    {"", "x-forwarded-for", "cf-connecting-ip", "fly-client-ip", "x-real-ip"}
)


def _load_or_create_ip_salt(data_dir: Path) -> str:
    """Return a non-placeholder IP rate-limit salt persisted under data_dir across restarts."""
    env_salt = os.environ.get("IP_HASH_SALT", "").strip()
    if env_salt and not env_salt.lower().startswith(("change_me", "replace_", "example")):
        return env_salt
    salt_file = data_dir / ".ip_salt"
    try:
        if salt_file.exists():
            stored = salt_file.read_text(encoding="utf-8").strip()
            if len(stored) >= 16:
                return stored
        data_dir.mkdir(parents=True, exist_ok=True)
        generated = secrets.token_hex(32)
        salt_file.write_text(generated + "\n", encoding="utf-8")
        if os.name != "nt":
            os.chmod(salt_file, 0o600)
        return generated
    except OSError:
        return secrets.token_hex(32)


@dataclass(frozen=True)
class Settings:
    brand_name: str
    public_base_url: str
    data_dir: Path
    db_path: Path
    agpl_source_url: str
    support_email: str
    price_usd_display: str
    max_upload_bytes: int
    max_pages: int
    max_page_dim_in: float
    max_page_area_sq_in: float
    max_concurrent_jobs: int
    inspect_timeout_sec: int
    fix_timeout_sec: int
    rate_limit_per_hour: int
    file_ttl_hours: int
    client_ip_header: str
    ip_hash_salt: str
    creem_api_key: str
    creem_product_id: str
    creem_webhook_secret: str
    creem_api_base: str
    admin_metrics_token: str
    gs_bin: str | None


def load_settings() -> Settings:
    data_dir = Path(os.environ.get("INKCAP_DATA_DIR", str(ROOT_DIR / "var" / "data"))).resolve()
    db_path = Path(os.environ.get("INKCAP_DB_PATH", str(data_dir / "inkcap.sqlite3"))).resolve()
    test_mode = os.environ.get("CREEM_TEST_MODE", "").strip().lower() in ("1", "true", "yes")
    raw_ip_hdr = os.environ.get("CLIENT_IP_HEADER", "").strip().lower()
    if raw_ip_hdr == "none":
        raw_ip_hdr = ""
    if not raw_ip_hdr and os.environ.get("TRUST_PROXY_HEADERS", "").strip().lower() in ("1", "true", "yes"):
        # Legacy fallback only trusts rightmost X-Forwarded-For, never arbitrary CF/Fly headers
        raw_ip_hdr = "x-forwarded-for"
    if raw_ip_hdr not in ALLOWED_CLIENT_IP_HEADERS:
        raise ValueError(
            f"Unsupported CLIENT_IP_HEADER={raw_ip_hdr!r}; allowed: {sorted(h for h in ALLOWED_CLIENT_IP_HEADERS if h)}"
        )
    default_creem_base = "https://test-api.creem.io" if test_mode else "https://api.creem.io"
    return Settings(
        brand_name=os.environ.get("INKCAP_BRAND_NAME", "InkCap"),
        public_base_url=os.environ.get("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/"),
        data_dir=data_dir,
        db_path=db_path,
        agpl_source_url=os.environ.get(
            "AGPL_SOURCE_URL", "https://github.com/tomyin1314/print-preflight-engine"
        ),
        support_email=os.environ.get("SUPPORT_EMAIL", ""),
        price_usd_display=os.environ.get("PRICE_USD_DISPLAY", "$9"),
        max_upload_bytes=int(os.environ.get("MAX_UPLOAD_MB", "50")) * 1024 * 1024,
        max_pages=int(os.environ.get("MAX_PAGES", "120")),
        max_page_dim_in=float(os.environ.get("MAX_PAGE_DIM_IN", "24.0")),
        max_page_area_sq_in=float(os.environ.get("MAX_PAGE_AREA_SQ_IN", "320.0")),
        max_concurrent_jobs=max(1, int(os.environ.get("MAX_CONCURRENT_JOBS", "1"))),
        inspect_timeout_sec=int(os.environ.get("INSPECT_TIMEOUT_SEC", "60")),
        fix_timeout_sec=int(os.environ.get("FIX_TIMEOUT_SEC", "180")),
        rate_limit_per_hour=int(os.environ.get("RATE_LIMIT_PER_HOUR", "12")),
        file_ttl_hours=int(os.environ.get("FILE_TTL_HOURS", "24")),
        client_ip_header=raw_ip_hdr,
        ip_hash_salt=_load_or_create_ip_salt(data_dir),
        creem_api_key=os.environ.get("CREEM_API_KEY", "").strip(),
        creem_product_id=os.environ.get("CREEM_PRODUCT_ID", "").strip(),
        creem_webhook_secret=os.environ.get("CREEM_WEBHOOK_SECRET", "").strip(),
        creem_api_base=os.environ.get("CREEM_API_BASE", default_creem_base).rstrip("/"),
        admin_metrics_token=os.environ.get("ADMIN_METRICS_TOKEN", "").strip(),
        gs_bin=os.environ.get("GS_BIN") or None,
    )
