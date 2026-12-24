"""AppSumo & Lifetime Pass license definitions, code formatting, and helpers for InkCap."""
from __future__ import annotations

import datetime as dt
import re
import secrets
from typing import Any

# Unambiguous Crockford-like alphabet (omits 0, O, 1, I, L to avoid human typos).
CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s.]+\.[^@\s]{2,}$")
CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9-]{5,63}$")

MAX_STACK_CODES = 3

LICENSE_TIERS: dict[str, dict[str, Any]] = {
    "appsumo_code": {
        "id": "appsumo_code",
        "code_prefix": "ICAS",
        "qa_prefix": "ICQA",
        "label_en": "AppSumo Lifetime Pass",
        "label_zh": "AppSumo 终身版",
        "price_usd": 49,
        "monthly_limit": 20,
        "max_stack": MAX_STACK_CODES,
    },
    "appsumo_tier1": {
        "id": "appsumo_tier1",
        "code_prefix": "ICAS1",
        "qa_prefix": "ICQA1",
        "label_en": "AppSumo Lifetime · Tier 1",
        "label_zh": "AppSumo 终身版 · Tier 1",
        "price_usd": 39,
        "monthly_limit": 15,
        "max_stack": MAX_STACK_CODES,
    },
    "appsumo_tier2": {
        "id": "appsumo_tier2",
        "code_prefix": "ICAS2",
        "qa_prefix": "ICQA2",
        "label_en": "AppSumo Lifetime · Tier 2",
        "label_zh": "AppSumo 终身版 · Tier 2",
        "price_usd": 69,
        "monthly_limit": 50,
        "max_stack": MAX_STACK_CODES,
    },
}


def normalize_license_code(raw: str | None) -> str:
    """Normalize pasted license/redemption codes cleanly."""
    if not raw:
        return ""
    cleaned = raw.strip().upper()
    for dash in ("\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2212"):
        cleaned = cleaned.replace(dash, "-")
    cleaned = re.sub(r"\s+", "", cleaned)
    return cleaned


def is_valid_code_format(code: str) -> bool:
    return bool(CODE_RE.match(code))


def normalize_email(raw: str | None) -> str:
    return (raw or "").strip().lower()


def is_valid_email(email: str) -> bool:
    return bool(email and len(email) <= 254 and EMAIL_RE.match(email))


def mask_email(email: str | None) -> str | None:
    if not email or "@" not in email:
        return None
    local, domain = email.split("@", 1)
    if len(local) <= 1:
        masked_local = "*"
    elif len(local) == 2:
        masked_local = f"{local[0]}*"
    else:
        masked_local = f"{local[0]}***{local[-1]}"
    return f"{masked_local}@{domain}"


def current_usage_month(now: dt.datetime | None = None) -> str:
    ref = now or dt.datetime.now(dt.timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=dt.timezone.utc)
    else:
        ref = ref.astimezone(dt.timezone.utc)
    return ref.strftime("%Y-%m")


def next_reset_date_iso(usage_month: str) -> str:
    year_str, month_str = usage_month.split("-", 1)
    year, month = int(year_str), int(month_str)
    if month == 12:
        return f"{year + 1:04d}-01-01"
    return f"{year:04d}-{month + 1:02d}-01"


def tier_label(tier: str, *, lang: str = "en") -> str:
    info = LICENSE_TIERS.get(tier)
    if not info:
        return tier
    return info["label_zh"] if lang == "zh" else info["label_en"]


def generate_license_code(tier: str, *, prefix: str | None = None) -> str:
    info = LICENSE_TIERS.get(tier)
    if not info and not prefix:
        raise ValueError(f"Unknown license tier: {tier}")
    pfx = (prefix or info["code_prefix"]).strip().upper()
    groups = ["".join(secrets.choice(CODE_ALPHABET) for _ in range(4)) for _ in range(3)]
    return f"{pfx}-" + "-".join(groups)


def generate_unique_codes(tier: str, count: int, *, prefix: str | None = None) -> list[str]:
    if count < 1:
        return []
    seen: set[str] = set()
    result: list[str] = []
    while len(result) < count:
        code = generate_license_code(tier, prefix=prefix)
        if code not in seen:
            seen.add(code)
            result.append(code)
    return result
