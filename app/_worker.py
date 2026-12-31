"""Isolated single-job subprocess worker for inspect_pdf and fix_pdf + post-fix inspect_pdf.

Writes result JSON to a dedicated file (never stdout) so native C-library warnings on
stdout/stderr can never corrupt IPC. Launched in its own process group (`start_new_session=True`
on POSIX) so timeout cancellation kills both Python and any child Ghostscript process cleanly.
"""
from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import preflight_engine as pe  # noqa: E402


def _to_dict(obj: object) -> dict:
    return dataclasses.asdict(obj) if dataclasses.is_dataclass(obj) else obj  # type: ignore[return-value]


def main() -> None:
    req = json.loads(sys.stdin.read())
    mode = req.get("mode", "fix")
    result_path = Path(req["result_json_path"])
    sample_pages = int(req.get("tac_sample_pages", 0))
    tac_dpi = int(req.get("tac_dpi", 100))

    if mode == "dpi":
        from app.dpi_scan import limit_worker_memory, scan
        limit_worker_memory()
        data = scan(Path(req["input_pdf"]), req["max_side"], req["max_area"])
        result_path.write_text(json.dumps(data), encoding="utf-8")
        return

    if mode == "layout":
        from app.layout import check
        result = check(req["input_pdf"], **req["spec"])
        result_path.write_text(json.dumps(result), encoding="utf-8")
        return

    if mode == "preview":
        from app.preview import compare
        result = compare(Path(req["input_pdf"]), req["page"], req["preset"], req["gs_exe"], result_path.parent)
        result_path.write_text(json.dumps(result), encoding="utf-8")
        return

    if mode == "inspect":
        raw = pe.inspect_pdf(
            Path(req["input_pdf"]),
            gs_exe=req.get("gs_exe"),
            tac_limit=float(req.get("tac_limit", 240.0)),
            tac_sample_pages=sample_pages,
            tac_dpi=tac_dpi,
        )
        report = _to_dict(raw)
        if req.get("color_scan"):
            from app.color_scan import scan_colors
            report["color_scan"] = scan_colors(req["input_pdf"])
        result_path.write_text(json.dumps({"report": report}, ensure_ascii=False), encoding="utf-8")
        return

    out_pdf = Path(req["output_pdf"])
    fix_meta = pe.fix_pdf(
        input_pdf=Path(req["input_pdf"]),
        output_pdf=out_pdf,
        target_icc_path=Path(req["target_icc_path"]),
        source_cmyk_icc_path=Path(req["source_cmyk_icc_path"]),
        condition_id=req["condition_id"],
        condition_desc=req["condition_desc"],
        bleed_mode=req["bleed_mode"],
        color_mode=req["color_mode"],
        gs_exe=req.get("gs_exe"),
        max_tac_pct=float(req["max_tac_pct"]),
        workers=1,
        gs_timeout_sec=int(req.get("fix_timeout_sec", 180)),
    )
    post_raw = pe.inspect_pdf(
        out_pdf,
        gs_exe=req.get("gs_exe"),
        tac_limit=float(req["max_tac_pct"]),
        tac_sample_pages=sample_pages,
        tac_dpi=tac_dpi,
    )
    result_path.write_text(
        json.dumps({"fix_meta": fix_meta, "post_report": _to_dict(post_raw)}, ensure_ascii=False),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
