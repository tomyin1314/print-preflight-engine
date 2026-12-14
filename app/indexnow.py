"""Notify IndexNow of changes to InkCap's public English pages at deployment."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re

import httpx

from app.config import Settings
from app.i18n import SEO_COPY, get_copy

log = logging.getLogger(__name__)
ORIGIN = "https://inkcappdf.com"
ENDPOINT = "https://api.indexnow.org/indexnow"


def load_key(cfg: Settings) -> str | None:
    # Opt in only on the verified host. The public proof is kept outside Git.
    path = cfg.data_dir / "indexnow.key"
    if cfg.public_base_url != ORIGIN or not path.is_file():
        return None
    key = path.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[0-9a-f]{32}", key):
        log.error("Invalid IndexNow key format, notifications disabled")
        return None
    return key


def fingerprints(cfg: Settings) -> dict[str, str]:
    copy = get_copy("en", brand=cfg.brand_name, price_display=cfg.price_usd_display,
                    ttl_hours=cfg.file_ttl_hours, max_upload_mb=cfg.max_upload_bytes // 1048576,
                    max_pages=cfg.max_pages)
    home = {k: v for k, v in copy.items() if k.startswith("hero_") or
            k in ("page_title_home", "meta_desc_home", "faqs", "proof_cards")}
    pages = {"/": home}
    pages.update({"/" + slug: page for slug, page in SEO_COPY["en"].items()
                  if re.fullmatch(r"[a-z0-9-]+", slug)})
    return {ORIGIN + path: hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()
            for path, content in pages.items()}


async def notify(cfg: Settings, key: str) -> None:
    # Give the single production worker time to start serving the proof.
    await asyncio.sleep(8)
    await submit_changes(cfg, key)


async def submit_changes(cfg: Settings, key: str) -> None:
    state = cfg.data_dir / "indexnow.json"
    try:
        current = fingerprints(cfg)
        previous = json.loads(state.read_text(encoding="utf-8"))["pages"] if state.exists() else {}
        changed = [url for url, digest in current.items() if previous.get(url) != digest]
        if not changed:
            return
        async with httpx.AsyncClient(timeout=12) as client:
            proof = await client.get(f"{ORIGIN}/{key}.txt")
            if proof.status_code != 200 or proof.text.strip() != key:
                log.warning("IndexNow skipped because the public key did not match")
                return
            response = await client.post(ENDPOINT, json={
                "host": "inkcappdf.com", "key": key, "urlList": changed,
            })
        log.info("IndexNow HTTP %d for %d public URLs", response.status_code, len(changed))
        if response.status_code in (200, 202):
            tmp = state.with_suffix(".tmp")
            receipt = {"status": response.status_code, "urls": changed, "pages": current}
            tmp.write_text(json.dumps(receipt, sort_keys=True), encoding="utf-8")
            tmp.replace(state)
        else:
            log.warning("IndexNow rejected the batch (HTTP %d)", response.status_code)
    except (OSError, ValueError, httpx.HTTPError) as exc:
        log.warning("IndexNow notification failed (%s)", type(exc).__name__)
