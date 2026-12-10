"""Creem Checkout API client and HMAC-SHA256 webhook verifier (docs.creem.io)."""
from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Any

import httpx


class CreemError(RuntimeError):
    """Raised when Creem checkout creation or webhook verification fails."""


@dataclass(frozen=True)
class CheckoutSession:
    checkout_id: str
    checkout_url: str


def verify_creem_signature(raw_body: bytes, signature_header: str | None, webhook_secret: str) -> bool:
    """Verify Creem's `creem-signature` header using HMAC-SHA256 over the exact raw request bytes."""
    if not webhook_secret or not signature_header:
        return False
    expected = hmac.new(webhook_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    provided = signature_header.strip().lower()
    return hmac.compare_digest(expected, provided)


def parse_checkout_completed(
    raw_body: bytes,
    *,
    expected_product_id: str = "",
) -> tuple[str | None, str | None, str | None]:
    """Extract (event_type, job_id, order_id) from a verified Creem webhook payload.

    Returns job_id=None if the event is not a completed/paid checkout or if product_id does
    not match `expected_product_id` (prevents cross-product substitution on shared Creem accounts).
    """
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise CreemError(f"Invalid webhook JSON: {exc}") from exc

    if not isinstance(payload, dict):
        raise CreemError("Webhook payload must be a JSON object")

    event_type = str(payload.get("eventType") or payload.get("type") or "")
    obj = payload.get("object") or payload.get("data") or {}
    if not isinstance(obj, dict):
        return event_type, None, None

    if event_type != "checkout.completed":
        return event_type, None, None

    order = obj.get("order") if isinstance(obj.get("order"), dict) else {}
    status_ok = (obj.get("status") == "completed") or (order.get("status") == "paid")
    if not status_ok:
        return event_type, None, None

    if expected_product_id:
        prod_field = obj.get("product")
        order_prod = order.get("product")
        actual_pid = (
            (prod_field.get("id") if isinstance(prod_field, dict) else (str(prod_field) if prod_field else None))
            or (obj.get("product_id"))
            or (order_prod.get("id") if isinstance(order_prod, dict) else (str(order_prod) if order_prod else None))
        )
        if not actual_pid or str(actual_pid) != expected_product_id:
            return event_type, None, None

    metadata = obj.get("metadata") if isinstance(obj.get("metadata"), dict) else {}
    job_id = obj.get("request_id") or metadata.get("job_id")
    order_id = order.get("id") or obj.get("id")
    return event_type, (str(job_id) if job_id else None), (str(order_id) if order_id else None)


async def create_checkout_session(
    *,
    api_base: str,
    api_key: str,
    product_id: str,
    job_id: str,
    preset: str,
    success_url: str,
    client: httpx.AsyncClient | None = None,
) -> CheckoutSession:
    """Call POST /v1/checkouts on Creem to create a hosted one-time checkout session."""
    if not api_key or not product_id:
        raise CreemError("Creem payment is not configured (missing CREEM_API_KEY or CREEM_PRODUCT_ID).")

    url = f"{api_base.rstrip('/')}/v1/checkouts"
    headers = {
        "x-api-key": api_key,
        "Content-Type": "application/json",
    }
    body: dict[str, Any] = {
        "product_id": product_id,
        "request_id": job_id,
        "success_url": success_url,
        "metadata": {
            "job_id": job_id,
            "preset": preset,
        },
    }

    owns_client = client is None
    http = client or httpx.AsyncClient(timeout=20.0)
    try:
        resp = await http.post(url, headers=headers, json=body)
        if resp.status_code >= 400:
            raise CreemError(f"Creem API returned HTTP {resp.status_code}: {resp.text[:300]}")
        data = resp.json()
    except httpx.HTTPError as exc:
        raise CreemError(f"Creem API request failed: {exc}") from exc
    finally:
        if owns_client:
            await http.aclose()

    checkout_url = data.get("checkout_url")
    checkout_id = str(data.get("id") or "")
    if not checkout_url:
        raise CreemError("Creem API response did not include checkout_url")
    return CheckoutSession(checkout_id=checkout_id, checkout_url=str(checkout_url))


async def fetch_checkout_paid_status(
    *,
    api_base: str,
    api_key: str,
    checkout_id: str,
    client: httpx.AsyncClient | None = None,
) -> tuple[bool, str | None]:
    """Fallback reconciliation: query GET /v1/checkouts?checkout_id=... if webhook is delayed.

    Returns (is_paid, order_id). Never raises on network glitch (returns False, None).
    """
    if not api_key or not checkout_id:
        return False, None
    url = f"{api_base.rstrip('/')}/v1/checkouts"
    headers = {"x-api-key": api_key}
    owns_client = client is None
    http = client or httpx.AsyncClient(timeout=15.0)
    try:
        resp = await http.get(url, headers=headers, params={"checkout_id": checkout_id})
        if resp.status_code >= 400:
            return False, None
        data = resp.json()
    except (httpx.HTTPError, ValueError):
        return False, None
    finally:
        if owns_client:
            await http.aclose()

    if not isinstance(data, dict):
        return False, None
    order = data.get("order") if isinstance(data.get("order"), dict) else {}
    paid = (data.get("status") == "completed") or (order.get("status") == "paid")
    order_id = order.get("id") or data.get("id")
    return bool(paid), (str(order_id) if order_id else None)
