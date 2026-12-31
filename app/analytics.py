"""Anonymous acquisition labels and calendar-based experiment metrics."""
from __future__ import annotations

import datetime as dt
import json
import re
from collections import Counter, defaultdict, deque
from typing import Literal, get_args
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
    "saashub.com": "saashub", "dialegein.com": "dialegein",
    "launch.ignlab.net": "ignlab", "ideacard.app": "ideacard", "itch.io": "itch",
    "medium.com": "medium", "substack.com": "substack", "wordpress.com": "wordpress",
    "blogspot.com": "blogspot", "pinterest.com": "pinterest", "behance.net": "behance",
    # Public campus domains only. Do not infer a Canadian school from .ca alone.
    "uw.edu": "edu_uw", "rollins.edu": "edu_rollins",
    "umt.edu": "edu_umt", "utk.edu": "edu_utk", "cornell.edu": "edu_cornell",
    "umaryland.edu": "edu_umaryland", "asu.edu": "edu_asu",
    "columbia.edu": "edu_columbia", "shu.ac.uk": "edu_shu", "dundee.ac.uk": "edu_dundee",
    "unimelb.edu.au": "edu_unimelb", "uwa.edu.au": "edu_uwa",
    "ubc.ca": "edu_ubc", "uwo.ca": "edu_uwo", "viu.ca": "edu_viu",
    "utoronto.ca": "edu_utoronto", "mcgill.ca": "edu_mcgill",
}
ACADEMIC_SUFFIXES = {".edu": "edu_us", ".ac.uk": "edu_uk", ".edu.au": "edu_au"}
REFERRER_LABELS = {"direct", "other", *REFERRERS.values(), *ACADEMIC_SUFFIXES.values()}
# Use the same short labels for referrers, tagged links and upload attribution.
# Keep partner identities out of the public repository and event data.
SOURCES = {
    *REFERRER_LABELS, "newsletter", "designer", "indiehackers",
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


def suspected_agent(user_agent: str) -> bool:
    """Coarse client declaration only, never proof that a crawler is genuine."""
    return bool(re.search(r"bot\b|crawler|spider|slurp|facebookexternalhit|headlesschrome|"
                          r"google-inspectiontool|googleother|bingpreview|lighthouse|"
                          r"python-requests|python-httpx|curl/|wget/", user_agent, re.I))


def rapid_views(pages):
    """Union of same-network windows with four distinct paths within ten seconds."""
    windows = {}
    hits = set()
    for index, (stamp, ip, path, *_) in enumerate(pages):
        if not ip:
            continue
        window, counts, marked = windows.setdefault(ip, (deque(), Counter(), -1))
        while window and stamp - window[0][0] > dt.timedelta(seconds=10):
            _, _, old = window.popleft()
            counts[old] -= 1
            if not counts[old]:
                del counts[old]
        window.append((stamp, index, path))
        counts[path] += 1
        if len(counts) >= 4:
            for _, i, _ in reversed(window):
                if i <= marked:
                    break
                hits.add(i)
            windows[ip] = window, counts, index
    return hits


EntryEvent = Literal[
    "script_ready", "upload_visible", "engaged_timer", "engaged_input",
    "picker_opened", "picker_cancelled", "picker_selected", "file_dropped",
    "notice_opened", "sample_clicked", "privacy_clicked",
    "local_checked", "local_failed", "upload_confirmed",
    "cover_inline_upload", "local_kdp_no_target", "local_kdp_match",
    "local_kdp_mismatch", "local_kdp_multipage",
    "upload_network_error", "upload_http_error", "upload_response_error",
]
ENTRY_EVENTS = frozenset(get_args(EntryEvent))


def view_metrics(pages, actions, tasks, seen, qa_ips, totals, channels, landings, days, entry_actions):
    """One observation per page render. Only count a purchase on its originating job."""
    quality, funnel = Counter(), Counter()
    rapid = rapid_views(pages)
    for index, (stamp, ip, path, view, bot, channel, day, tracked) in enumerate(pages):
        events = actions.get(view, set())
        if ip and ip in qa_ips:
            quality["qa_network_overlap"] += 1
        if bot:
            bucket = "declared_bot"
        elif index in rapid and not events:
            bucket = "rapid"
        elif not view:
            bucket = "legacy"
        elif events:
            bucket = "effective"
        else:
            bucket = "unconfirmed"
        quality[bucket] += 1
        # These observations never qualify a view as engaged. Attribute to the
        # current page, not the previous tab landing carried by first-touch.
        entry = []
        if tracked and view and bucket in {"effective", "unconfirmed"}:
            signals = entry_actions.get(view, set())
            entry = ["entry_pages", *("entry_" + name for name in signals)]
            entry.extend("entry_" + k for k in events if k in {
                "file_selected", "sample_viewed", "notice_analyzed", "file_too_large",
                "inspect_attempt", "inspect_completed", "inspect_failed"})
            if {"picker_cancelled", "picker_opened"} <= signals and "file_selected" not in events and not (
                    {"picker_selected", "file_dropped"} & signals):
                entry.append("entry_cancel_only")
        for target in (totals, channels[channel], landings[path], days[day]):
            target.update(entry)
            target[bucket] += 1
            if bucket in {"declared_bot", "rapid"}:
                target["suspected"] += 1
        if bucket != "effective":
            continue
        funnel["effective"] += 1
        if "file_selected" not in events:
            continue
        funnel["selected"] += 1
        if "inspect_attempt" not in events:
            continue
        funnel["attempted"] += 1
        jobs = tasks.get(view, set())
        for stage in ("inspect_completed", "checkout_started", "payment_completed",
                      "fix_completed", "download_completed", "delivery_sent"):
            jobs = {job for job in jobs if (job, stage) in seen}
            if not jobs:
                break
            funnel[stage] += 1
    quality["suspected"] = quality["declared_bot"] + quality["rapid"]
    return quality, funnel


def referrer_label(request):
    """Retain a bounded public label only, never the raw Referer or URL."""
    raw = request.headers.get("referer", "")
    if not raw:
        return "direct"
    try:
        parsed = urlsplit(raw)
        host = (parsed.hostname or "").rstrip(".")
        if parsed.scheme not in {"http", "https"} or not host or parsed.username is not None:
            return "other"
        if host == request.url.hostname:
            return "direct"
    except ValueError:
        return "other"
    for domain, name in REFERRERS.items():
        if host == domain or host.endswith("." + domain):
            return name
    for suffix, name in ACADEMIC_SUFFIXES.items():
        if host.endswith(suffix) and len(host) > len(suffix):
            return name
    return "other"


def page_touch(request, path):
    channel = referrer_label(request)
    query = request.query_params
    source = source_label(query.get("utm_source"), channel)
    medium = "organic" if source in {"google", "bing"} else "direct" if source == "direct" else "referral"
    return {"source": source, "referrer": channel, "medium": label(query.get("utm_medium"), MEDIA, medium),
            "campaign": label(query.get("utm_campaign"), CAMPAIGNS, "none"), "landing": path}


def upload_touch(raw):
    try:
        data = json.loads(raw) if raw and len(raw) <= 512 else {}
    except (ValueError, RecursionError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    clean = {"source": source_label(data.get("source")),
            "medium": label(data.get("medium"), MEDIA),
            "campaign": label(data.get("campaign"), CAMPAIGNS | {"none"}),
            "landing": label(data.get("landing"), LANDINGS)}
    if "referrer" in data:
        clean["referrer"] = label(data["referrer"], REFERRER_LABELS)
    if isinstance(data.get("view"), str) and re.fullmatch("[a-f0-9]{24}", data["view"]):
        clean["view"] = data["view"]
    return clean


VISIT_EVENTS = {"notice_analyzed", "page_view", "view_engaged", "sample_viewed", "file_selected", "file_too_large", "inspect_attempt", "inspect_failed"}
STAGES = {
    "inspect_completed": "inspections", "report_viewed": "reports",
    "layout_completed": "layout_checks", "checkout_offered": "offers",
    "preview_visible": "preview_visible", "preview_clicked": "preview_clicks",
    "checkout_visible": "checkout_visible", "checkout_enabled": "checkout_enabled",
    "revision_clear": "revision_clear", "revision_remaining": "revision_remaining",
    "revision_inconclusive": "revision_inconclusive", "revision_new": "revision_new",
    "preview_attempt": "preview_attempts", "preview_completed": "previews", "preview_failed": "preview_failed",
    "checkout_clicked": "checkout_clicks", "checkout_failed": "checkout_failed",
    "checkout_started": "checkouts", "payment_completed": "payments",
    "fix_completed": "fixes", "fix_failed": "fix_failed", "fix_failed_postcheck": "postcheck_failed",
    "duplicate_payment": "duplicate_payment", "refund_required": "refund_required",
    "download_clicked": "download_clicks", "download_completed": "downloads", "delivery_sent": "deliveries",
}


def manuscript_metrics(uploads, seen, notice_views, flagged):
    """Follow this window's originals. Count each series once per milestone.
    Fulfilment and payment must belong to the same checked revision.
    """
    roots = {job for job, meta in uploads.items() if not meta["revision"]}
    def series(jobs):
        return {uploads[j]["series"] for j in jobs} & roots
    def reached(jobs, *events):
        return {j for j in jobs if all((j, event) in seen for event in events)}

    revisions = {j for j, meta in uploads.items() if meta["revision"] and meta["series"] in roots}
    checked = reached(revisions, "layout_completed")
    paid = reached(checked, "checkout_started", "payment_completed")
    delivered = reached(paid, "fix_completed", "delivery_sent") - reached(paid, "refund_required") - reached(paid, "duplicate_payment")
    analyzed_uploads = {uploads[j]["touch"].get("view") for j in roots if uploads[j].get("after_notice")}
    recommended = {j for j in roots if uploads[j].get("repair_scope") in {"partial", "manual"}} | (flagged & roots)
    comparable = reached(checked, "revision_clear") | reached(checked, "revision_remaining")
    return {
        "notice_views": len(notice_views), "notice_upload_views": len(notice_views & analyzed_uploads),
        "originals": len(roots), "layout_originals": len(reached(roots, "layout_completed")),
        "review_advised": len(recommended), "revised": len(series(revisions)),
        "revised_after_advice": len(series(revisions) & recommended),
        "rechecked": len(series(checked)), "offered": len(series(reached(checked, "checkout_offered"))),
        "checkouts": len(series(reached(checked, "checkout_started"))),
        "payments": len(series(paid)), "deliveries": len(series(delivered)),
        "revision_files": len(revisions), "checked_files": len(checked),
        "comparable_files": len(comparable), "cleared_files": len(reached(checked, "revision_clear")),
        "new_risk_files": len(reached(checked, "revision_new")),
        "inconclusive_files": len(reached(checked, "revision_inconclusive")),
    }


REFERRAL_STAGES = {"page_view", "view_engaged", "inspections", "previews", "checkouts", "payments"}


def referral_rows(buckets, qa_ips):
    """Exclude in-window QA network overlap from this breakdown only."""
    groups = defaultdict(Counter)
    for (key, ip), stages in buckets.items():
        if ip and ip in qa_ips:
            continue
        groups[key].update(stages)
    return [{"source": s, "referrer": r, "landing": path, **counts}
            for (s, r, path), counts in groups.items()]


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
    uploads, notice_views, flagged = {}, set(), set()
    pages, qa_ips = [], set()
    referrals = defaultdict(Counter)
    entry_actions = defaultdict(set)
    actions, tasks = defaultdict(set), defaultdict(set)
    # Attribute later events to the original inspection, even across midnight
    # or a window boundary. Never treat the payment transport as a channel.
    rows = conn.execute("""
        SELECT e.event_type, e.job_id, e.client_ip_hash, e.created_at,
               COALESCE(i.client_ip_hash, e.client_ip_hash) AS acquisition_ip,
               CASE WHEN e.event_type='preview_completed' THEN json_extract(e.meta_json,'$.passed') END AS preview_passed,
               CASE WHEN e.event_type='layout_completed' THEN json_extract(e.meta_json,'$.flagged') END AS flagged,
               CASE WHEN e.event_type IN ('checkout_started', 'report_viewed')
                    THEN json_extract(e.meta_json,'$.guidance') END AS guidance,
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
        if kind not in STAGES and kind not in VISIT_EVENTS and kind not in ENTRY_EVENTS:
            continue
        if row["flagged"]:
            flagged.add(job)
        stages = []
        if kind in STAGES:
            if not job:
                continue
            if (job, kind) not in seen:
                seen.add((job, kind))
                stages.append(STAGES[kind])
            # A retry can pass after a failed check. Old renders have no pass flag.
            if kind == "preview_completed" and row["preview_passed"] and (job, "preview_passed") not in seen:
                seen.add((job, "preview_passed"))
                stages.append("preview_passed")
            if not stages:
                continue
        else:
            stages.append(kind)
        meta = json.loads(row["meta"] or "{}")
        touch = meta.get("touch") or {}
        channel = tuple(touch.get(key, "unknown") for key in ("source", "medium", "campaign"))
        landing = touch.get("landing", meta.get("path", "unknown"))
        day = dt.datetime.fromisoformat(row["created_at"]).astimezone(SHANGHAI).date().isoformat()
        # Behavioural signals only. Preserve the original experiment's eligibility and payment rules.
        if kind == "report_viewed" and row["guidance"] in {"clear", "optional", "fixable", "partial", "manual"}:
            stages.append("report_" + row["guidance"])
        if meta.get("after_sample") in {"cover", "interior", "colour"}:
            if kind == "inspect_completed":
                stages.append("after_sample_inspections")
            elif kind == "checkout_started":
                stages.append("after_sample_checkouts")
        if kind == "inspect_completed" and meta.get("series"):
            stages.append("revision_uploads" if meta["revision"] else "original_uploads")
        if (meta.get("revision") and (job, "layout_completed") in seen
                and kind in {"layout_completed", "checkout_started", "payment_completed", "delivery_sent"}):
            stages.append("revision_" + STAGES[kind])
        if kind == "checkout_started":
            if (job, "preview_completed") in seen:
                stages.append("after_preview_checkouts")
            if row["guidance"] in {"optional", "fixable", "partial"}:
                stages.append(row["guidance"] + "_checkouts")
        if touch.get("campaign") == "qa":
            qa.update(stages)
            if ip:
                qa_ips.add(ip)
            continue
        view = touch.get("view")
        if kind in ENTRY_EVENTS:
            if view:
                entry_actions[view].add(kind)
            continue
        if kind == "notice_analyzed" and view:
            notice_views.add(view)
        if kind == "inspect_completed" and meta.get("series"):
            uploads[job] = meta
        if kind == "page_view":
            pages.append((dt.datetime.fromisoformat(row["created_at"]), ip, landing,
                          view, meta.get("suspected_agent"), channel, day, meta.get("entry_tracking")))
        elif view and kind in VISIT_EVENTS:
            actions[view].add(kind)
        elif view and kind == "inspect_completed":
            tasks[view].add(job)
            actions[view].add(kind)
        if kind == "inspect_completed":
            if ip:
                ips.add(ip)
            if meta.get("passed_strict") is False:
                stages.append("defects")
            scope = meta.get("repair_scope")
            if scope == "fixable":
                stages.append("eligible")
                eligible[job] = ip
                if ip:
                    eligible_ips.add(ip)
            elif scope in {"partial", "manual", "optional", "clear"}:
                stages.append(scope)
            elif meta.get("passed_strict") is False:
                # Old positive flags checked fonts only. Do not infer full coverage.
                blocked = meta.get("can_auto_fix") is False or row["missing"]
                stages.append("blocked" if blocked else "unclassified")
        if job in eligible and kind in ("checkout_started", "payment_completed"):
            stages.append("eligible_" + STAGES[kind])
            if kind == "checkout_started" and eligible[job]:
                intent_ips.add(eligible[job])
        # Keep the tagged source and the observed referring site separate. A
        # checkout webhook belongs to the inspection, never to the payment host.
        source, medium, _ = channel
        referrer = label(touch.get("referrer"), REFERRER_LABELS)
        if (medium in {"referral", "partner", "email", "social"}
                or referrer not in {"unknown", "direct", "google", "bing"}
                or source.startswith(("partner", "directory", "creator", "edu_"))):
            recorded = REFERRAL_STAGES.intersection(stages)
            if recorded:
                key = (source, referrer, landing)
                referrals[key, row["acquisition_ip"]].update(recorded)
        for bucket in (totals, channels[channel], landings[landing], days[day]):
            bucket.update(stages)
    traffic, funnel = view_metrics(pages, actions, tasks, seen, qa_ips, totals, channels, landings, days, entry_actions)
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
        "traffic": traffic, "view_funnel": funnel,
        "by_referral": referral_rows(referrals, qa_ips),
        "manuscripts": manuscript_metrics(uploads, seen, notice_views, flagged),
        "events": counts, "qa": qa, "totals": totals, "jobs_by_status": status,
        "paid_and_sent_jobs": delivered, "unique_inspect_ips": len(ips), "unique_eligible_ips": len(eligible_ips),
        "unique_checkout_ips": len(intent_ips), "inspections_with_defects": totals["defects"],
        "experiment_thresholds": rules, "decision": decision,
        "by_channel": [{"source": s, "medium": m, "campaign": c, **v} for (s, m, c), v in channels.items()],
        "by_landing": [{"landing": k, **v} for k, v in landings.items()],
        "daily": [{"date": day, **v} for day, v in days.items()],
    }
