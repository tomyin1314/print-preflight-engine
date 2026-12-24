"""Generate AppSumo 1-column CSV code batches and seed/revoke them into InkCap SQLite or API.

Usage examples:
  # Generate 1,000 Tier 1 ($39, 15/mo) + 1,000 Tier 2 ($69, 50/mo) + QA codes locally into a folder:
  python scripts/appsumo_codes.py generate --out-dir ./appsumo-codes --tier1 1000 --tier2 1000 --qa 2

  # Seed a CSV directly into a local/VPS SQLite database (idempotent):
  python scripts/appsumo_codes.py seed-db --db /data/inkcap.sqlite3 --csv ./appsumo-codes/appsumo_tier1_1000.csv --tier appsumo_tier1

  # Seed a CSV remotely over HTTPS via ADMIN_METRICS_TOKEN:
  python scripts/appsumo_codes.py seed-api --base-url https://inkcappdf.com --token "$ADMIN_METRICS_TOKEN" --csv ./appsumo-codes/appsumo_tier1_1000.csv --tier appsumo_tier1

  # Revoke refunded codes from an AppSumo refund CSV:
  python scripts/appsumo_codes.py revoke-api --base-url https://inkcappdf.com --token "$ADMIN_METRICS_TOKEN" --csv ./refunded.csv --reason "appsumo_refund"
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db import Database  # noqa: E402
from app.licenses import LICENSE_TIERS, generate_unique_codes, normalize_license_code  # noqa: E402


def _write_single_col_csv(path: Path, codes: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # AppSumo requires 1 column, 1 code per row, NO header row.
    path.write_text("\n".join(codes) + ("\n" if codes else ""), encoding="utf-8")


def _read_codes_csv(path: Path) -> list[str]:
    codes: list[str] = []
    seen: set[str] = set()
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.reader(f):
            if not row:
                continue
            raw = row[0].strip()
            if not raw or raw.lower() in {"code", "codes", "coupon", "license_code"}:
                continue
            norm = normalize_license_code(raw)
            if norm and norm not in seen:
                seen.add(norm)
                codes.append(norm)
    return codes


def _post_json(url: str, token: str, payload: dict) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def cmd_generate(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    if args.codes > 0:
        c = generate_unique_codes("appsumo_code", args.codes)
        p = out_dir / f"inkcap_appsumo_codes_{args.codes}.csv"
        _write_single_col_csv(p, c)
        print(f"Wrote {len(c)} AppSumo ($49, 20/mo, stackable x3) codes -> {p}")
    if args.tier1 > 0:
        t1 = generate_unique_codes("appsumo_tier1", args.tier1)
        p1 = out_dir / f"inkcap_appsumo_tier1_{args.tier1}.csv"
        _write_single_col_csv(p1, t1)
        print(f"Wrote {len(t1)} Tier 1 ($39, 15/mo) codes -> {p1}")
    if args.tier2 > 0:
        t2 = generate_unique_codes("appsumo_tier2", args.tier2)
        p2 = out_dir / f"inkcap_appsumo_tier2_{args.tier2}.csv"
        _write_single_col_csv(p2, t2)
        print(f"Wrote {len(t2)} Tier 2 ($69, 50/mo) codes -> {p2}")
    if args.qa > 0:
        qa = generate_unique_codes("appsumo_code", args.qa, prefix=LICENSE_TIERS["appsumo_code"]["qa_prefix"])
        _write_single_col_csv(out_dir / f"inkcap_qa_codes_{args.qa}.csv", qa)
        print(f"Wrote QA codes: {', '.join(qa)}")
    return 0


def cmd_seed_db(args: argparse.Namespace) -> int:
    tier_info = LICENSE_TIERS[args.tier]
    codes = _read_codes_csv(Path(args.csv))
    db = Database(Path(args.db))
    entries = [
        {
            "code": c,
            "tier": args.tier,
            "monthly_limit": tier_info["monthly_limit"],
            "source": args.source,
            "notes": args.notes,
        }
        for c in codes
    ]
    res = db.seed_licenses(entries)
    print(json.dumps({"tier": args.tier, "total_in_csv": len(codes), **res}, ensure_ascii=False))
    return 0


def cmd_seed_api(args: argparse.Namespace) -> int:
    tier_info = LICENSE_TIERS[args.tier]
    codes = _read_codes_csv(Path(args.csv))
    url = args.base_url.rstrip("/") + "/api/admin/licenses/seed"
    inserted = 0
    skipped = 0
    batch_size = 250
    for i in range(0, len(codes), batch_size):
        chunk = codes[i : i + batch_size]
        res = _post_json(
            url,
            args.token,
            {
                "codes": [
                    {
                        "code": c,
                        "tier": args.tier,
                        "monthly_limit": tier_info["monthly_limit"],
                        "source": args.source,
                        "notes": args.notes,
                    }
                    for c in chunk
                ]
            },
        )
        inserted += int(res.get("inserted", 0))
        skipped += int(res.get("skipped", 0))
    print(json.dumps({"tier": args.tier, "total_in_csv": len(codes), "inserted": inserted, "skipped": skipped}))
    return 0


def cmd_revoke_api(args: argparse.Namespace) -> int:
    codes = _read_codes_csv(Path(args.csv))
    url = args.base_url.rstrip("/") + "/api/admin/licenses/revoke"
    res = _post_json(url, args.token, {"codes": codes, "reason": args.reason})
    print(json.dumps(res, ensure_ascii=False))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="InkCap AppSumo license code utility")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_gen = sub.add_parser("generate")
    p_gen.add_argument("--out-dir", required=True)
    p_gen.add_argument("--codes", type=int, default=1000)
    p_gen.add_argument("--tier1", type=int, default=0)
    p_gen.add_argument("--tier2", type=int, default=0)
    p_gen.add_argument("--qa", type=int, default=2)
    p_gen.set_defaults(func=cmd_generate)

    p_sdb = sub.add_parser("seed-db")
    p_sdb.add_argument("--db", required=True)
    p_sdb.add_argument("--csv", required=True)
    p_sdb.add_argument("--tier", choices=sorted(LICENSE_TIERS), required=True)
    p_sdb.add_argument("--source", default="appsumo")
    p_sdb.add_argument("--notes", default=None)
    p_sdb.set_defaults(func=cmd_seed_db)

    p_sapi = sub.add_parser("seed-api")
    p_sapi.add_argument("--base-url", required=True)
    p_sapi.add_argument("--token", required=True)
    p_sapi.add_argument("--csv", required=True)
    p_sapi.add_argument("--tier", choices=sorted(LICENSE_TIERS), required=True)
    p_sapi.add_argument("--source", default="appsumo")
    p_sapi.add_argument("--notes", default=None)
    p_sapi.set_defaults(func=cmd_seed_api)

    p_rapi = sub.add_parser("revoke-api")
    p_rapi.add_argument("--base-url", required=True)
    p_rapi.add_argument("--token", required=True)
    p_rapi.add_argument("--csv", required=True)
    p_rapi.add_argument("--reason", default="appsumo_refund")
    p_rapi.set_defaults(func=cmd_revoke_api)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
