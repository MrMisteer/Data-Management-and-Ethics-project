# Governance Scorecard - Owner & Lead deliverable

Answers the CDO question *"Are we getting better at governance?"* for ShopFast.

```
governance_scorecard/
├── governance/
│   ├── kpi_definitions.yml   # SINGLE SOURCE OF TRUTH: 14 KPIs (definition, formula, target, owner, who acts when red)
│   ├── kpi_registry.py       # load + validate + status(green/amber/red) + trend + escalation rules
│   ├── cli.py                # validate | catalog | load | collect
│   ├── db.py                 # DuckDB connection helper (fixes catalog/schema name collision)
│   └── dashboard_logic.py    # status/trend/verdict/drill-down logic of the dashboard (unit-tested)
├── dashboard/app.py          # Streamlit dashboard
├── sql/metrics_contract.sql  # contract of governance.dim_kpi, governance.kpi_metrics, v_kpi_status
├── scripts/run_pipeline.py        # daily pipeline in the right order: dbt -> GX -> collector
├── scripts/collect_metrics.py     # Custodian collector (writes governance.kpi_metrics)
├── scripts/seed_demo_metrics.py   # DEMO data (60 days), use a separate DB: --db governance_demo.duckdb
├── tests/test_kpi_registry.py     # 37 unit tests
└── docs/
    ├── kpi_catalog.md        # generated KPI catalog (show this to the CDO)
    ├── raci_escalation.md    # roles, RACI, who acts when red
    ├── baseline_and_targets.md  # first real measurement + target review + known limits
    ├── demo_script.md        # 5-minute demo script
    └── project_plan.md       # step-by-step plan for the whole team (FR)
```

## Quick start
```bash
pip install -r requirements-governance.txt
python -m governance.cli validate                 # check the registry
python -m governance.cli catalog                  # regenerate docs/kpi_catalog.md
python -m governance.cli load                     # create governance.duckdb tables + load dim_kpi
python scripts/run_gx_validations.py              # run staging expectations
python -m governance.cli collect --data-db ../dbt/shopfast.duckdb
                                                  # collect daily dbt/quality metrics
python scripts/run_pipeline.py                    # dbt run/docs/test + GX + collector, in the right order
streamlit run dashboard/app.py                    # open the dashboard
python scripts/seed_demo_metrics.py --db governance_demo.duckdb   # optional: SYNTHETIC demo history
pytest -q
```

The free-text PII scan uses Presidio with spaCy's English small model. Install the
model once with `python -m spacy download en_core_web_sm` before collecting metrics.
Great Expectations validation JSON is written to
`../great_expectations/uncommitted/validations/` and is read by the metrics collector.

## Contract for the team (important)

**Custodian** writes to `governance.kpi_metrics` once per day (re-running the same day must overwrite, not duplicate -
use `INSERT OR REPLACE`):

| column | rule |
|---|---|
| `metric_date`, `run_id`, `collected_at` | date of the measure, id of the pipeline run, timestamp |
| `kpi_id` | must exist in `kpi_definitions.yml` (e.g. `QUA_01`) |
| `scope_type` / `scope_name` | `global` / `__global__` (exactly 1 per KPI per day) - `model` / model name - `column` / `table.column` |
| `numerator`, `denominator`, `value` | `value = 100 * numerator / denominator` for pct KPIs; `NULL` if denominator = 0 |

**Dashboard** reads `governance.v_kpi_status` (status already computed from targets) and uses
`kpi_registry.trend()` / `who_acts()` for arrows and "who acts" tables.

### Convention de metadata dbt (Steward)
```yaml
models:
  - name: stg_customers
    description: "One row per customer, cleaned from raw.customers."
    meta:
      owner: "alice@shopfast.com"
      steward: "bob@shopfast.com"
    columns:
      - name: email
        description: "Customer email address."
        meta: {pii: true, pii_category: contact, masking: hash}   # masking required in marts
```

## Pipeline order (important)
`dbt docs generate` and `dbt source freshness` overwrite `dbt/target/run_results.json`. `dbt test` must run **last**
among the dbt commands, otherwise QUA_01 reads no test results. `scripts/run_pipeline.py` enforces the order.
Do not run `seed_demo_metrics.py` on `governance.duckdb` (it would overwrite real rows of the same days).
