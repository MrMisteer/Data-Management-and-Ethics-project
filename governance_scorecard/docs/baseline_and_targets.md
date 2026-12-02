# Baseline (first real measurement) and target review

Measured on 2026-12-02 with `python scripts/run_pipeline.py` on the ShopFast CSV files
(dbt staging models in DuckDB, 21 dbt tests, 23 Great Expectations expectations).

| KPI | Value | Status | Comment |
|---|---|---|---|
| OWN_01 Models with a named owner | 0 % | red | dbt metadata still contains the placeholder `TBD - Owner & Lead`. Placeholders do not count as an owner. |
| OWN_02 Models with a named steward | 0 % | red | Same: `TBD - Steward`. Replace with real names to turn green. |
| DOC_01 Model description coverage | 100 % | green | |
| DOC_02 Column description coverage | 100 % | green | |
| QUA_01 dbt test pass rate | 81 % (17/21) | red | 4 failing tests: duplicated `customer_id` (8) and `order_id` (7), 14 orders without customer, 4 order items without product. |
| QUA_02 GX success rate | 82.6 % | red | Same root causes (uniqueness and relationships). |
| QUA_03 Duplicate primary-key rate | 0.14 % | amber | customers 1.29 % of rows, orders 0.27 %. |
| QUA_04 Orphan foreign-key rate | 0.06 % | amber | |
| QUA_05 Standardised format rate | 100 % | green | Normalisation is done in the staging models (country, dates, status). Raw data is much dirtier. |
| FRE_01 Sources within freshness SLA | no data | unknown | No `freshness` rule declared on the dbt sources yet. |
| FRE_02 Hours since last collection | ~0 h | green | |
| PII_01 PII columns classified | 100 % | green | |
| PII_02 Unprotected PII columns in marts | 0 | green | There is no mart / analytics model yet, so this is trivially 0. |
| PII_03 Free-text records with PII | 47.8 % | red | Measured on `stg_support_tickets` (not redacted yet). |

## Target review (Owner & Lead)
- **Keep all targets.** None is unrealistic: the red KPIs have identified, fixable causes.
- Metadata KPIs (DOC_*, PII_01) are already green: they protect against regression, they will not show progress.
  The visible improvement will come from OWN_01 / OWN_02 (real names), QUA_01..04 (deduplicate / quarantine orphans)
  and PII_03 (redaction in a curated layer).
- QUA_03 / QUA_04 / PII_03: target 0 is deliberately strict; the amber band (<= 0.5 %, <= 1 %) is the "acceptable
  while we fix it" zone.

## Known limits (be transparent in the demo)
1. **PII_03 cannot improve yet.** The collector scans the staging layer. A curated / redacted model
   (Presidio anonymizer) must exist and be scanned for the KPI to go down.
2. **PII_02 is trivially 0** until a mart / analytics model is created.
3. **FRE_01 has no data.** The dates in the CSV files are historical (some even in the future), so a freshness rule
   needs a deliberate decision from the Custodian (e.g. freshness on the ingestion timestamp).
4. **History is one day** in the real database. Trends appear after daily runs. The demo database is synthetic and flagged as such.
