# Demo script (5 minutes) - "Are we getting better at governance?"

Prepare once:
```bash
cd governance_scorecard
python scripts/run_pipeline.py                                   # real measurement (dbt + GX + collector)
python scripts/seed_demo_metrics.py --db governance_demo.duckdb  # synthetic 60-day history for trends
streamlit run dashboard/app.py
```

1. **The question (30 s).** Open the dashboard: the banner answers the CDO question, with the governance score.
2. **Real database (1 min).** Select `governance.duckdb`: today's real KPIs. Say honestly that history is 1 day,
   so the verdict is "not enough history yet".
3. **Trends (1 min).** Select `governance_demo.duckdb` (yellow DEMO banner): score going up, arrows per KPI,
   history chart with target and warn lines. Explain that this is what the page shows after 60 daily runs.
4. **Who acts (1 min).** Tab "Who acts when red": responsible role, SLA, escalation (rules from `kpi_definitions.yml`).
5. **Drill-down (1 min).** Real database -> KPI QUA_01 (red) -> "History & drill-down": `stg_customers` and `stg_orders`
   have 50 % of tests passing -> that is the table to fix (duplicated ids). Same path for QUA_03 / QUA_04.
6. **Governance of the scorecard (30 s).** KPI catalog (`docs/kpi_catalog.md`), unit tests (`pytest -q`),
   targets changed only by pull request, monthly review.

A real improvement story (optional, honest): run the pipeline, fix something real (replace `TBD` owners by names
in `_staging__models.yml`, or deduplicate customers), run the pipeline again the next day: OWN_01 / QUA_03 move for real.
