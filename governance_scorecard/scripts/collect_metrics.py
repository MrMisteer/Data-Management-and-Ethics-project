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
from governance.db import connect  # noqa: E402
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


def is_analytics_model(node: dict) -> bool:
    path = str(node.get("path") or "").lower()
    schema = str(node.get("schema") or "").lower()
    return any(part in path or part in schema for part in ("mart", "analytics"))


def is_assigned(value) -> bool:
    """True for a real name / contact. Empty values and placeholders ("TBD", "TBD - Steward") do not count."""
    text = str(value or "").strip()
    return bool(text) and not text.upper().startswith("TBD")


def has_pii_classification(meta: dict) -> bool:
    return meta.get("pii") is True and bool(str(meta.get("pii_category") or "").strip())


def collect_metadata(manifest: dict, catalog: dict) -> dict[str, Optional[float]]:
    nodes = model_nodes(manifest)
    model_count = len(nodes)

    owner_count = sum(
        1 for node in nodes.values()
        if is_assigned((node.get("meta") or {}).get("owner"))
    )
    steward_count = sum(
        1 for node in nodes.values()
        if is_assigned((node.get("meta") or {}).get("steward"))
    )
    described_models = sum(
        1 for node in nodes.values()
        if str(node.get("description") or "").strip()
    )

    documented_columns = 0
    column_count = 0
    detected_pii_columns: set[str] = set()
    tagged_pii_columns: set[str] = set()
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
                if has_pii_classification(meta):
                    tagged_pii_columns.add(f"{node.get('name')}.{column_name}")
                if is_analytics_model(node):
                    node_name = str(node.get("name") or "")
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
    value, _ = collect_gx_details(gx_root)
    return value


def collect_gx_details(
    gx_root: Optional[Path],
) -> tuple[Optional[float], list[tuple[str, Optional[float]]]]:
    if gx_root is None or not gx_root.exists():
        return None, []
    validation_files = []
    for path in gx_root.rglob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data.get("results"), list) and data["results"]:
            validation_files.append((path, data))
    if not validation_files:
        return None, []

    _, latest = max(validation_files, key=lambda item: item[0].stat().st_mtime)
    results = latest["results"]
    successes = sum(1 for result in results if result.get("success") is True)
    grouped: dict[str, list[bool]] = {}
    for result in results:
        table = str(result.get("table") or "unknown")
        column = str(result.get("column") or "unknown")
        grouped.setdefault(f"{table}.{column}", []).append(result.get("success") is True)
    drilldowns = [
        (scope, pct(sum(outcomes), len(outcomes)))
        for scope, outcomes in sorted(grouped.items())
    ]
    return pct(successes, len(results)), drilldowns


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


def collect_quality_details(
    reader: Optional[DataReader],
) -> tuple[dict[str, Optional[float]], list[tuple[str, str, Optional[float]]]]:
    if reader is None:
        return ({
            "QUA_03": None,
            "QUA_04": None,
            "QUA_05": None,
        }, [])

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
    drilldowns: list[tuple[str, str, Optional[float]]] = []
    for table, key in primary_keys.items():
        duplicate = reader.execute_scalar(
            f'Select coalesce(sum(rows_per_key), 0) '
            f'from (select count(*) as rows_per_key from staging."{table}" '
            f'where "{key}" is not null group by "{key}" having count(*) > 1)'
        )
        total = reader.execute_scalar(f'Select count(*) from staging."{table}"')
        duplicate_count = int(duplicate[0]) if duplicate and duplicate[0] else 0
        table_rows = int(total[0]) if total and total[0] else 0
        duplicate_rows += duplicate_count
        total_rows += table_rows
        drilldowns.append(("QUA_03", table, pct(duplicate_count, table_rows)))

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
        orphan_count = int(row[0]) if row and row[0] else 0
        relationship_rows = int(den[0]) if den and den[0] else 0
        orphan_rows += orphan_count
        child_rows += relationship_rows
        drilldowns.append((
            "QUA_04",
            f"{child}.{child_key} -> {parent}.{parent_key}",
            pct(orphan_count, relationship_rows),
        ))

    checks = [
        ('stg_customers', 'country', 'regexp_full_match(trim(country), \'^[A-Z]{2}$\')'),
        ('stg_customers', 'birth_date', 'try_cast(birth_date as date) is not null'),
        ('stg_customers', 'signup_date', 'try_cast(signup_date as date) is not null'),
        ('stg_orders', 'shipping_country', 'regexp_full_match(trim(shipping_country), \'^[A-Z]{2}$\')'),
        ('stg_orders', 'status', 'lower(status) in (\'pending\', \'paid\', \'shipped\', \'delivered\', \'cancelled\', \'canceled\', \'returned\', \'refunded\')'),
    ]
    standard_values = 0
    checked_values = 0
    for table, column, condition in checks:
        row = reader.execute_scalar(
            f'Select sum(case when {condition} then 1 else 0 end), count(*) '
            f'from staging."{table}" where "{column}" is not null'
        )
        valid_count = int(row[0] or 0) if row else 0
        checked_count = int(row[1] or 0) if row else 0
        standard_values += valid_count
        checked_values += checked_count
        drilldowns.append(("QUA_05", f"{table}.{column}", pct(valid_count, checked_count)))

    return ({
        "QUA_03": pct(duplicate_rows, total_rows) if total_rows else None,
        "QUA_04": pct(orphan_rows, child_rows) if child_rows else None,
        "QUA_05": pct(standard_values, checked_values) if checked_values else None,
    }, drilldowns)


def collect_quality(reader: Optional[DataReader]) -> dict[str, Optional[float]]:
    values, _ = collect_quality_details(reader)
    return values


PII_NAME_RE = re.compile(r"(?i)\b(birth(?:day|_date)?|phone|email|address|postal|first_name|last_name)\b")


def create_pii_analyzer():
    try:
        from presidio_analyzer import AnalyzerEngine
        from presidio_analyzer.nlp_engine import NlpEngineProvider
    except ImportError as exc:
        raise RuntimeError(
            "presidio-analyzer is required to scan free-text PII; install requirements.txt"
        ) from exc
    provider = NlpEngineProvider(nlp_configuration={
        "nlp_engine_name": "spacy",
        "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
    })
    return AnalyzerEngine(
        nlp_engine=provider.create_engine(),
        supported_languages=["en"],
    )


def collect_pii_text_details(
    reader: Optional[DataReader], analyzer=None,
) -> tuple[Optional[float], list[tuple[str, Optional[float]]]]:
    if reader is None:
        return None, []
    con = reader._con
    if con is None:
        con = reader.connect()
    records = con.execute(
        'select coalesce(message, \'\'), coalesce(agent_notes, \'\') '
        'from staging."stg_support_tickets"'
    ).fetchall()
    if not records:
        return None, []
    if analyzer is None:
        analyzer = create_pii_analyzer()
    fields = {"message": [], "agent_notes": []}
    entity_counts = {"message": 0, "agent_notes": 0}
    for message, notes in records:
        message_entities = analyzer.analyze(
            text=message or "", language="en",
            entities=["PERSON", "PHONE_NUMBER", "EMAIL_ADDRESS", "DATE_TIME"],
        )
        notes_entities = analyzer.analyze(
            text=notes or "", language="en",
            entities=["PERSON", "PHONE_NUMBER", "EMAIL_ADDRESS", "DATE_TIME"],
        )
        fields["message"].append(bool(message_entities))
        fields["agent_notes"].append(bool(notes_entities))
        entity_counts["message"] += len(message_entities)
        entity_counts["agent_notes"] += len(notes_entities)
    total_fields = sum(len(values) for values in fields.values())
    pii_fields = sum(sum(values) for values in fields.values())
    drilldowns = [
        ("stg_support_tickets." + column, float(count))
        for column, count in entity_counts.items()
    ]
    return pct(pii_fields, total_fields), drilldowns


def collect_pii_text(reader: Optional[DataReader], analyzer=None) -> Optional[float]:
    value, _ = collect_pii_text_details(reader, analyzer)
    return value


def collect_fre2(governance_db: Path) -> float:
    if duckdb is None or not governance_db.exists():
        return 0.0
    con = connect(governance_db, read_only=True)
    try:
        row = con.execute("select max(collected_at) from governance.kpi_metrics").fetchone()
    except duckdb.Error:   # file exists but tables not created yet
        return 0.0
    finally:
        con.close()
    if not row or not row[0]:
        return 0.0
    latest = row[0]
    if not isinstance(latest, datetime):
        latest = datetime.fromisoformat(str(latest))
    return max(0.0, (datetime.now(timezone.utc).replace(tzinfo=None) - latest).total_seconds() / 3600)


def collect_all_details(
    args,
) -> tuple[
    dict[str, tuple[Optional[float], Optional[float], Optional[float], dict]],
    list[tuple[str, str, Optional[float]]],
]:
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
    gx_value, gx_drilldowns = collect_gx_details(args.gx_results)
    values["QUA_02"] = (None, None, gx_value, {})
    values["FRE_01"] = (None, None, collect_freshness(sources), {})
    values["FRE_02"] = (None, None, collect_fre2(args.db), {})

    reader = None
    if args.postgres_dsn:
        reader = DataReader(None, args.postgres_dsn)
    elif args.data_db and args.data_db.exists():
        reader = DataReader(args.data_db)

    quality, quality_drilldowns = collect_quality_details(reader)
    for kpi_id, value in quality.items():
        values[kpi_id] = (None, None, value, {})
    pii_value, pii_drilldowns = collect_pii_text_details(reader)
    values["PII_03"] = (None, None, pii_value, {})

    drilldowns = [
        ("QUA_02", scope, value) for scope, value in gx_drilldowns
    ]
    drilldowns.extend(
        (kpi_id, scope, value)
        for kpi_id, scope, value in quality_drilldowns
    )
    drilldowns.extend(
        ("PII_03", scope, value) for scope, value in pii_drilldowns
    )
    return values, drilldowns


def collect_all(args) -> dict[str, tuple[Optional[float], Optional[float], Optional[float], dict]]:
    values, _ = collect_all_details(args)
    return values


def collect_model_drilldowns(manifest: dict, run_results: dict) -> list[tuple[str, str, Optional[float]]]:
    rows: list[tuple[str, str, Optional[float]]] = []
    for node_id, node in model_nodes(manifest).items():
        model = str(node.get("name") or "")
        if not model:
            continue
        meta = node.get("meta") or {}
        rows.append(("OWN_01", model, 100.0 if is_assigned(meta.get("owner")) else 0.0))
        rows.append(("OWN_02", model, 100.0 if is_assigned(meta.get("steward")) else 0.0))
        rows.append(("DOC_01", model, 100.0 if str(node.get("description") or "").strip() else 0.0))
        columns = node.get("columns") or {}
        if columns:
            documented = sum(1 for column in columns.values() if str(column.get("description") or "").strip())
            rows.append(("DOC_02", model, pct(documented, len(columns))))
        detected = []
        tagged = 0
        is_mart = is_analytics_model(node)
        for column_name, column in columns.items():
            column_meta = column.get("meta") or {}
            is_detected = PII_NAME_RE.search(column_name) is not None or column_meta.get("pii") is True
            if is_detected:
                detected.append(column_name)
                is_tagged = has_pii_classification(column_meta)
                if is_tagged:
                    tagged += 1
                rows.append(("PII_01", f"{model}.{column_name}", 100.0 if is_tagged else 0.0))
                if is_analytics_model(node) and not column_meta.get("masking"):
                    rows.append(("PII_02", f"{model}.{column_name}", 1.0))
        if detected:
            rows.append(("PII_01", model, pct(tagged, len(detected))))
        if is_mart:
            unprotected = sum(
                1 for column_name, column in columns.items()
                if (
                    (column.get("meta") or {}).get("pii") is True
                    or PII_NAME_RE.search(column_name) is not None
                )
                and not (column.get("meta") or {}).get("masking")
            )
            rows.append(("PII_02", model, float(unprotected)))

    # QUA_01 drill-down: ONE row per model = pass rate of the tests attached to that model.
    # (One row per test would collide on the primary key (date, kpi, scope) and lose rows.)
    manifest_nodes = manifest.get("nodes") or {}
    per_model: dict[str, list[bool]] = {}
    for result in (run_results.get("results") or []):
        test_id = result.get("unique_id", "")
        if not test_id.startswith("test."):
            continue
        attached = (result.get("test_metadata") or {}).get("attached_node") \
            or (manifest_nodes.get(test_id) or {}).get("attached_node") or ""
        scope = attached.split(".")[-1] if attached else test_id
        per_model.setdefault(scope, []).append(result.get("status") in ("pass", "warn"))
    for scope, outcomes in sorted(per_model.items()):
        rows.append(("QUA_01", scope, pct(sum(outcomes), len(outcomes))))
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

    values, scoped_drilldowns = collect_all_details(args)
    collected_at = datetime.now(timezone.utc).replace(tzinfo=None)

    manifest = read_json(args.manifest)
    run_results = read_json(args.run_results)
    con = connect(args.db)
    metrics_table = "governance.kpi_metrics"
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

    drilldowns = collect_model_drilldowns(manifest, run_results)
    drilldowns.extend(scoped_drilldowns)
    for kpi_id, model, value in drilldowns:
        scope_type = "column" if "." in model or " -> " in model else "model"
        rows.append((
            args.metric_date, args.run_id, kpi_id, scope_type, model,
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
