"""Anonymous acquisition labels and calendar-based experiment metrics."""
from __future__ import annotations

import datetime as dt
import json
import re
from collections import Counter, defaultdict
from urllib.parse import urlsplit

from app.i18n import SEO_COPY

SHANGHAI = dt.timezone(dt.timedelta(hours=8))
MEDIA = {"organic", "referral", "social", "email", "partner", "cpc", "direct", "other"}
CAMPAIGNS = {"icc", "ink240", "bleed", "pdfx", "launch", "qa", "preflight", "fonts", "canva", "other"}
LANDINGS = {"/", *("/" + slug for slug in SEO_COPY["en"])}
REFERRERS = {
    "google.com": "google", "bing.com": "bing", "reddit.com": "reddit",
    "youtube.com": "youtube", "github.com": "github", "dev.to": "devto",
    "facebook.com": "facebook", "linkedin.com": "linkedin", "t.co": "x",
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
}
# Use the same short labels for referrers, tagged links and upload attribution.
# Keep partner identities out of the public repository and event data.
SOURCES = {
    *REFERRERS.values(), "newsletter", "designer", "indiehackers", "direct", "other",
}


def label(value, allowed, fallback="unknown"):
    if not isinstance(value, str) or not value.strip():
        return fallback
    value = value.strip().lower()
    return value if value in allowed else "other"


def source_label(value, fallback="unknown"):
    # Anonymous numeric slots can be assigned without shipping a new allowlist.
    if isinstance(value, str):
        slot = re.fullmatch(r"(partner|directory|creator)([0-9]{1,5})", value.strip().lower())
        if slot and int(slot[2]):
            return f"{slot[1]}{int(slot[2]):02d}"
    return label(value, SOURCES, fallback)


def page_touch(request, path):
    try:
        host = urlsplit(request.headers.get("referer", "")).hostname
    except ValueError:
        host = None
    channel = "direct" if not host or host == request.url.hostname else "other"
    for domain, name in REFERRERS.items():
        if host and (host == domain or host.endswith("." + domain)):
            channel = name
            break
    query = request.query_params
    source = source_label(query.get("utm_source"), channel)
    medium = "organic" if source in {"google", "bing"} else "direct" if source == "direct" else "referral"
    return {"source": source, "medium": label(query.get("utm_medium"), MEDIA, medium),
            "campaign": label(query.get("utm_campaign"), CAMPAIGNS, "none"), "landing": path}


def upload_touch(raw):
    try:
        data = json.loads(raw) if raw and len(raw) <= 512 else {}
    except (ValueError, RecursionError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    return {"source": source_label(data.get("source")),
            "medium": label(data.get("medium"), MEDIA),
            "campaign": label(data.get("campaign"), CAMPAIGNS | {"none"}),
            "landing": label(data.get("landing"), LANDINGS)}


VISIT_EVENTS = {"page_view", "sample_viewed", "file_selected", "file_too_large", "inspect_attempt", "inspect_failed"}
STAGES = {
    "inspect_completed": "inspections", "report_viewed": "reports",
    "preview_attempt": "preview_attempts", "preview_completed": "previews", "preview_failed": "preview_failed",
    "checkout_clicked": "checkout_clicks", "checkout_failed": "checkout_failed",
    "checkout_started": "checkouts", "payment_completed": "payments",
    "fix_completed": "fixes", "fix_failed": "fix_failed", "fix_failed_postcheck": "postcheck_failed",
    "duplicate_payment": "duplicate_payment", "refund_required": "refund_required",
    "download_clicked": "download_clicks", "download_completed": "downloads", "delivery_sent": "deliveries",
}


def experiment(conn, start=None):
    now = dt.datetime.now(SHANGHAI)
    start = start or now.date() - dt.timedelta(days=13)
    if start > now.date() or start.year < 2000:
        raise ValueError("Invalid experiment start")
    end = start + dt.timedelta(days=14)
    def midnight(day):
        return dt.datetime.combine(day, dt.time(), SHANGHAI).astimezone(dt.timezone.utc).isoformat()
    bounds = (midnight(start), min(midnight(end), now.astimezone(dt.timezone.utc).isoformat()))
    days = {(start + dt.timedelta(days=i)).isoformat(): Counter() for i in range(14)}
    channels, landings = defaultdict(Counter), defaultdict(Counter)
    counts, totals, qa = Counter(), Counter(), Counter()
    ips, eligible_ips, intent_ips = set(), set(), set()
    eligible, seen = {}, set()
    # Attribute later events to the original inspection, even across midnight
    # or a window boundary. Never treat the payment transport as a channel.
    rows = conn.execute("""
        SELECT e.event_type, e.job_id, e.client_ip_hash, e.created_at,
               CASE WHEN e.event_type='checkout_started' THEN json_extract(e.meta_json,'$.guidance') END AS guidance,
               CASE WHEN e.job_id IS NULL OR e.event_type='inspect_completed'
                    THEN e.meta_json ELSE i.meta_json END AS meta,
               CASE WHEN e.event_type='inspect_completed'
                     AND json_type(j.inspect_json,'$.unembedded_nonstandard_fonts')='array'
                    THEN json_array_length(j.inspect_json,'$.unembedded_nonstandard_fonts') END AS missing
          FROM funnel_events e
          LEFT JOIN funnel_events i ON i.id=(
            SELECT id FROM funnel_events WHERE job_id=e.job_id AND event_type='inspect_completed'
            ORDER BY id LIMIT 1)
          LEFT JOIN jobs j ON j.id=e.job_id AND e.event_type='inspect_completed'
         WHERE e.created_at >= ? AND e.created_at < ? ORDER BY e.created_at, e.id
    """, bounds)
    for row in rows:
        kind, job, ip = row["event_type"], row["job_id"], row["client_ip_hash"]
        counts[kind] += 1
        if kind not in STAGES and kind not in VISIT_EVENTS:
            continue
        if kind in STAGES:
            if not job or (job, kind) in seen:
                continue
            seen.add((job, kind))
        meta = json.loads(row["meta"] or "{}")
        touch = meta.get("touch") or {}
        channel = tuple(touch.get(key, "unknown") for key in ("source", "medium", "campaign"))
        landing = touch.get("landing", meta.get("path", "unknown"))
        day = dt.datetime.fromisoformat(row["created_at"]).astimezone(SHANGHAI).date().isoformat()
        stages = [STAGES.get(kind, kind)]
        # Behavioural signals only. Preserve the original experiment's eligibility and payment rules.
        if meta.get("after_sample") in {"cover", "interior", "colour"}:
            if kind == "inspect_completed":
                stages.append("after_sample_inspections")
            elif kind == "checkout_started":
                stages.append("after_sample_checkouts")
        if kind == "checkout_started":
            if (job, "preview_completed") in seen:
                stages.append("after_preview_checkouts")
            if row["guidance"] in {"optional", "fixable"}:
                stages.append(row["guidance"] + "_checkouts")
        if touch.get("campaign") == "qa":
            qa.update(stages)
            continue
        if kind == "inspect_completed":
            if ip:
                ips.add(ip)
            if meta.get("passed_strict") is False:
                stages.append("defects")
                can_fix = meta.get("can_auto_fix")
                if can_fix is None and row["missing"] is not None:
                    can_fix = row["missing"] == 0
                if can_fix is True:
                    stages.append("eligible")
                    eligible[job] = ip
                    if ip:
                        eligible_ips.add(ip)
                else:
                    stages.append("blocked" if can_fix is False else "unclassified")
        if job in eligible and kind in ("checkout_started", "payment_completed"):
            stages.append("eligible_" + STAGES[kind])
            if kind == "checkout_started" and eligible[job]:
                intent_ips.add(eligible[job])
        for bucket in (totals, channels[channel], landings[landing], days[day]):
            bucket.update(stages)
    # Count only same-window tasks with all three server milestones.
    # Neither refund review nor the customer's receipt can be inferred from a download request.
    delivered = sum(
        all((job, stage) in seen for stage in ("payment_completed", "fix_completed", "delivery_sent"))
        and not any((job, stage) in seen for stage in ("refund_required", "duplicate_payment"))
        for job in eligible
    )
    status = dict(conn.execute("SELECT status, COUNT(*) FROM jobs WHERE created_at>=? AND created_at<? GROUP BY status", bounds))
    complete = end <= now.date()
    rules = {"pass_min_inspections": 30, "pass_min_payments": 2, "pass_alt_checkouts": 8,
             "stop_min_defect_inspections": 50, "stop_max_checkouts": 1}
    decision = "collecting"
    if len(ips) >= rules["pass_min_inspections"] and totals["eligible_payments"] >= rules["pass_min_payments"]:
        decision = "paid"
    elif len(ips) >= rules["pass_min_inspections"] and len(intent_ips) >= rules["pass_alt_checkouts"]:
        decision = "intent"
    elif (complete and len(eligible_ips) >= rules["stop_min_defect_inspections"]
          and totals["checkouts"] <= rules["stop_max_checkouts"] and not totals["payments"]
          and not totals["unclassified"]):
        decision = "review_stop"
    return {
        "window": {"start": start.isoformat(), "end": (end-dt.timedelta(days=1)).isoformat(),
                   "as_of": now.isoformat(timespec="seconds"), "complete": complete, "timezone": "Asia/Shanghai"},
        "events": counts, "qa": qa, "totals": totals, "jobs_by_status": status,
        "paid_and_sent_jobs": delivered, "unique_inspect_ips": len(ips), "unique_eligible_ips": len(eligible_ips),
        "unique_checkout_ips": len(intent_ips), "inspections_with_defects": totals["defects"],
        "experiment_thresholds": rules, "decision": decision,
        "by_channel": [{"source": s, "medium": m, "campaign": c, **v} for (s, m, c), v in channels.items()],
        "by_landing": [{"landing": k, **v} for k, v in landings.items()],
        "daily": [{"date": day, **v} for day, v in days.items()],
    }
