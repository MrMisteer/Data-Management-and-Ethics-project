import json
import re
import os

import pytest

from scripts import collect_metrics as cm


def test_pct_handles_zero_values_and_missing_or_zero_denominators():
    assert cm.pct(0, 10) == 0
    assert cm.pct(3, 4) == 75
    assert cm.pct(1, 0) is None
    assert cm.pct(1, None) is None
    assert cm.pct(None, 1) is None


def test_dbt_pass_rate_only_counts_tests_and_treats_warn_as_success():
    results = {
        "results": [
            {"unique_id": "test.shopfast.unique_orders", "status": "pass"},
            {"unique_id": "test.shopfast.not_null_orders", "status": "warn"},
            {"unique_id": "test.shopfast.relationships_orders", "status": "fail"},
            {"unique_id": "test.shopfast.accepted_values", "status": "error"},
            {"unique_id": "model.shopfast.stg_orders", "status": "fail"},
        ]
    }

    assert cm.collect_dbt_tests(results) == 50
    assert cm.collect_dbt_tests({"results": []}) is None


def test_quality_metric_units_match_registry_percentages():
    registry = cm.load_registry()

    assert registry["QUA_01"].unit == "pct"
    assert registry["QUA_02"].unit == "pct"
    assert all(registry[kpi_id].unit == "pct" for kpi_id in ("QUA_03", "QUA_04", "QUA_05"))
    assert registry["PII_02"].unit == "count"
    assert registry["PII_03"].unit == "pct"
    assert registry["FRE_02"].unit == "hours"


def test_duplicate_orphan_and_format_rates_are_percentages_with_drilldowns():
    class Reader:
        rows = {
            "stg_customers": 10, "stg_products": 10, "stg_orders": 10,
            "stg_order_items": 10, "stg_payments": 10, "stg_support_tickets": 10,
        }
        duplicates = {"stg_customers": 3, "stg_orders": 2}
        relationships = [
            ("stg_orders", "customer_id", "stg_customers", "customer_id"),
            ("stg_order_items", "order_id", "stg_orders", "order_id"),
            ("stg_order_items", "product_id", "stg_products", "product_id"),
            ("stg_payments", "order_id", "stg_orders", "order_id"),
            ("stg_support_tickets", "customer_id", "stg_customers", "customer_id"),
            ("stg_marketing_campaign_export", "customer_id", "stg_customers", "customer_id"),
        ]
        orphans = {relationships[0]: 1}
        formats = {
            ("stg_customers", "country"): (8, 10),
            ("stg_customers", "birth_date"): (9, 10),
            ("stg_customers", "signup_date"): (10, 10),
            ("stg_orders", "shipping_country"): (5, 10),
            ("stg_orders", "status"): (8, 10),
        }

        def execute_scalar(self, sql):
            duplicate_table = re.search(r'from staging\."([^"]+)"', sql, re.I)
            if "sum(rows_per_key)" in sql:
                return (self.duplicates.get(duplicate_table.group(1), 0),)
            if "not exists" in sql:
                relation = re.search(
                    r'from staging\."([^"]+)" c.*?c\."([^"]+)"[^)]*'
                    r'from staging\."([^"]+)" p.*?p\."([^"]+)"',
                    sql,
                    re.I,
                )
                key = tuple(relation.groups())
                return (self.orphans.get(key, 0),)
            if "regexp_full_match" in sql or "try_cast" in sql or "lower(status)" in sql:
                table = re.search(r'from staging\."([^"]+)"', sql, re.I).group(1)
                column = re.search(r'where "([^"]+)" is not null', sql, re.I).group(1)
                return self.formats[(table, column)]
            table = duplicate_table.group(1)
            if table == "stg_marketing_campaign_export":
                return (10,)
            return (self.rows[table],)

    values, drilldowns = cm.collect_quality_details(Reader())

    assert values["QUA_03"] == pytest.approx(100 * 5 / 60)
    assert values["QUA_04"] == pytest.approx(100 / 60)
    assert values["QUA_05"] == 80
    assert ("QUA_03", "stg_customers", 30) in drilldowns
    assert any(scope == "stg_orders.customer_id -> stg_customers.customer_id"
               for _, scope, _ in drilldowns)
    assert ("QUA_05", "stg_customers.country", 80) in drilldowns


def test_metadata_detects_unclassified_and_unprotected_pii():
    manifest = {
        "nodes": {
            "model.shopfast.customers": {
                "unique_id": "model.shopfast.customers",
                "resource_type": "model",
                "name": "stg_customers",
                "columns": {
                    "email": {"meta": {"pii": True, "pii_category": "contact"}},
                    "phone": {"meta": {"pii": True}},
                },
            },
            "model.shopfast.mart_customers": {
                "unique_id": "model.shopfast.mart_customers",
                "resource_type": "model",
                "name": "mart_customers",
                "path": "models/marts/mart_customers.sql",
                "columns": {
                    "email": {"meta": {"pii": True, "pii_category": "contact"}},
                    "phone": {"meta": {"pii": True}},
                    "masked_email": {
                        "meta": {"pii": True, "pii_category": "contact", "masking": "hash"}
                    },
                },
            },
        }
    }

    metrics = cm.collect_metadata(manifest, {})
    drilldowns = cm.collect_model_drilldowns(manifest, {})

    assert metrics["PII_01"] == pytest.approx(60)
    assert metrics["PII_02"] == 2
    assert ("PII_01", "mart_customers.phone", 0) in drilldowns
    assert ("PII_02", "mart_customers.phone", 1.0) in drilldowns
    assert ("PII_02", "mart_customers.masked_email", 1.0) not in drilldowns


def test_failing_dbt_tests_have_model_drilldowns():
    rows = cm.collect_model_drilldowns({}, {
        "results": [{
            "unique_id": "test.shopfast.not_null_customers_email",
            "status": "fail",
            "test_metadata": {"attached_node": "model.shopfast.stg_customers"},
        }]
    })

    assert ("QUA_01", "stg_customers", 0.0) in rows


def test_gx_uses_latest_validation_and_provides_table_column_drilldown(tmp_path):
    old = tmp_path / "old.json"
    latest = tmp_path / "latest.json"
    old.write_text(json.dumps({"results": [{"success": True}]}), encoding="utf-8")
    latest.write_text(json.dumps({
        "results": [
            {"success": True, "table": "stg_orders", "column": "status"},
            {"success": False, "table": "stg_orders", "column": "status"},
            {"success": True, "table": "stg_customers", "column": "country"},
        ]
    }), encoding="utf-8")
    os.utime(old, (1, 1))
    os.utime(latest, (2, 2))

    value, drilldowns = cm.collect_gx_details(tmp_path)

    assert value == pytest.approx(200 / 3)
    assert drilldowns == [
        ("stg_customers.country", 100),
        ("stg_orders.status", 50),
    ]


def test_pii_scan_checks_names_contact_details_and_dates_by_column():
    class Analyzer:
        def __init__(self):
            self.entities_seen = []

        def analyze(self, *, text, language, entities):
            self.entities_seen.append((text, language, entities))
            if "Alice" in text:
                return [object()]
            if "@" in text:
                return [object(), object()]
            if "born" in text:
                return [object()]
            return []

    class Connection:
        def execute(self, _sql):
            return self

        def fetchall(self):
            return [
                ("Alice called me", "No issue"),
                ("No PII", "Customer born 1980-01-02"),
            ]

    class Reader:
        _con = Connection()

    analyzer = Analyzer()
    value, drilldowns = cm.collect_pii_text_details(Reader(), analyzer)

    assert value == 50
    assert drilldowns == [
        ("stg_support_tickets.message", 1.0),
        ("stg_support_tickets.agent_notes", 1.0),
    ]
    assert all(call[1] == "en" for call in analyzer.entities_seen)
    assert all(set(call[2]) == {"PERSON", "PHONE_NUMBER", "EMAIL_ADDRESS", "DATE_TIME"}
               for call in analyzer.entities_seen)


def test_placeholder_owners_do_not_count_as_assigned():
    assert cm.is_assigned("alice@shopfast.com")
    assert not cm.is_assigned("TBD - Owner & Lead")
    assert not cm.is_assigned("tbd")
    assert not cm.is_assigned("  ")
    assert not cm.is_assigned(None)


def test_owner_and_steward_kpis_ignore_placeholders():
    manifest = {"nodes": {
        "model.p.a": {"unique_id": "model.p.a", "resource_type": "model", "name": "a", "description": "x",
                      "meta": {"owner": "alice", "steward": "TBD - Steward"}, "columns": {}},
        "model.p.b": {"unique_id": "model.p.b", "resource_type": "model", "name": "b", "description": "x",
                      "meta": {"owner": "TBD - Owner & Lead", "steward": "bob"}, "columns": {}},
    }}
    out = cm.collect_metadata(manifest, {})
    assert out["OWN_01"] == 50.0 and out["OWN_02"] == 50.0
