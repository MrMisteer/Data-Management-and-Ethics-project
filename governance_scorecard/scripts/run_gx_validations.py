"""Run ShopFast Great Expectations checks against dbt staging models."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent

PRIMARY_KEYS = {
    "stg_customers": "customer_id",
    "stg_products": "product_id",
    "stg_orders": "order_id",
    "stg_order_items": "order_item_id",
    "stg_payments": "payment_id",
    "stg_support_tickets": "ticket_id",
}
RELATIONSHIPS = {
    ("stg_orders", "customer_id"): ("stg_customers", "customer_id"),
    ("stg_order_items", "order_id"): ("stg_orders", "order_id"),
    ("stg_order_items", "product_id"): ("stg_products", "product_id"),
    ("stg_payments", "order_id"): ("stg_orders", "order_id"),
    ("stg_support_tickets", "customer_id"): ("stg_customers", "customer_id"),
    ("stg_marketing_campaign_export", "customer_id"): ("stg_customers", "customer_id"),
}
COUNTRY_COLUMNS = {
    ("stg_customers", "country"),
    ("stg_orders", "shipping_country"),
}
DATE_COLUMNS = {
    ("stg_customers", "birth_date"),
    ("stg_customers", "signup_date"),
}
ORDER_STATUSES = {
    "pending", "paid", "shipped", "delivered", "cancelled", "canceled",
    "returned", "refunded",
}


def build_expectations(gx, table: str, frame, parent_values: dict):
    expectations = []
    primary_key = PRIMARY_KEYS.get(table)
    if primary_key:
        expectations.extend([
            (primary_key, gx.expectations.ExpectColumnValuesToBeUnique(column=primary_key)),
            (primary_key, gx.expectations.ExpectColumnValuesToNotBeNull(column=primary_key)),
        ])

    for (child_table, child_column), (parent_table, parent_column) in RELATIONSHIPS.items():
        if child_table == table:
            expectations.append((
                child_column,
                gx.expectations.ExpectColumnValuesToBeInSet(
                    column=child_column,
                    value_set=parent_values[parent_table][parent_column],
                ),
            ))

    for column in frame.columns:
        if (table, column) in COUNTRY_COLUMNS:
            expectations.append((
                column,
                gx.expectations.ExpectColumnValuesToMatchRegex(
                    column=column, regex=r"^[A-Z]{2}$",
                ),
            ))
        elif (table, column) in DATE_COLUMNS:
            expectations.append((
                column,
                gx.expectations.ExpectColumnValuesToMatchRegex(
                    column=column, regex=r"^\d{4}-\d{2}-\d{2}$",
                ),
            ))
        elif table == "stg_orders" and column == "status":
            expectations.append((
                column,
                gx.expectations.ExpectColumnValuesToBeInSet(
                    column=column, value_set=sorted(ORDER_STATUSES),
                ),
            ))
    return expectations


def _iso_date(value):
    if value is None or (not isinstance(value, str) and value != value):
        return None
    if hasattr(value, "to_pydatetime"):
        value = value.to_pydatetime()
    if hasattr(value, "date") and not hasattr(value, "year"):
        value = value.date()
    if hasattr(value, "isoformat"):
        return value.isoformat()[:10]
    return str(value)


def run_validations(data_db: Path, output_dir: Path) -> bool:
    try:
        import duckdb
        import great_expectations as gx
    except ImportError as exc:
        raise RuntimeError(
            "duckdb and great-expectations are required; install project requirements.txt"
        ) from exc

    con = duckdb.connect(str(data_db), read_only=True)
    try:
        tables = [
            row[0] for row in con.execute(
                "select table_name from information_schema.tables "
                "where table_schema = 'staging' and table_type = 'VIEW' "
                "order by table_name"
            ).fetchall()
        ]
        frames = {
            table: con.execute(f'SELECT * FROM staging."{table}"').fetchdf()
            for table in tables
        }
    finally:
        con.close()

    missing = (set(PRIMARY_KEYS) | {table for table, _ in RELATIONSHIPS}) - set(frames)
    missing |= {parent for parent, _ in RELATIONSHIPS.values()} - set(frames)
    if missing:
        raise RuntimeError(f"Missing dbt staging models: {', '.join(sorted(missing))}")

    parent_values = {
        table: {column: frames[table][column].dropna().tolist() for column in frames[table].columns}
        for table in frames
    }
    context = gx.get_context(mode="ephemeral")
    data_source = context.data_sources.add_pandas(name="shopfast_staging")
    results = []

    for table, frame in sorted(frames.items()):
        frame = frame.copy()
        for table_name, column in DATE_COLUMNS:
            if table_name == table and column in frame:
                frame[column] = frame[column].map(_iso_date)

        expectations = build_expectations(gx, table, frame, parent_values)
        if not expectations:
            continue
        asset = data_source.add_dataframe_asset(name=table)
        batch = asset.add_batch_definition_whole_dataframe(name=f"{table}_batch")
        suite = gx.ExpectationSuite(name=f"{table}_quality")
        for _, expectation in expectations:
            suite.add_expectation(expectation)
        suite = context.suites.add(suite)
        definition = gx.ValidationDefinition(
            data=batch, suite=suite, name=f"{table}_validation",
        )
        definition = context.validation_definitions.add(definition)
        validation = definition.run(batch_parameters={"dataframe": frame})
        for (column, expectation), result in zip(expectations, validation.results):
            results.append({
                "table": table,
                "column": column,
                "success": bool(result.success),
                "expectation_type": type(expectation).__name__,
            })

    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output_path = output_dir / f"shopfast-{timestamp}.json"
    output_path.write_text(
        json.dumps({
            "run_time": datetime.now(timezone.utc).isoformat(),
            "success": all(result["success"] for result in results),
            "results": results,
        }, indent=2),
        encoding="utf-8",
    )
    print(f"Saved {len(results)} GX expectation results to {output_path}")
    return all(result["success"] for result in results)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-db", type=Path, default=REPO / "dbt" / "shopfast.duckdb")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPO / "great_expectations" / "uncommitted" / "validations",
    )
    args = parser.parse_args(argv)
    return 0 if run_validations(args.data_db, args.output_dir) else 1


if __name__ == "__main__":
    sys.exit(main())
