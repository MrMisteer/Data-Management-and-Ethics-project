"""DEMO DATA ONLY - generates 60 days of synthetic KPI values so the dashboard (and the
tests of the whole team) can be developed before the Custodian pipeline is ready.
Replace by the real pipeline output as soon as available.

    python scripts/seed_demo_metrics.py --db governance.duckdb --days 60
"""
from __future__ import annotations

import argparse
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from governance.cli import CONTRACT, cmd_load  # noqa: E402
from governance.kpi_registry import load_registry  # noqa: E402

MODELS = ["stg_customers", "stg_orders", "stg_order_items", "stg_payments",
          "stg_products", "stg_support_tickets", "stg_marketing_campaign_export"]

# (start, end) of a linear improvement over the period -> "are we getting better?"
SHAPE = {
    "OWN_01": (40, 100), "OWN_02": (30, 95), "DOC_01": (35, 100), "DOC_02": (15, 78),
    "QUA_01": (90, 98.5), "QUA_02": (88, 97), "QUA_03": (1.2, 0.2), "QUA_04": (0.9, 0.3),
    "QUA_05": (75, 96), "FRE_01": (70, 100), "FRE_02": (60, 20), "PII_01": (40, 100),
    "PII_02": (8, 1), "PII_03": (45, 3),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="governance.duckdb")
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    rnd = random.Random(args.seed)

    class A:  # reuse cmd_load to create tables + load dim_kpi
        db = args.db
    cmd_load(A)

    kpis = load_registry()
    con = duckdb.connect(args.db)
    metrics_table = "governance.governance.kpi_metrics" if Path(args.db).stem.lower() == "governance" else "governance.kpi_metrics"
    con.execute(f"DELETE FROM {metrics_table} WHERE run_id LIKE 'demo-%'")
    today, rows = date.today(), []
    for i in range(args.days):
        d = today - timedelta(days=args.days - 1 - i)
        ts = datetime.combine(d, datetime.min.time()) + timedelta(hours=6)
        run = f"demo-{d.isoformat()}"
        for kid, k in kpis.items():
            lo, hi = SHAPE[kid]
            base = lo + (hi - lo) * i / max(args.days - 1, 1)
            gval = max(base + rnd.uniform(-1, 1) * (abs(hi - lo) * 0.03), 0)
            if k.unit == "pct":
                gval = min(gval, 100)
            den = 1.0 if k.unit != "pct" else 100.0
            rows.append((d, run, kid, "global", "__global__", gval * den / 100 if k.unit == "pct" else gval,
                         den if k.unit == "pct" else None, gval, ts))
            if k.unit != "hours":       # model-level drill-down rows
                for m in MODELS:
                    mv = max(gval + rnd.uniform(-1, 1) * (abs(hi - lo) * 0.25), 0)
                    mv = min(mv, 100) if k.unit == "pct" else mv
                    rows.append((d, run, kid, "model", m, None, None, mv, ts))
    con.executemany(f"INSERT OR REPLACE INTO {metrics_table} VALUES (?,?,?,?,?,?,?,?,?)", rows)
    n = con.execute(f"SELECT count(*) FROM {metrics_table}").fetchone()[0]
    print(f"Seeded {len(rows)} demo rows ({n} total) into {args.db}")


if __name__ == "__main__":
    main()
