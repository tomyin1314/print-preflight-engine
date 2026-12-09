"""Isolated single-job subprocess worker for fix_pdf + post-fix inspect_pdf.

Writes result JSON to a dedicated file (never stdout) so native C-library
warnings on stdout/stderr can never corrupt IPC.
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


def main() -> None:
    req = json.loads(sys.stdin.read())
    out_pdf = Path(req["output_pdf"])
    result_path = Path(req["result_json_path"])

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
    )
    post_raw = pe.inspect_pdf(
        out_pdf,
        gs_exe=req.get("gs_exe"),
        tac_limit=float(req["max_tac_pct"]),
        tac_sample_pages=5,
        tac_dpi=100,
    )
    post_report = dataclasses.asdict(post_raw) if dataclasses.is_dataclass(post_raw) else post_raw
    result_path.write_text(
        json.dumps({"fix_meta": fix_meta, "post_report": post_report}, ensure_ascii=False),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
