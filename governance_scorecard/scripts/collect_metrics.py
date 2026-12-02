"""Custodian pipeline: collect ShopFast governance metrics into DuckDB.

Examples:
    python scripts/collect_metrics.py
    python scripts/collect_metrics.py --manifest ../dbt/target/manifest.json --run-results ../dbt/target/run_results.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterable, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from governance.cli import cmd_load  # noqa: E402
from governance.kpi_registry import load_registry  # noqa: E402

try:
    import duckdb
except ImportError:
    duckdb = None


ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent


def pct(numerator: Optional[float], denominator: Optional[float]) -> Optional[float]:
    if numerator is None or denominator is None or denominator == 0:
        return None
    return 100.0 * numerator / denominator


def read_json(path: Optional[Path]) -> dict:
    if path is None or not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def model_nodes(manifest: dict) -> dict[str, dict]:
    return {
        str(node["unique_id"]): node
        for node in (manifest.get("nodes") or {}).values()
        if node.get("resource_type") == "model"
    }


def collect_metadata(manifest: dict, catalog: dict) -> dict[str, Optional[float]]:
    nodes = model_nodes(manifest)
    model_count = len(nodes)

    owner_count = sum(
        1 for node in nodes.values()
        if str((node.get("meta") or {}).get("owner") or "").strip()
    )
    steward_count = sum(
        1 for node in nodes.values()
        if str((node.get("meta") or {}).get("steward") or "").strip()
    )
    described_models = sum(
        1 for node in nodes.values()
        if str(node.get("description") or "").strip()
    )

    documented_columns = 0
    column_count = 0
    detected_pii_columns: set[str] = []
    tagged_pii_columns: set[str] = []
    unprotected_marts: list[str] = []

    catalog_nodes = catalog.get("nodes") or {}
    for node_id, node in nodes.items():
        manifest_columns = node.get("columns") or {}
        catalog_node = catalog_nodes.get(node_id, {})
        catalog_columns = catalog_node.get("columns") or {}
        columns = manifest_columns or catalog_columns
        for column_name, column in columns.items():
            column_count += 1
            if str(column.get("description") or "").strip():
                documented_columns += 1
            meta = column.get("meta") or {}
            detected = meta.get("pii") is True or PII_NAME_RE.search(column_name) is not None
            if detected:
                detected_pii_columns.add(f"{node.get('name')}.{column_name}")
                if meta.get("pii") is True:
                    tagged_pii_columns.add(f"{node.get('name')}.{column_name}")
                node_name = str(node.get("name") or "")
                if "mart" in str(node.get("path") or "").lower() or "marts" in str(node.get("schema") or "").lower():
                    if not meta.get("masking"):
                        unprotected_marts.append(f"{node_name}.{column_name}")

    return {
        "OWN_01": pct(owner_count, model_count),
        "OWN_02": pct(steward_count, model_count),
        "DOC_01": pct(described_models, model_count),
        "DOC_02": pct(documented_columns, column_count),
        "PII_01": pct(len(tagged_pii_columns), len(detected_pii_columns)),
        "PII_02": float(len(unprotected_marts)),
    }


def collect_dbt_tests(run_results: dict) -> Optional[float]:
    results = run_results.get("results") or []
    test_results = [
        result for result in results
        if result.get("unique_id", "").startswith("test.")
    ]
    if not test_results:
        return None
    passing = sum(
        1 for result in test_results
        if result.get("status") in ("pass", "warn")
    )
    return pct(passing, len(test_results))


def collect_freshness(sources: dict) -> Optional[float]:
    nodes = sources.get("results") or []
    if not nodes:
        nodes = list((sources.get("nodes") or {}).values())
    if not nodes:
        return None
    freshness_nodes = [
        node for node in nodes
        if node.get("status") is not None or node.get("max_loaded_at") is not None
    ]
    if not freshness_nodes:
        return None
    passed = sum(1 for node in freshness_nodes if node.get("status") in ("pass", "success"))
    return pct(passed, len(freshness_nodes))


def collect_gx(gx_root: Optional[Path]) -> Optional[float]:
    if gx_root is None or not gx_root.exists():
        return None
    successes = 0
    total = 0
    for path in gx_root.rglob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        for result in data.get("results") or []:
            total += 1
            if result.get("success") is True:
                successes += 1
    if total == 0:
        return None
    return pct(successes, total)


class DataReader:
    def __init__(self, database: Optional[Path], dsn: Optional[str] = None):
        self.database = database
        self.dsn = dsn
        self._con = None

    def connect(self):
        if self.dsn:
            try:
                import psycopg2
            except ImportError as exc:
                raise RuntimeError("psycopg2 is required for --postgres-dsn") from exc
            return psycopg2.connect(self.dsn)
        if duckdb is None:
            raise RuntimeError("duckdb is required; install requirements-governance.txt")
        if not self.database or not self.database.exists():
            raise RuntimeError(f"Data database not found: {self.database}")
        self._con = duckdb.connect(str(self.database), read_only=True)
        return self._con

    def execute_scalar(self, sql: str) -> tuple:
        con = self._con or self.connect()
        cur = con.execute(sql)
        row = cur.fetchone()
        return tuple(row) if row is not None else ()


def collect_quality(reader: Optional[DataReader]) -> dict[str, Optional[float]]:
    if reader is None:
        return {
            "QUA_03": None,
            "QUA_04": None,
            "QUA_05": None,
        }

    primary_keys = {
        "stg_customers": "customer_id",
        "stg_products": "product_id",
        "stg_orders": "order_id",
        "stg_order_items": "order_item_id",
        "stg_payments": "payment_id",
        "stg_support_tickets": "ticket_id",
    }
    duplicate_rows = 0
    total_rows = 0
    for table, key in primary_keys.items():
        try:
            row = reader.execute_scalar(
                f'Select coalesce(sum(rows_per_key - 1), 0) '
                f'from (select count(*) as rows_per_key from staging."{table}" '
                f'where "{key}" is not null group by "{key}" having count(*) > 1)'
            )
            total = reader.execute_scalar(
                f'Select count(*) from staging."{table}"'
            )
            duplicate_rows += int(row[0]) if row else 0
            total_rows += int(total[0]) if total else 0
        except Exception:
            continue

    relationships = [
        ("stg_orders", "customer_id", "stg_customers", "customer_id"),
        ("stg_order_items", "order_id", "stg_orders", "order_id"),
        ("stg_order_items", "product_id", "stg_products", "product_id"),
        ("stg_payments", "order_id", "stg_orders", "order_id"),
        ("stg_support_tickets", "customer_id", "stg_customers", "customer_id"),
        ("stg_marketing_campaign_export", "customer_id", "stg_customers", "customer_id"),
    ]
    orphan_rows = 0
    child_rows = 0
    for child, child_key, parent, parent_key in relationships:
        try:
            row = reader.execute_scalar(
                f'Select count(*) from staging."{child}" c '
                f'where c."{child_key}" is not null and not exists '
                f'(select 1 from staging."{parent}" p '
                f'where p."{parent_key}" = c."{child_key}")'
            )
            den = reader.execute_scalar(
                f'Select count(*) from staging."{child}" '
                f'where "{child_key}" is not null'
            )
            orphan_rows += int(row[0]) if row else 0
            child_rows += int(den[0]) if den else 0
        except Exception:
            continue

    checks = [
        ('stg_customers', 'country', 'regexp_full_match(trim(country), \'^[A-Z]{2}$\')'),
        ('stg_customers', 'birth_date', 'try_cast(birth_date as date) is not null'),
        ('stg_customers', 'signup_date', 'try_cast(signup_date as date) is not null'),
        ('stg_orders', 'shipping_country', 'regexp_full_match(trim(shipping_country), \'^[A-Z]{2}$\')'),
        ('stg_orders', 'status', 'lower(status) in (\'pending\', \'paid\', \'shipped\', \'delivered\', \'cancelled\', \'canceled\', \'refunded\')'),
    ]
    standard_values = 0
    checked_values = 0
    for table, column, condition in checks:
        try:
            row = reader.execute_scalar(
                f'Select sum(case when {condition} then 1 else 0 end), count(*) '
                f'from staging."{table}" where "{column}" is not null'
            )
            if row:
                standard_values += int(row[0] or 0)
                checked_values += int(row[1] or 0)
        except Exception:
            continue

    return {
        "QUA_03": pct(duplicate_rows, total_rows) if total_rows else None,
        "QUA_04": pct(orphan_rows, child_rows) if child_rows else None,
        "QUA_05": pct(standard_values, checked_values) if checked_values else None,
    }


EMAIL_RE = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?){2,4}\d")
PII_NAME_RE = re.compile(r"(?i)\b(birth(?:day|_date)?|phone|email|address|postal|first_name|last_name)\b")


def collect_pii_text(reader: Optional[DataReader]) -> Optional[float]:
    if reader is None:
        return None
    con = reader._con
    if con is None:
        con = reader.connect()
    try:
        records = con.execute(
            'select coalesce(message, \'\') || \' \' || coalesce(agent_notes, \'\') '
            'from staging."stg_support_tickets"'
        ).fetchall()
    except Exception:
        return None
    if not records:
        return None
    pii_records = sum(
        1 for (text,) in records
        if EMAIL_RE.search(text or "") or PHONE_RE.search(text or "")
    )
    return pct(pii_records, len(records))


def collect_fre2(governance_db: Path) -> float:
    if duckdb is None or not governance_db.exists():
        return 0.0
    con = duckdb.connect(str(governance_db), read_only=True)
    try:
        row = con.execute(
            f"select max(collected_at) from "
            f"{'governance.governance.kpi_metrics' if governance_db.stem.lower() == 'governance' else 'governance.kpi_metrics'}"
        ).fetchone()
    finally:
        con.close()
    if not row or not row[0]:
        return 0.0
    latest = row[0]
    if not isinstance(latest, datetime):
        latest = datetime.fromisoformat(str(latest))
    return max(0.0, (datetime.now(timezone.utc).replace(tzinfo=None) - latest).total_seconds() / 3600)


def collect_all(args) -> dict[str, tuple[Optional[float], Optional[float], Optional[float], dict]]:
    manifest = read_json(args.manifest)
    catalog = read_json(args.catalog)
    run_results = read_json(args.run_results)
    sources = read_json(args.sources)

    values: dict[str, tuple[Optional[float], Optional[float], Optional[float], dict]] = {}

    metadata = collect_metadata(manifest, catalog)
    for kpi_id in ("OWN_01", "OWN_02", "DOC_01", "DOC_02", "PII_02"):
        value = metadata.get(kpi_id)
        values[kpi_id] = (None, None, value, {})

    # PII_01 is reported as classification coverage, not free-text scan.
    values["PII_01"] = (None, None, metadata.get("PII_01"), {})
    values["QUA_01"] = (None, None, collect_dbt_tests(run_results), {})
    values["QUA_02"] = (None, None, collect_gx(args.gx_results), {})
    values["FRE_01"] = (None, None, collect_freshness(sources), {})
    values["FRE_02"] = (None, None, collect_fre2(args.db), {})

    reader = None
    if args.postgres_dsn:
        reader = DataReader(None, args.postgres_dsn)
    elif args.data_db and args.data_db.exists():
        reader = DataReader(args.data_db)

    quality = collect_quality(reader)
    for kpi_id, value in quality.items():
        values[kpi_id] = (None, None, value, {})
    values["PII_03"] = (None, None, collect_pii_text(reader), {})

    return values


def collect_model_drilldowns(manifest: dict, run_results: dict) -> list[tuple[str, str, Optional[float]]]:
    rows: list[tuple[str, str, Optional[float]]] = []
    for node_id, node in model_nodes(manifest).items():
        model = str(node.get("name") or "")
        if not model:
            continue
        meta = node.get("meta") or {}
        rows.append(("OWN_01", model, 100.0 if str(meta.get("owner") or "").strip() else 0.0))
        rows.append(("OWN_02", model, 100.0 if str(meta.get("steward") or "").strip() else 0.0))
        rows.append(("DOC_01", model, 100.0 if str(node.get("description") or "").strip() else 0.0))
        columns = node.get("columns") or {}
        if columns:
            documented = sum(1 for column in columns.values() if str(column.get("description") or "").strip())
            rows.append(("DOC_02", model, pct(documented, len(columns))))
        detected = []
        tagged = 0
        for column_name, column in columns.items():
            is_detected = PII_NAME_RE.search(column_name) is not None or (column.get("meta") or {}).get("pii") is True
            if is_detected:
                detected.append(column_name)
                if (column.get("meta") or {}).get("pii") is True:
                    tagged += 1
        if detected:
            rows.append(("PII_01", model, pct(tagged, len(detected))))
        is_mart = "mart" in str(node.get("path") or "").lower() or "marts" in str(node.get("schema") or "").lower()
        if is_mart:
            unprotected = sum(
                1 for column in columns.values()
                if (column.get("meta") or {}).get("pii") is True
                and not (column.get("meta") or {}).get("masking")
            )
            rows.append(("PII_02", model, float(unprotected)))

    test_results = [
        result for result in (run_results.get("results") or [])
        if result.get("unique_id", "").startswith("test.")
    ]
    for result in test_results:
        test_name = result.get("unique_id", "test")
        status = result.get("status")
        value = 100.0 if status in ("pass", "warn") else 0.0
        attached = result.get("test_metadata") or {}
        node = attached.get("attached_node") or ""
        scope = node.split(".")[-1] if node else test_name
        rows.append(("QUA_01", scope, value))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=ROOT / "governance.duckdb")
    ap.add_argument("--data-db", type=Path, default=REPO / "dbt" / "shopfast.duckdb")
    ap.add_argument("--postgres-dsn")
    ap.add_argument("--manifest", type=Path, default=REPO / "dbt" / "target" / "manifest.json")
    ap.add_argument("--catalog", type=Path, default=REPO / "dbt" / "target" / "catalog.json")
    ap.add_argument("--run-results", type=Path, default=REPO / "dbt" / "target" / "run_results.json")
    ap.add_argument("--sources", type=Path, default=REPO / "dbt" / "target" / "sources.json")
    ap.add_argument("--gx-results", type=Path, default=REPO / "great_expectations" / "uncommitted" / "validations")
    ap.add_argument("--metric-date", type=date.fromisoformat)
    ap.add_argument("--run-id")
    args = ap.parse_args()

    if args.metric_date is None:
        args.metric_date = date.today()
    if args.run_id is None:
        args.run_id = f"custodian-{args.metric_date.isoformat()}-{uuid.uuid4().hex[:8]}"

    class LoadArgs:
        db = str(args.db)

    if cmd_load(LoadArgs()) != 0:
        return 1

    values = collect_all(args)
    collected_at = datetime.now(timezone.utc).replace(tzinfo=None)

    manifest = read_json(args.manifest)
    run_results = read_json(args.run_results)
    con = duckdb.connect(str(args.db))
    metrics_table = (
        "governance.governance.kpi_metrics"
        if args.db.stem.lower() == "governance"
        else "governance.kpi_metrics"
    )
    con.execute(f"DELETE FROM {metrics_table} WHERE metric_date = ?", [args.metric_date])

    kpis = load_registry()
    inserted = 0
    rows = []
    for kpi_id in kpis:
        numerator, denominator, value, _ = values.get(kpi_id, (None, None, None, {}))
        kpi = kpis[kpi_id]
        if kpi.unit == "pct" and value is not None and denominator is None:
            # Percentages collected from a helper may not expose their audit counts.
            # Keep the value and leave numerator/denominator NULL unless explicitly known.
            numerator = denominator = None
        rows.append((
            args.metric_date, args.run_id, kpi_id, "global", "__global__",
            numerator, denominator, value, collected_at,
        ))
        inserted += 1

    for kpi_id, model, value in collect_model_drilldowns(manifest, run_results):
        rows.append((
            args.metric_date, args.run_id, kpi_id, "model", model,
            None, None, value, collected_at,
        ))
        inserted += 1

    con.executemany(
        f"INSERT OR REPLACE INTO {metrics_table} VALUES (?,?,?,?,?,?,?,?,?)",
        rows,
    )
    n = con.execute(
        f"SELECT count(*) FROM {metrics_table} WHERE metric_date = ?",
        [args.metric_date],
    ).fetchone()[0]
    con.close()
    print(f"Collected {inserted} metric rows ({n} rows for {args.metric_date}) into {args.db}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
