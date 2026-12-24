"""SQLite persistence for InkCap jobs and 14-day experiment funnel metrics."""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from app.analytics import experiment
from app.licenses import (
    MAX_STACK_CODES,
    current_usage_month,
    mask_email,
    next_reset_date_iso,
    normalize_email,
    normalize_license_code,
)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    access_token TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    page_count INTEGER NOT NULL,
    preset TEXT NOT NULL DEFAULT 'ingramspark_cover',
    status TEXT NOT NULL,
    inspect_json TEXT NOT NULL,
    fix_meta_json TEXT,
    post_inspect_json TEXT,
    creem_checkout_id TEXT,
    creem_checkout_url TEXT,
    creem_order_id TEXT,
    error_message TEXT,
    client_ip_hash TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    paid_at TEXT,
    downloaded_count INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_jobs_expires ON jobs(expires_at);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);

CREATE TABLE IF NOT EXISTS funnel_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    job_id TEXT,
    client_ip_hash TEXT,
    meta_json TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_type_time ON funnel_events(event_type, created_at);
CREATE INDEX IF NOT EXISTS idx_events_job_type ON funnel_events(job_id, event_type);
CREATE INDEX IF NOT EXISTS idx_events_time ON funnel_events(created_at);

CREATE TABLE IF NOT EXISTS licenses (
    code TEXT PRIMARY KEY,
    tier TEXT NOT NULL,
    monthly_limit INTEGER NOT NULL,
    source TEXT NOT NULL DEFAULT 'appsumo',
    status TEXT NOT NULL DEFAULT 'unused',
    email TEXT,
    notes TEXT,
    created_at TEXT NOT NULL,
    redeemed_at TEXT,
    revoked_at TEXT,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_licenses_email ON licenses(email);
CREATE INDEX IF NOT EXISTS idx_licenses_status ON licenses(status);

CREATE TABLE IF NOT EXISTS license_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    license_code TEXT NOT NULL,
    job_id TEXT NOT NULL UNIQUE,
    usage_month TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'charged',
    refund_reason TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (license_code) REFERENCES licenses(code)
);

CREATE INDEX IF NOT EXISTS idx_license_usage_code_month ON license_usage(license_code, usage_month, status);
"""


def utcnow_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


class Database:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def create_job(
        self,
        *,
        job_id: str,
        access_token: str,
        original_filename: str,
        file_size_bytes: int,
        page_count: int,
        preset: str,
        inspect_report: dict[str, Any],
        client_ip_hash: str,
        ttl_hours: int,
    ) -> dict[str, Any]:
        now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        expires = now + dt.timedelta(hours=ttl_hours)
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO jobs (
                    id, access_token, original_filename, file_size_bytes, page_count,
                    preset, status, inspect_json, client_ip_hash, created_at, updated_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    access_token,
                    original_filename,
                    file_size_bytes,
                    page_count,
                    preset,
                    "inspected",
                    json.dumps(inspect_report, ensure_ascii=False),
                    client_ip_hash,
                    now.isoformat(),
                    now.isoformat(),
                    expires.isoformat(),
                ),
            )
        return self.get_job(job_id)  # type: ignore[return-value]

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return self._decode(row) if row else None

    def _decode(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        for col in ("inspect_json", "fix_meta_json", "post_inspect_json"):
            val = d.get(col)
            d[col] = json.loads(val) if val else None
        return d

    def update_job(self, job_id: str, **fields: Any) -> dict[str, Any] | None:
        if not fields:
            return self.get_job(job_id)
        allowed = {
            "preset", "status", "fix_meta_json", "post_inspect_json",
            "creem_checkout_id", "creem_checkout_url", "creem_order_id",
            "error_message", "paid_at",
        }
        cols, vals = [], []
        for k, v in fields.items():
            if k not in allowed:
                raise ValueError(f"Unsupported column: {k}")
            if k.endswith("_json") and v is not None and not isinstance(v, str):
                v = json.dumps(v, ensure_ascii=False)
            cols.append(f"{k} = ?")
            vals.append(v)
        cols.append("updated_at = ?")
        vals.append(utcnow_iso())
        vals.append(job_id)
        with self.connect() as conn:
            conn.execute(f"UPDATE jobs SET {', '.join(cols)} WHERE id = ?", vals)
        return self.get_job(job_id)

    def save_layout_review(self, job_id: str, review: dict, previous_id: str | None) -> bool:
        # Keep the checked target with the immutable upload, never the author's message.
        with self.connect() as conn:
            return conn.execute("""
                UPDATE jobs SET inspect_json=json_set(inspect_json,'$.layout_review',json(?)), updated_at=?
                 WHERE id=? AND status='inspected' AND paid_at IS NULL AND expires_at > ?
                   AND json_extract(inspect_json,'$.layout_review.id') IS ?
            """, (json.dumps(review), utcnow_iso(), job_id, utcnow_iso(), previous_id)).rowcount == 1

    def reserve_checkout(self, job_id: str, preset: str, review_id: str | None = None) -> bool:
        with self.connect() as conn:
            return conn.execute("""
                UPDATE jobs SET status='creating_checkout', preset=?, updated_at=?
                 WHERE id=? AND status IN ('inspected','failed') AND paid_at IS NULL
                   AND creem_checkout_id IS NULL AND expires_at > ?
                   AND json_extract(inspect_json,'$.layout_review.id') IS ?
            """, (preset, utcnow_iso(), job_id, utcnow_iso(), review_id)).rowcount == 1

    def finish_checkout(self, job_id, checkout_id=None, url=None, *, previous=None):
        with self.connect() as conn:
            if previous is not None:
                conn.execute("""UPDATE jobs SET status='inspected',preset=?,updated_at=?
                                WHERE id=? AND status='creating_checkout' AND paid_at IS NULL""",
                             (previous, utcnow_iso(), job_id))
            else:
                conn.execute("""UPDATE jobs SET creem_checkout_id=?,creem_checkout_url=?,updated_at=?,
                                status=CASE WHEN status='creating_checkout' THEN 'checkout_pending' ELSE status END
                                WHERE id=?""", (checkout_id, url, utcnow_iso(), job_id))

    def mark_paid_if_unpaid(self, job_id: str, order_id: str | None) -> tuple[bool, dict[str, Any] | None]:
        """Atomically transition inspected/checkout_pending -> paid. Returns (transitioned, job)."""
        now = utcnow_iso()
        with self.connect() as conn:
            cur = conn.execute(
                """
                UPDATE jobs
                   SET status = 'paid',
                       creem_order_id = COALESCE(?, creem_order_id),
                       paid_at = COALESCE(paid_at, ?),
                       updated_at = ?
                 WHERE id = ?
                   AND paid_at IS NULL
                   AND status IN ('inspected', 'creating_checkout', 'checkout_pending', 'failed')
                   AND expires_at > ?
                """,
                (order_id, now, now, job_id, now),
            )
            transitioned = cur.rowcount == 1
            if not transitioned:
                late = conn.execute("""
                    UPDATE jobs SET paid_at=?,creem_order_id=?,updated_at=?,
                        error_message='Payment received after expiry. Contact support for a refund.'
                    WHERE id=? AND paid_at IS NULL AND (status='expired' OR expires_at<=?)
                """, (now, order_id, now, job_id, now))
                if late.rowcount:
                    for kind in ("payment_completed", "refund_required"):
                        conn.execute("""INSERT INTO funnel_events(event_type,job_id,client_ip_hash,meta_json,created_at)
                            SELECT ?,id,client_ip_hash,?,? FROM jobs WHERE id=?""",
                            (kind, json.dumps({"reason":"late_payment"}), now, job_id))
        return transitioned, self.get_job(job_id)

    def claim_paid_for_processing(self, job_id: str) -> tuple[bool, dict[str, Any] | None]:
        """Atomically transition paid -> processing so concurrent webhook + poll never run fix_pdf twice."""
        now = utcnow_iso()
        with self.connect() as conn:
            cur = conn.execute(
                """
                UPDATE jobs
                   SET status = 'processing',
                       error_message = NULL,
                       updated_at = ?
                 WHERE id = ?
                   AND status = 'paid'
                """,
                (now, job_id),
            )
            claimed = cur.rowcount == 1
        return claimed, self.get_job(job_id)

    def increment_downloads(self, job_id: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE jobs SET downloaded_count = downloaded_count + 1, updated_at = ? WHERE id = ?",
                (utcnow_iso(), job_id),
            )

    def list_expired_jobs(self, now: dt.datetime | None = None) -> list[dict[str, Any]]:
        ref = (now or dt.datetime.now(dt.timezone.utc)).replace(microsecond=0).isoformat()
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE expires_at <= ? AND status NOT IN ('expired','processing','paid')",
                (ref,),
            ).fetchall()
        return [self._decode(r) for r in rows]

    def log_event(
        self,
        event_type: str,
        *,
        job_id: str | None = None,
        client_ip_hash: str | None = None,
        meta: dict[str, Any] | None = None,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO funnel_events (event_type, job_id, client_ip_hash, meta_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    event_type,
                    job_id,
                    client_ip_hash,
                    json.dumps(meta, ensure_ascii=False) if meta else None,
                    utcnow_iso(),
                ),
            )

    def requeue_stuck_processing_jobs(self) -> list[str]:
        """Reset paid jobs left in 'processing' after an unexpected server restart back to 'paid'."""
        now = utcnow_iso()
        with self.connect() as conn:
            conn.execute("UPDATE jobs SET status='inspected' WHERE status='creating_checkout' AND paid_at IS NULL")
            rows = conn.execute(
                "SELECT id FROM jobs WHERE status IN ('processing','paid') AND paid_at IS NOT NULL"
            ).fetchall()
            ids = [str(r["id"]) for r in rows]
            if ids:
                conn.execute(
                    "UPDATE jobs SET status = 'paid', updated_at = ? WHERE status = 'processing' AND paid_at IS NOT NULL",
                    (now,),
                )
        return ids

    def find_paid_job_by_order_ref(self, order_ref: str) -> dict[str, Any] | None:
        """Locate an active paid job by Creem Order ID or Checkout ID for self-service download recovery."""
        ref = order_ref.strip()
        if len(ref) < 6:
            return None
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM jobs
                 WHERE (creem_order_id = ? OR creem_checkout_id = ?)
                   AND (paid_at IS NOT NULL OR status IN ('paid', 'processing', 'ready'))
                   AND status != 'expired'
                 ORDER BY created_at DESC
                 LIMIT 1
                """,
                (ref, ref),
            ).fetchone()
        return self._decode(row) if row else None

    def count_recent_events(self, event_type: str, client_ip_hash: str, window_seconds: int = 3600) -> int:
        cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=window_seconds)).replace(microsecond=0).isoformat()
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM funnel_events
                 WHERE event_type = ?
                   AND client_ip_hash = ?
                   AND created_at >= ?
                """,
                (event_type, client_ip_hash, cutoff),
            ).fetchone()
        return int(row["cnt"]) if row else 0

    def count_recent_ip_uploads(self, client_ip_hash: str, window_seconds: int = 3600) -> int:
        return self.count_recent_events("inspect_attempt", client_ip_hash, window_seconds)

    def experiment_metrics(self, start: dt.date | None = None) -> dict[str, Any]:
        with self.connect() as conn:
            return experiment(conn, start)

    # ── AppSumo / Lifetime Pass Licensing ──────────────────────────────────

    def _license_summary_from_conn(
        self,
        conn: sqlite3.Connection,
        row: sqlite3.Row,
        *,
        usage_month: str,
    ) -> dict[str, Any]:
        code = str(row["code"])
        status = str(row["status"])
        email = normalize_email(row["email"])
        if status == "active" and email:
            active_rows = conn.execute(
                """
                SELECT code, monthly_limit FROM licenses
                 WHERE email = ? AND status = 'active'
                 ORDER BY redeemed_at ASC, code ASC
                """,
                (email,),
            ).fetchall()
            active_codes = [str(r["code"]) for r in active_rows] or [code]
            limit_val = sum(int(r["monthly_limit"]) for r in active_rows) or int(row["monthly_limit"])
            stacked_codes = len(active_codes)
            placeholders = ",".join("?" for _ in active_codes)
            used_row = conn.execute(
                f"""
                SELECT COUNT(*) AS cnt FROM license_usage
                 WHERE license_code IN ({placeholders})
                   AND usage_month = ?
                   AND status = 'charged'
                """,
                (*active_codes, usage_month),
            ).fetchone()
        else:
            limit_val = int(row["monthly_limit"])
            stacked_codes = 1 if status == "active" else 0
            used_row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM license_usage
                 WHERE license_code = ?
                   AND usage_month = ?
                   AND status = 'charged'
                """,
                (code, usage_month),
            ).fetchone()
        used = int(used_row["cnt"]) if used_row else 0
        return {
            "code": code,
            "tier": str(row["tier"]),
            "per_code_monthly_limit": int(row["monthly_limit"]),
            "monthly_limit": limit_val,
            "stacked_codes": stacked_codes,
            "max_stack": MAX_STACK_CODES,
            "source": str(row["source"]),
            "status": status,
            "email_masked": mask_email(row["email"]),
            "redeemed_at": row["redeemed_at"],
            "revoked_at": row["revoked_at"],
            "usage_month": usage_month,
            "used_this_month": used,
            "remaining_this_month": max(0, limit_val - used),
            "resets_on": next_reset_date_iso(usage_month),
        }

    def seed_licenses(
        self,
        entries: list[dict[str, Any]],
    ) -> dict[str, int]:
        """Idempotently insert generated license codes (never overwrites existing rows)."""
        now = utcnow_iso()
        inserted = 0
        skipped = 0
        with self.connect() as conn:
            for item in entries:
                code = normalize_license_code(item["code"])
                if not code:
                    skipped += 1
                    continue
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO licenses (
                        code, tier, monthly_limit, source, status, notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, 'unused', ?, ?, ?)
                    """,
                    (
                        code,
                        str(item["tier"]),
                        int(item["monthly_limit"]),
                        str(item.get("source") or "appsumo"),
                        item.get("notes"),
                        now,
                        now,
                    ),
                )
                if cur.rowcount == 1:
                    inserted += 1
                else:
                    skipped += 1
        return {"inserted": inserted, "skipped": skipped}

    def get_license_summary(
        self,
        raw_code: str,
        *,
        now: dt.datetime | None = None,
    ) -> dict[str, Any] | None:
        code = normalize_license_code(raw_code)
        if not code:
            return None
        month = current_usage_month(now)
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM licenses WHERE code = ?", (code,)).fetchone()
            if not row:
                return None
            return self._license_summary_from_conn(conn, row, usage_month=month)

    def redeem_license(
        self,
        raw_code: str,
        raw_email: str,
        *,
        now: dt.datetime | None = None,
    ) -> tuple[str, dict[str, Any] | None]:
        """Atomically redeem an unused code or confirm re-activation for the same bound email."""
        code = normalize_license_code(raw_code)
        email = normalize_email(raw_email)
        ref = now or dt.datetime.now(dt.timezone.utc)
        now_iso = ref.astimezone(dt.timezone.utc).replace(microsecond=0).isoformat()
        month = current_usage_month(ref)
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            conn.execute("BEGIN IMMEDIATE;")
            row = conn.execute("SELECT * FROM licenses WHERE code = ?", (code,)).fetchone()
            if not row:
                conn.execute("ROLLBACK;")
                return "not_found", None
            status = str(row["status"])
            if status == "revoked":
                summary = self._license_summary_from_conn(conn, row, usage_month=month)
                conn.execute("ROLLBACK;")
                return "revoked", summary
            if status == "active":
                existing_email = normalize_email(row["email"])
                if existing_email == email:
                    summary = self._license_summary_from_conn(conn, row, usage_month=month)
                    conn.execute("COMMIT;")
                    return "already_active", summary
                conn.execute("ROLLBACK;")
                return "already_redeemed_other", None
            existing_count_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM licenses WHERE email = ? AND status = 'active'",
                (email,),
            ).fetchone()
            existing_active_count = int(existing_count_row["cnt"]) if existing_count_row else 0
            if existing_active_count >= MAX_STACK_CODES:
                conn.execute("ROLLBACK;")
                return "max_stack_reached", None
            conn.execute(
                """
                UPDATE licenses
                   SET status = 'active',
                       email = ?,
                       redeemed_at = ?,
                       updated_at = ?
                 WHERE code = ? AND status = 'unused'
                """,
                (email, now_iso, now_iso, code),
            )
            updated = conn.execute("SELECT * FROM licenses WHERE code = ?", (code,)).fetchone()
            summary = self._license_summary_from_conn(conn, updated, usage_month=month)
            conn.execute("COMMIT;")
            return ("stacked" if existing_active_count > 0 else "redeemed"), summary
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def unlock_job_with_license(
        self,
        *,
        job_id: str,
        preset: str,
        review_id: str | None,
        raw_code: str,
        now: dt.datetime | None = None,
    ) -> tuple[str, dict[str, Any] | None, dict[str, Any] | None]:
        """Atomically verify license + monthly quota and transition job to 'paid' in one SQLite write lock."""
        code = normalize_license_code(raw_code)
        ref = now or dt.datetime.now(dt.timezone.utc)
        now_iso = ref.astimezone(dt.timezone.utc).replace(microsecond=0).isoformat()
        month = current_usage_month(ref)
        order_ref = f"lic_{job_id[:12]}"
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            conn.execute("BEGIN IMMEDIATE;")
            lic = conn.execute("SELECT * FROM licenses WHERE code = ?", (code,)).fetchone()
            if not lic:
                conn.execute("ROLLBACK;")
                return "not_found", None, None
            lic_status = str(lic["status"])
            summary = self._license_summary_from_conn(conn, lic, usage_month=month)
            if lic_status == "revoked":
                conn.execute("ROLLBACK;")
                return "revoked", None, summary
            if lic_status != "active":
                conn.execute("ROLLBACK;")
                return "not_redeemed", None, summary
            if summary["remaining_this_month"] <= 0:
                conn.execute("ROLLBACK;")
                return "quota_exceeded", None, summary

            cur = conn.execute(
                """
                UPDATE jobs
                   SET status = 'paid',
                       preset = ?,
                       creem_order_id = COALESCE(creem_order_id, ?),
                       paid_at = COALESCE(paid_at, ?),
                       updated_at = ?
                 WHERE id = ?
                   AND paid_at IS NULL
                   AND status IN ('inspected', 'creating_checkout', 'checkout_pending', 'failed')
                   AND expires_at > ?
                   AND json_extract(inspect_json, '$.layout_review.id') IS ?
                """,
                (preset, order_ref, now_iso, now_iso, job_id, now_iso, review_id),
            )
            if cur.rowcount != 1:
                conn.execute("ROLLBACK;")
                return "job_conflict", None, summary

            conn.execute(
                """
                INSERT INTO license_usage (
                    license_code, job_id, usage_month, status, created_at, updated_at
                ) VALUES (?, ?, ?, 'charged', ?, ?)
                """,
                (code, job_id, month, now_iso, now_iso),
            )
            job_row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            updated_summary = self._license_summary_from_conn(conn, lic, usage_month=month)
            conn.execute("COMMIT;")
            return "unlocked", self._decode(job_row) if job_row else None, updated_summary
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
        finally:
            conn.close()

    def refund_license_usage_for_job(self, job_id: str, reason: str) -> bool:
        """Idempotently refund a monthly license credit if conversion fails or quality gate blocks delivery."""
        now = utcnow_iso()
        with self.connect() as conn:
            cur = conn.execute(
                """
                UPDATE license_usage
                   SET status = 'refunded',
                       refund_reason = ?,
                       updated_at = ?
                 WHERE job_id = ?
                   AND status = 'charged'
                """,
                (reason[:200], now, job_id),
            )
            return cur.rowcount == 1

    def revoke_licenses(self, raw_codes: list[str], reason: str | None = None) -> dict[str, Any]:
        """Revoke one or more license codes (e.g. AppSumo 60-day refund batch)."""
        now = utcnow_iso()
        revoked: list[str] = []
        not_found: list[str] = []
        with self.connect() as conn:
            for raw in raw_codes:
                code = normalize_license_code(raw)
                if not code:
                    continue
                row = conn.execute("SELECT code FROM licenses WHERE code = ?", (code,)).fetchone()
                if not row:
                    not_found.append(code)
                    continue
                conn.execute(
                    """
                    UPDATE licenses
                       SET status = 'revoked',
                           revoked_at = COALESCE(revoked_at, ?),
                           notes = COALESCE(?, notes),
                           updated_at = ?
                     WHERE code = ?
                    """,
                    (now, reason, now, code),
                )
                revoked.append(code)
        return {"revoked_count": len(revoked), "revoked": revoked, "not_found": not_found}

    def license_admin_stats(self, *, now: dt.datetime | None = None) -> dict[str, Any]:
        month = current_usage_month(now)
        with self.connect() as conn:
            tier_rows = conn.execute(
                """
                SELECT tier, status, COUNT(*) AS cnt
                  FROM licenses
                 GROUP BY tier, status
                 ORDER BY tier, status
                """
            ).fetchall()
            usage_rows = conn.execute(
                """
                SELECT status, COUNT(*) AS cnt
                  FROM license_usage
                 WHERE usage_month = ?
                 GROUP BY status
                """,
                (month,),
            ).fetchall()
        by_tier: dict[str, dict[str, int]] = {}
        for r in tier_rows:
            by_tier.setdefault(str(r["tier"]), {})[str(r["status"])] = int(r["cnt"])
        usage_month_counts = {str(r["status"]): int(r["cnt"]) for r in usage_rows}
        return {
            "usage_month": month,
            "resets_on": next_reset_date_iso(month),
            "licenses_by_tier": by_tier,
            "usage_this_month": usage_month_counts,
        }
