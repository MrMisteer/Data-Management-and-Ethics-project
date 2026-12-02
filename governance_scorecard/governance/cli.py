"""CLI for the KPI registry.

    python -m governance.cli validate            # check kpi_definitions.yml
    python -m governance.cli catalog             # regenerate docs/kpi_catalog.md
    python -m governance.cli load [--db governance.duckdb]   # create tables + load dim_kpi
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from governance.kpi_registry import DEFAULT_PATH, DIMENSIONS, load_raw, load_registry, validate

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "sql" / "metrics_contract.sql"
CATALOG = ROOT / "docs" / "kpi_catalog.md"


def cmd_validate(_args) -> int:
    errors = validate(load_raw(DEFAULT_PATH))
    if errors:
        print("KPI registry INVALID:")
        for e in errors:
            print(" -", e)
        return 1
    print(f"KPI registry OK ({len(load_registry())} KPIs)")
    return 0


def _fmt(v: float, unit: str) -> str:
    suffix = {"pct": " %", "hours": " h", "count": ""}[unit]
    return f"{v:g}{suffix}"


def build_catalog() -> str:
    raw, kpis = load_raw(DEFAULT_PATH), load_registry()
    out = [
        "# KPI catalog - ShopFast Governance Scorecard",
        "",
        "> Generated from `governance/kpi_definitions.yml` - do not edit by hand "
        "(`python -m governance.cli catalog`).",
        "",
        "Status rule: **green** = target met, **amber** = between target and warn threshold, **red** = beyond warn threshold.",
        "",
        "## Summary",
        "",
        "| ID | KPI | Dimension | Target | Amber until | Owner | Frequency |",
        "|---|---|---|---|---|---|---|",
    ]
    for k in kpis.values():
        sign = ">=" if k.higher_is_better else "<="
        out.append(f"| {k.id} | {k.name} | {k.dimension} | {sign} {_fmt(k.target, k.unit)} | "
                   f"{sign} {_fmt(k.warn, k.unit)} | {k.owner} | {k.frequency} |")
    for dim in DIMENSIONS:
        group = [k for k in kpis.values() if k.dimension == dim]
        out += ["", f"## {dim.capitalize() if dim != 'pii' else 'PII protection'}", ""]
        for k in group:
            sign = ">=" if k.higher_is_better else "<="
            a = k.acts_when_red
            out += [
                f"### {k.id} - {k.name}", "",
                f"- **Definition:** {k.definition}",
                f"- **Formula:** `{k.formula}`",
                f"- **Numerator / denominator:** {k.numerator} / {k.denominator}",
                f"- **Target:** {sign} {_fmt(k.target, k.unit)} (amber {sign} {_fmt(k.warn, k.unit)}, otherwise red)",
                f"- **Owner (accountable):** {k.owner}",
                f"- **Source:** {k.source}",
                f"- **Frequency:** {k.frequency}",
                f"- **Drill-down:** {k.drill_down}",
                f"- **When red:** {a['first_responder']} acts within {a['sla_days']} day(s): {a['action']} "
                f"Escalate to {a['escalate_to']} after {a['escalate_after_days']} consecutive red day(s).",
                "",
            ]
    return "\n".join(out)


def cmd_catalog(_args) -> int:
    if cmd_validate(_args):
        return 1
    CATALOG.parent.mkdir(exist_ok=True)
    CATALOG.write_text(build_catalog(), encoding="utf-8")
    print(f"Wrote {CATALOG.relative_to(ROOT)}")
    return 0


def cmd_load(args) -> int:
    import duckdb  # imported lazily so validate/catalog work without duckdb

    if cmd_validate(args):
        return 1
    con = duckdb.connect(args.db)
    contract_sql = CONTRACT.read_text(encoding="utf-8")
    if Path(args.db).stem.lower() != "governance":
        contract_sql = contract_sql.replace("governance.governance.", "governance.")
    con.execute(contract_sql)
    dim_table = "governance.governance.dim_kpi" if Path(args.db).stem.lower() == "governance" else "governance.dim_kpi"
    con.execute(f"DELETE FROM {dim_table}")
    for k in load_registry().values():
        a = k.acts_when_red
        con.execute(
            f"INSERT INTO {dim_table} VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [k.id, k.name, k.dimension, k.definition, k.formula, k.unit, k.direction,
             float(k.target), float(k.warn), k.owner, k.source, k.frequency, k.drill_down,
             a["first_responder"], a["action"], a["sla_days"], a["escalate_to"], a["escalate_after_days"]],
        )
    n = con.execute(f"SELECT count(*) FROM {dim_table}").fetchone()[0]
    print(f"Loaded {n} KPIs into {args.db}")
    con.close()
    return 0


def cmd_collect(args) -> int:
    from scripts.collect_metrics import main as collect_main

    argv = ["--db", args.db]
    if args.data_db:
        argv += ["--data-db", args.data_db]
    if args.manifest:
        argv += ["--manifest", args.manifest]
    if args.run_results:
        argv += ["--run-results", args.run_results]
    if args.sources:
        argv += ["--sources", args.sources]
    if args.gx_results:
        argv += ["--gx-results", args.gx_results]
    return collect_main_from_argv(collect_main, argv)


def collect_main_from_argv(collect_main, argv) -> int:
    import sys
    original = sys.argv
    try:
        sys.argv = [original[0]] + argv
        return collect_main()
    finally:
        sys.argv = original


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="governance.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate").set_defaults(fn=cmd_validate)
    sub.add_parser("catalog").set_defaults(fn=cmd_catalog)
    s = sub.add_parser("load")
    s.add_argument("--db", default=str(ROOT / "governance.duckdb"))
    s.set_defaults(fn=cmd_load)
    c = sub.add_parser("collect")
    c.add_argument("--db", default=str(ROOT / "governance.duckdb"))
    c.add_argument("--data-db")
    c.add_argument("--manifest")
    c.add_argument("--run-results")
    c.add_argument("--sources")
    c.add_argument("--gx-results")
    c.set_defaults(fn=cmd_collect)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
