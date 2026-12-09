"""PDF inspection, fixing, filename safety, concurrency control, and 24h TTL cleanup."""
from __future__ import annotations

import asyncio
import dataclasses
import datetime as dt
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Callable

import pikepdf

from app.config import PRESETS, PROFILES_DIR, ROOT_DIR, Settings
from app.db import Database

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import preflight_engine as pe  # noqa: E402

SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(raw_name: str | None) -> str:
    base = Path(raw_name or "manuscript.pdf").name
    cleaned = SAFE_NAME_RE.sub("_", base).strip("._") or "manuscript.pdf"
    if not cleaned.lower().endswith(".pdf"):
        cleaned += ".pdf"
    return cleaned[:100]


def fixed_download_name(original_filename: str, preset_id: str) -> str:
    stem = Path(sanitize_filename(original_filename)).stem
    suffix = "bw_pdfx1a" if preset_id == "kdp_bw_interior" else "ingramspark_pdfx1a"
    return f"{stem}_{suffix}.pdf"


def hash_ip(ip: str | None) -> str:
    return hashlib.sha256((ip or "unknown").encode("utf-8")).hexdigest()[:16]


def validate_pdf_file(pdf_path: Path, max_pages: int) -> int:
    """Verify PDF magic header and page count BEFORE invoking Ghostscript."""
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
                    if max(w_in, h_in) > 36.0:
                        raise ValueError(
                            f"Page {idx} is {w_in:.1f}\"×{h_in:.1f}\", exceeding the 36\" max print dimension supported."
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


def summarize_issues(report: dict[str, Any]) -> dict[str, Any]:
    """Build a crisp, human-readable defect summary for the frontend UI."""
    errors = list(report.get("errors") or [])
    warnings = list(report.get("warnings") or [])
    low_dpi = list(report.get("low_dpi_images") or [])
    return {
        "passed_strict": bool(report.get("passed_strict_ingramspark")),
        "page_count": int(report.get("page_count") or 0),
        "file_size_kb": float(report.get("file_size_kb") or 0.0),
        "max_tac_pct": float(report.get("max_tac_pct") or 0.0),
        "pct_pixels_over_240": float(report.get("pct_pixels_over_240") or 0.0),
        "pdfx_version": report.get("pdfx_version"),
        "has_pdfx_output_intent": bool(report.get("has_pdfx_output_intent")),
        "object_icc_count": int(report.get("object_icc_count") or 0),
        "device_rgb_object_count": int(report.get("device_rgb_object_count") or 0),
        "transparency_issue_count": int(report.get("transparency_issue_count") or 0),
        "unembedded_fonts": list(report.get("unembedded_fonts") or []),
        "pages_missing_trimbox": int(report.get("pages_missing_trimbox") or 0),
        "pages_missing_bleedbox": int(report.get("pages_missing_bleedbox") or 0),
        "has_canva_metadata": bool(report.get("has_canva_metadata")),
        "first_page_mediabox_in": report.get("first_page_mediabox_in"),
        "first_page_trimbox_in": report.get("first_page_trimbox_in"),
        "low_dpi_count": len(low_dpi),
        "low_dpi_images": low_dpi[:10],
        "errors": errors,
        "warnings": warnings,
        "defect_count": len(errors),
    }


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

    async def run_inspect(self, pdf_path: Path) -> dict[str, Any]:
        gs_exe = self._resolve_gs_bin()
        async with self._semaphore:
            raw = await asyncio.wait_for(
                asyncio.to_thread(
                    self.inspect_fn,
                    pdf_path,
                    gs_exe=gs_exe,
                    tac_limit=240.0,
                    tac_sample_pages=5,
                    tac_dpi=100,
                ),
                timeout=self.settings.inspect_timeout_sec,
            )
        return serialize_report(raw)

    async def _run_isolated_fix_and_inspect(
        self,
        *,
        in_path: Path,
        out_path: Path,
        preset: Any,
        gs_exe: str | None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        worker_script = Path(__file__).resolve().parent / "_worker.py"
        result_path = out_path.with_suffix(".result.json")
        result_path.unlink(missing_ok=True)
        req_payload = json.dumps(
            {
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
            }
        ).encode("utf-8")
        proc = await asyncio.create_subprocess_exec(
            sys.executable,
            str(worker_script),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        total_timeout = self.settings.fix_timeout_sec + self.settings.inspect_timeout_sec
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(req_payload), timeout=total_timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            result_path.unlink(missing_ok=True)
            raise asyncio.TimeoutError("PDF conversion timed out.")
        if proc.returncode != 0:
            result_path.unlink(missing_ok=True)
            err_tail = (stderr or stdout).decode("utf-8", errors="replace").strip()[-400:]
            raise RuntimeError(f"Worker exited with code {proc.returncode}: {err_tail}")
        try:
            data = json.loads(result_path.read_text(encoding="utf-8"))
        finally:
            result_path.unlink(missing_ok=True)
        return data["fix_meta"], data["post_report"]

    async def process_paid_job(self, job_id: str) -> dict[str, Any] | None:
        """Execute real preflight_engine.fix_pdf() + post-fix inspect_pdf() verification (single-flight locked)."""
        claimed, job = self.db.claim_paid_for_processing(job_id)
        if not job:
            return None
        if not claimed:
            return job

        preset = PRESETS.get(job["preset"], PRESETS["ingramspark_cover"])
        in_path = self.input_pdf_path(job_id)
        out_path = self.output_pdf_path(job_id)
        if not in_path.exists():
            return self.db.update_job(
                job_id,
                status="failed",
                error_message="Original uploaded PDF has expired or is no longer on disk.",
            )

        gs_exe = self._resolve_gs_bin()
        try:
            async with self._semaphore:
                if self.fix_fn is pe.fix_pdf and self.inspect_fn is pe.inspect_pdf:
                    fix_meta, post_report = await self._run_isolated_fix_and_inspect(
                        in_path=in_path,
                        out_path=out_path,
                        preset=preset,
                        gs_exe=gs_exe,
                    )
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
                            tac_sample_pages=5,
                            tac_dpi=100,
                        ),
                        timeout=self.settings.inspect_timeout_sec,
                    )
                    post_report = serialize_report(post_raw)
            if not post_report.get("passed_strict_ingramspark"):
                rem_errors = "; ".join(post_report.get("errors") or ["Strict PDF/X-1a post-check did not pass."])
                self.db.log_event(
                    "fix_failed_postcheck",
                    job_id=job_id,
                    client_ip_hash=job.get("client_ip_hash"),
                    meta={
                        "preset": preset.id,
                        "post_max_tac_pct": float(post_report.get("max_tac_pct") or 0.0),
                        "errors": post_report.get("errors") or [],
                    },
                )
                return self.db.update_job(
                    job_id,
                    status="failed",
                    fix_meta_json=fix_meta,
                    post_inspect_json=post_report,
                    error_message=(
                        f"Strict PDF/X-1a quality gate blocked delivery: {rem_errors} "
                        f"(Job ID: {job_id} — please contact support for a free manual check or refund.)"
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
            return updated
        except Exception as exc:
            return self.db.update_job(
                job_id,
                status="failed",
                error_message=f"Processing failed: {exc}",
            )

    def cleanup_expired_jobs(self, now: dt.datetime | None = None) -> int:
        """Delete expired PDF files from disk and mark SQLite rows expired (retaining funnel counts)."""
        expired = self.db.list_expired_jobs(now)
        cleaned = 0
        for job in expired:
            jdir = self.job_dir(job["id"])
            if jdir.exists():
                shutil.rmtree(jdir, ignore_errors=True)
            self.db.update_job(job["id"], status="expired")
            cleaned += 1
        return cleaned
