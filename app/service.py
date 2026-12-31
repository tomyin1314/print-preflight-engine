"""PDF inspection, fixing, filename safety, concurrency control, subprocess isolation, and 24h TTL cleanup."""
from __future__ import annotations

import asyncio
import dataclasses
import datetime as dt
import hashlib
import json
import logging
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

import pikepdf

from app.config import PRESETS, PROFILES_DIR, ROOT_DIR, Settings
from app.db import Database

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import preflight_engine as pe  # noqa: E402

logger = logging.getLogger("inkcap")
SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(raw_name: str | None) -> str:
    base = Path(raw_name or "manuscript.pdf").name
    cleaned = SAFE_NAME_RE.sub("_", base).strip("._") or "manuscript.pdf"
    if not cleaned.lower().endswith(".pdf"):
        cleaned += ".pdf"
    return cleaned[:100]


def fixed_download_name(original_filename: str, preset_id: str) -> str:
    stem = Path(sanitize_filename(original_filename)).stem
    suffix = "bw_pdfx1a" if preset_id in {"kdp_bw_interior", "no_bleed_gray"} else "ingramspark_pdfx1a"
    return f"{stem}_{suffix}.pdf"


def hash_ip(ip: str | None, salt: str = "") -> str:
    """Return full salted SHA-256 hex digest so raw IPv4 addresses cannot be trivially reversed."""
    raw = f"{salt}:{ip or 'unknown'}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def validate_pdf_file(
    pdf_path: Path,
    max_pages: int,
    *,
    max_page_dim_in: float = 24.0,
    max_page_area_sq_in: float = 320.0,
) -> int:
    """Verify PDF magic header, encryption, page count, and print-safe page dimensions BEFORE Ghostscript."""
    with pdf_path.open("rb") as f:
        magic = f.read(5)
    if magic != b"%PDF-":
        raise ValueError("Uploaded file is not a valid PDF (missing %PDF- header).")
    try:
        with pikepdf.open(pdf_path) as pdf:
            if pdf.is_encrypted:
                raise ValueError("Encrypted or password-protected PDFs cannot be processed.")
            page_count = len(pdf.pages)
            for idx, page in enumerate(pdf.pages, start=1):
                box = page.obj.get("/CropBox") or page.obj.get("/MediaBox")
                if box and len(box) == 4:
                    w_in = abs(float(box[2]) - float(box[0])) / 72.0
                    h_in = abs(float(box[3]) - float(box[1])) / 72.0
                    area = w_in * h_in
                    if max(w_in, h_in) > max_page_dim_in or area > max_page_area_sq_in:
                        raise ValueError(
                            f"Page {idx} is {w_in:.1f}\"×{h_in:.1f}\" ({area:.0f} sq in), exceeding the "
                            f"{max_page_dim_in:.0f}\" / {max_page_area_sq_in:.0f} sq in book-print limit."
                        )
    except ValueError:
        raise
    except pikepdf.PasswordError as exc:
        raise ValueError("Encrypted or password-protected PDFs cannot be processed.") from exc
    except Exception as exc:
        raise ValueError("Could not open PDF file (it may be corrupted or use an unsupported PDF format).") from exc

    if page_count < 1:
        raise ValueError("PDF has 0 pages.")
    if page_count > max_pages:
        raise ValueError(f"PDF has {page_count} pages, exceeding the {max_pages}-page limit for this beta.")
    return page_count


def serialize_report(report: pe.PreflightReport | dict[str, Any]) -> dict[str, Any]:
    if isinstance(report, dict):
        return report
    return dataclasses.asdict(report)


def matches_layout_size(size_in, expected_pt):
    # Match the all-page layout check's 0.75 pt tolerance. Previews use rounded inches.
    return bool(size_in and len(size_in) == 2 and
                all(abs(size * 72 - target) <= 0.75 for size, target in zip(size_in, expected_pt)))


def _output_matches_layout(path, review, count):
    with pikepdf.open(path) as pdf:
        if len(pdf.pages) != count:
            return False
        for page in pdf.pages:
            if int(page.obj.get("/Rotate", 0)) % 360:
                return False
            for box in (page.mediabox, page.cropbox):
                x, y, right, top = map(float, box)
                if not matches_layout_size(((right-x)/72, (top-y)/72), review["expected"]):
                    return False
    return True


def print_guidance(report: dict[str, Any]) -> dict[str, str]:
    """Purchase guidance is independent of the strict post-conversion quality gate."""
    fonts = report.get("unembedded_fonts")
    color = report.get("object_icc_count") or report.get("device_rgb_object_count")
    ink = float(report.get("max_tac_pct") or 0) > 240
    manual = bool(report.get("unembedded_nonstandard_fonts"))
    pdfx = report.get("pdfx_checks_passed", report.get("passed_strict_ingramspark"))
    advice = {}
    for platform in ("kdp", "ingram", "other"):
        if manual:
            level = "manual"
        elif fonts or report.get("transparency_issue_count") or (platform == "ingram" and (ink or color)):
            level = "partial" if report.get("low_dpi_images") else "fixable"
        elif report.get("low_dpi_images"):
            level = "manual"
        elif ink or color or not pdfx or report.get("pages_missing_trimbox") or report.get("pages_missing_bleedbox"):
            level = "optional"
        else:
            level = "clear"
        advice[platform] = level
    return advice


def summarize_issues(report: dict[str, Any]) -> dict[str, Any]:
    """Build a crisp, human-readable defect summary for the frontend UI."""
    errors = list(report.get("errors") or [])
    warnings = list(report.get("warnings") or [])
    low_dpi = list(report.get("low_dpi_images") or [])
    critical = [img for img in low_dpi if img.get("severity") == "critical" or
                (not img.get("severity") and float(img.get("effective_dpi", 300)) < 180)]
    worst = min(critical, key=lambda img: img["effective_dpi"], default=None)
    guidance = print_guidance(report)
    # The inspection runs before the customer selects a platform.
    scope = next(level for level in ("fixable", "partial", "manual", "optional", "clear")
                 if level in guidance.values())
    return {
        "guidance": guidance,
        "repair_scope": scope,
        "passed_strict": bool(report.get("passed_strict_ingramspark")),
        "page_count": int(report.get("page_count") or 0),
        "file_size_kb": float(report.get("file_size_kb") or 0.0),
        "max_tac_pct": float(report.get("max_tac_pct") or 0.0),
        "pct_pixels_over_240": float(report.get("pct_pixels_over_240") or 0.0),
        "pdfx_version": report.get("pdfx_version"),
        "pdfx_checks_passed": bool(report.get("pdfx_checks_passed")),
        "tac_pages": report.get("tac_pages", []),
        "tac_method": report.get("tac_method"),
        "ink_comparison": report.get("ink_comparison"),
        "has_pdfx_output_intent": bool(report.get("has_pdfx_output_intent")),
        "color_scan": report.get("color_scan"),
        "object_icc_count": int(report.get("object_icc_count") or 0),
        "device_rgb_object_count": int(report.get("device_rgb_object_count") or 0),
        "transparency_issue_count": int(report.get("transparency_issue_count") or 0),
        "unembedded_fonts": list(report.get("unembedded_fonts") or []),
        "unembedded_nonstandard_fonts": list(report.get("unembedded_nonstandard_fonts") or []),
        "can_auto_fix": scope == "fixable",
        "has_existing_bleed": bool(report.get("has_existing_bleed")),
        "min_bleed_in": float(report.get("min_bleed_in") or 0.0),
        "pages_missing_trimbox": int(report.get("pages_missing_trimbox") or 0),
        "pages_missing_bleedbox": int(report.get("pages_missing_bleedbox") or 0),
        "has_canva_metadata": bool(report.get("has_canva_metadata")),
        "first_page_mediabox_in": report.get("first_page_mediabox_in"),
        "first_page_trimbox_in": report.get("first_page_trimbox_in"),
        "low_dpi_count": len(low_dpi),
        "critical_dpi": {"count": len(critical), "page": worst["page"],
                         "dpi": worst["effective_dpi"]} if worst else None,
        "low_dpi_images": low_dpi[:10],
        "errors": errors,
        "warnings": warnings,
        "defect_count": len(errors),
    }


def _kill_process_tree(proc: asyncio.subprocess.Process) -> None:
    """Terminate the worker subprocess AND any child Ghostscript processes cleanly."""
    if proc.returncode is not None:
        return
    try:
        if os.name != "nt" and proc.pid:
            os.killpg(proc.pid, signal.SIGKILL)
        elif os.name == "nt" and proc.pid:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
            if proc.returncode is None:
                proc.kill()
        else:
            proc.kill()
    except ProcessLookupError:
        pass
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


class PreflightService:
    def __init__(
        self,
        settings: Settings,
        db: Database,
        *,
        inspect_fn: Callable[..., Any] = pe.inspect_pdf,
        fix_fn: Callable[..., dict[str, Any]] = pe.fix_pdf,
    ):
        self.settings = settings
        self.db = db
        self.inspect_fn = inspect_fn
        self.fix_fn = fix_fn
        self._semaphore = asyncio.Semaphore(settings.max_concurrent_jobs)
        self.settings.data_dir.mkdir(parents=True, exist_ok=True)

    def job_dir(self, job_id: str) -> Path:
        return self.settings.data_dir / "jobs" / job_id

    def input_pdf_path(self, job_id: str) -> Path:
        return self.job_dir(job_id) / "input.pdf"

    def output_pdf_path(self, job_id: str) -> Path:
        return self.job_dir(job_id) / "output.pdf"

    def _resolve_gs_bin(self) -> str | None:
        if self.settings.gs_bin:
            return self.settings.gs_bin
        try:
            return pe.find_ghostscript()
        except FileNotFoundError:
            return None

    async def _run_worker(
        self,
        payload: dict[str, Any],
        result_path: Path,
        timeout_sec: int,
    ) -> dict[str, Any]:
        worker_script = Path(__file__).resolve().parent / "_worker.py"
        result_path.unlink(missing_ok=True)
        req_bytes = json.dumps(payload).encode("utf-8")
        proc = await asyncio.create_subprocess_exec(
            sys.executable,
            str(worker_script),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            start_new_session=(os.name != "nt"),
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(req_bytes), timeout=timeout_sec)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            _kill_process_tree(proc)
            await proc.wait()
            result_path.unlink(missing_ok=True)
            raise
        if proc.returncode != 0:
            result_path.unlink(missing_ok=True)
            err_tail = (stderr or stdout).decode("utf-8", errors="replace").strip()[-500:]
            logger.error("Worker process failed (mode=%s, rc=%s): %s", payload.get("mode"), proc.returncode, err_tail)
            raise RuntimeError("Internal PDF engine error while processing this file.")
        try:
            return json.loads(result_path.read_text(encoding="utf-8"))
        finally:
            result_path.unlink(missing_ok=True)

    async def dpi_only(self, path: Path, disconnected: Callable) -> dict[str, Any]:
        result = path.with_suffix(".json")
        payload = dict(mode="dpi", input_pdf=str(path), result_json_path=str(result),
                       max_side=self.settings.max_page_dim_in, max_area=self.settings.max_page_area_sq_in)

        async def scan():
            async with self._semaphore:
                return await self._run_worker(payload, result, min(30, self.settings.inspect_timeout_sec))

        task = asyncio.create_task(scan())
        try:
            for _ in range(90):
                done, _ = await asyncio.wait([task], timeout=0.5)
                if done:
                    return task.result()
                if await disconnected():
                    raise asyncio.TimeoutError
            raise asyncio.TimeoutError
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def run_inspect(self, pdf_path: Path, *, color_scan: bool = False) -> dict[str, Any]:
        gs_exe = self._resolve_gs_bin()
        async with self._semaphore:
            if self.inspect_fn is pe.inspect_pdf:
                result_path = pdf_path.with_suffix(".inspect.json")
                data = await self._run_worker(
                    {
                        "mode": "inspect",
                        "color_scan": color_scan,
                        "input_pdf": str(pdf_path),
                        "result_json_path": str(result_path),
                        "gs_exe": gs_exe,
                        "tac_limit": 240.0,
                        "tac_sample_pages": 0,
                        "tac_dpi": 100,
                    },
                    result_path=result_path,
                    timeout_sec=max(120, self.settings.inspect_timeout_sec),
                )
                return data["report"]
            raw = await asyncio.wait_for(
                asyncio.to_thread(
                    self.inspect_fn,
                    pdf_path,
                    gs_exe=gs_exe,
                    tac_limit=240.0,
                    tac_sample_pages=0,
                    tac_dpi=100,
                ),
                timeout=self.settings.inspect_timeout_sec,
            )
        return serialize_report(raw)

    async def layout(self, path, spec):
        async with self._semaphore:
            with tempfile.TemporaryDirectory(dir=path.parent) as td:
                result = Path(td) / "layout.json"
                return await self._run_worker(
                    {"mode": "layout", "spec": spec, "input_pdf": str(path), "result_json_path": str(result)},
                    result_path=result, timeout_sec=self.settings.inspect_timeout_sec)

    async def preview(self, path, page, preset):
        async with self._semaphore:
            with tempfile.TemporaryDirectory(dir=path.parent) as td:
                result = Path(td) / "preview.json"
                return await self._run_worker(
                    {"mode": "preview", "page": page, "preset": preset, "input_pdf": str(path),
                     "gs_exe": self._resolve_gs_bin(), "result_json_path": str(result)},
                    result_path=result, timeout_sec=60)

    async def process_paid_job(self, job_id: str) -> dict[str, Any] | None:
        """Execute real preflight_engine.fix_pdf() + post-fix inspect_pdf() verification (single-flight locked)."""
        claimed, job = self.db.claim_paid_for_processing(job_id)
        if not job:
            return None
        if not claimed:
            return job

        remaining = (dt.datetime.fromisoformat(job["expires_at"]) - dt.datetime.now(dt.timezone.utc)).total_seconds()
        try:
            if remaining > 0:
                result = await asyncio.wait_for(self._convert(job_id, job), timeout=remaining)
                if result and result["status"] == "failed":
                    self.db.log_event("fix_failed", job_id=job_id)
                    if self.db.refund_license_usage_for_job(job_id, "paid_fix_failed"):
                        self.db.log_event("license_credit_refunded", job_id=job_id, meta={"reason": "paid_fix_failed"})
                    else:
                        self.db.log_event("refund_required", job_id=job_id, meta={"reason": "paid_fix_failed"})
                return result
        except asyncio.TimeoutError:
            pass
        self.db.log_event("fix_failed", job_id=job_id)
        if self.db.refund_license_usage_for_job(job_id, "expired_during_conversion"):
            self.db.log_event("license_credit_refunded", job_id=job_id, meta={"reason": "expired_during_conversion"})
        else:
            self.db.log_event("refund_required", job_id=job_id, meta={"reason": "expired_during_conversion"})
        self.db.update_job(job_id, status="failed", error_message="Expired during conversion. Contact support for a refund.")
        self.cleanup_expired_jobs()
        return self.db.get_job(job_id)

    async def _convert(self, job_id, job):
        preset = PRESETS.get(job["preset"], PRESETS["ingramspark_cover"])
        in_path = self.input_pdf_path(job_id)
        out_path = self.output_pdf_path(job_id)
        if not in_path.exists():
            logger.error("Paid job %s missing input file on disk", job_id)
            return self.db.update_job(
                job_id,
                status="failed",
                error_message=(
                    f"Original uploaded PDF is no longer on disk. "
                    f"Please contact support with Job ID {job_id} for a refund."
                ),
            )

        gs_exe = self._resolve_gs_bin()
        eff_fix_timeout = max(
            self.settings.fix_timeout_sec,
            min(600, 60 + int(job.get("page_count") or 1) * 4),
        )
        try:
            async with self._semaphore:
                if self.fix_fn is pe.fix_pdf and self.inspect_fn is pe.inspect_pdf:
                    result_path = out_path.with_suffix(".result.json")
                    data = await self._run_worker(
                        {
                            "mode": "fix",
                            "input_pdf": str(in_path),
                            "output_pdf": str(out_path),
                            "result_json_path": str(result_path),
                            "target_icc_path": str(PROFILES_DIR / preset.target_icc),
                            "source_cmyk_icc_path": str(PROFILES_DIR / preset.source_cmyk_icc),
                            "condition_id": preset.condition_id,
                            "condition_desc": preset.condition_desc,
                            "bleed_mode": preset.bleed_mode,
                            "color_mode": preset.color_mode,
                            "gs_exe": gs_exe,
                            "max_tac_pct": preset.max_tac_pct,
                            "fix_timeout_sec": eff_fix_timeout,
                            "tac_sample_pages": 0,
                            "tac_dpi": 100,
                        },
                        result_path=result_path,
                        timeout_sec=eff_fix_timeout + max(120, self.settings.inspect_timeout_sec),
                    )
                    fix_meta, post_report = data["fix_meta"], data["post_report"]
                else:
                    fix_meta = await asyncio.wait_for(
                        asyncio.to_thread(
                            self.fix_fn,
                            input_pdf=in_path,
                            output_pdf=out_path,
                            target_icc_path=PROFILES_DIR / preset.target_icc,
                            source_cmyk_icc_path=PROFILES_DIR / preset.source_cmyk_icc,
                            condition_id=preset.condition_id,
                            condition_desc=preset.condition_desc,
                            bleed_mode=preset.bleed_mode,
                            color_mode=preset.color_mode,
                            gs_exe=gs_exe,
                            max_tac_pct=preset.max_tac_pct,
                            workers=1,
                        ),
                        timeout=self.settings.fix_timeout_sec,
                    )
                    post_raw = await asyncio.wait_for(
                        asyncio.to_thread(
                            self.inspect_fn,
                            out_path,
                            gs_exe=gs_exe,
                            tac_limit=preset.max_tac_pct,
                            tac_sample_pages=0,
                            tac_dpi=100,
                        ),
                        timeout=self.settings.inspect_timeout_sec,
                    )
                    post_report = serialize_report(post_raw)

            review = job["inspect_json"].get("layout_review")
            if review and not _output_matches_layout(out_path, review, job["page_count"]):
                post_report["passed_strict_ingramspark"] = False
                post_report["errors"] = list(post_report.get("errors") or []) + [
                    "Converted page count or dimensions differ from the checked layout."]
            sub_nonstd = list((fix_meta or {}).get("substituted_nonstandard_fonts") or [])
            if sub_nonstd or not post_report.get("passed_strict_ingramspark"):
                reasons = list(post_report.get("errors") or [])
                if sub_nonstd:
                    names = ", ".join(sorted({str(x.get("original", "")) for x in sub_nonstd if x.get("original")}))
                    reasons.append(
                        f"Missing custom font(s) ({names}) were not embedded in your source PDF and would be substituted with a fallback font."
                    )
                rem_errors = "; ".join(reasons or ["Strict PDF/X-1a post-check did not pass."])
                logger.warning("Quality gate blocked paid job %s (order=%s): %s", job_id, job.get("creem_order_id"), rem_errors)
                self.db.log_event(
                    "fix_failed_postcheck",
                    job_id=job_id,
                    client_ip_hash=job.get("client_ip_hash"),
                    meta={
                        "preset": preset.id,
                        "post_max_tac_pct": float(post_report.get("max_tac_pct") or 0.0),
                        "errors": reasons,
                    },
                )
                return self.db.update_job(
                    job_id,
                    status="failed",
                    fix_meta_json=fix_meta,
                    post_inspect_json=post_report,
                    error_message=(
                        f"Strict PDF/X-1a quality gate blocked delivery: {rem_errors} "
                        f"(Job ID: {job_id} — do not pay again; contact support for a free manual check or full refund.)"
                    ),
                )

            updated = self.db.update_job(
                job_id,
                status="ready",
                fix_meta_json=fix_meta,
                post_inspect_json=post_report,
            )
            self.db.log_event(
                "fix_completed",
                job_id=job_id,
                client_ip_hash=job.get("client_ip_hash"),
                meta={
                    "preset": preset.id,
                    "post_passed_strict": bool(post_report.get("passed_strict_ingramspark")),
                    "post_max_tac_pct": float(post_report.get("max_tac_pct") or 0.0),
                },
            )
            logger.info("Paid job %s completed cleanly (preset=%s, TAC=%.1f%%)", job_id, preset.id, float(post_report.get("max_tac_pct") or 0.0))
            return updated
        except asyncio.TimeoutError:
            logger.error("Paid job %s timed out during conversion", job_id)
            return self.db.update_job(
                job_id,
                status="failed",
                error_message=(
                    f"PDF conversion timed out. Do not pay again — contact support with Job ID {job_id} "
                    "for manual conversion or a full refund."
                ),
            )
        except Exception:
            logger.exception("Paid job %s failed unexpectedly", job_id)
            return self.db.update_job(
                job_id,
                status="failed",
                error_message=(
                    f"Conversion failed due to an internal PDF engine error. Do not pay again — "
                    f"contact support with Job ID {job_id} for a free manual check or full refund."
                ),
            )

    def cleanup_expired_jobs(self, now: dt.datetime | None = None) -> int:
        """Delete expired PDF files from disk and mark SQLite rows expired (retaining funnel counts)."""
        expired = self.db.list_expired_jobs(now)
        cleaned = 0
        for job in expired:
            jdir = self.job_dir(job["id"])
            if jdir.exists():
                try:
                    shutil.rmtree(jdir)
                except OSError:
                    logger.warning("Retrying cleanup next cycle for job %s", job["id"])
                    continue
            self.db.update_job(job["id"], status="expired")
            cleaned += 1
        return cleaned
