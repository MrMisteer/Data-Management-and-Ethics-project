# KPI catalog - ShopFast Governance Scorecard

> Generated from `governance/kpi_definitions.yml` - do not edit by hand (`python -m governance.cli catalog`).

Status rule: **green** = target met, **amber** = between target and warn threshold, **red** = beyond warn threshold.

## Summary

| ID | KPI | Dimension | Target | Amber until | Owner | Frequency |
|---|---|---|---|---|---|---|
| OWN_01 | Models with a named owner | ownership | >= 100 % | >= 90 % | Steward | daily |
| OWN_02 | Models with a named data steward | ownership | >= 100 % | >= 90 % | Steward | daily |
| DOC_01 | Model description coverage | documentation | >= 100 % | >= 90 % | Steward | daily |
| DOC_02 | Column description coverage | documentation | >= 80 % | >= 60 % | Steward | daily |
| QUA_01 | dbt test pass rate | quality | >= 98 % | >= 95 % | Quality & Privacy | daily |
| QUA_02 | Great Expectations success rate | quality | >= 98 % | >= 95 % | Quality & Privacy | daily |
| QUA_03 | Duplicate primary-key rate | quality | <= 0 % | <= 0.5 % | Quality & Privacy | daily |
| QUA_04 | Orphan foreign-key rate | quality | <= 0 % | <= 0.5 % | Quality & Privacy | daily |
| QUA_05 | Standardised format rate | quality | >= 98 % | >= 90 % | Quality & Privacy | daily |
| FRE_01 | Sources within freshness SLA | freshness | >= 100 % | >= 90 % | Custodian | daily |
| FRE_02 | Hours since last successful collection | freshness | <= 26 h | <= 48 h | Custodian | daily |
| PII_01 | PII columns classified | pii | >= 100 % | >= 90 % | Quality & Privacy | daily |
| PII_02 | Unprotected PII columns in analytics layer | pii | <= 0 | <= 2 | Quality & Privacy | daily |
| PII_03 | Free-text records containing PII | pii | <= 0 % | <= 1 % | Quality & Privacy | weekly |

## Ownership

### OWN_01 - Models with a named owner

- **Definition:** Share of dbt models that declare a real owner in their meta block (empty values and placeholders such as "TBD" do not count).
- **Formula:** `100 * count(models where meta.owner is not null) / count(models)`
- **Numerator / denominator:** models with meta.owner / all models in manifest.json
- **Target:** >= 100 % (amber >= 90 %, otherwise red)
- **Owner (accountable):** Steward
- **Source:** dbt manifest.json (nodes.*.meta.owner)
- **Frequency:** daily
- **Drill-down:** list of models without meta.owner (scope = model)
- **When red:** Steward acts within 5 day(s): Assign an owner in the model's schema.yml meta block. Escalate to Owner & Lead after 14 consecutive red day(s).

### OWN_02 - Models with a named data steward

- **Definition:** Share of dbt models that declare a real steward, i.e. the day-to-day contact for quality questions (empty values and placeholders such as "TBD" do not count).
- **Formula:** `100 * count(models where meta.steward is not null) / count(models)`
- **Numerator / denominator:** models with meta.steward / all models in manifest.json
- **Target:** >= 100 % (amber >= 90 %, otherwise red)
- **Owner (accountable):** Steward
- **Source:** dbt manifest.json (nodes.*.meta.steward)
- **Frequency:** daily
- **Drill-down:** list of models without meta.steward
- **When red:** Steward acts within 5 day(s): Add meta.steward to the model. Escalate to Owner & Lead after 14 consecutive red day(s).


## Documentation

### DOC_01 - Model description coverage

- **Definition:** Share of dbt models with a non-empty description.
- **Formula:** `100 * count(models where description != '') / count(models)`
- **Numerator / denominator:** models with a description / all models in manifest.json
- **Target:** >= 100 % (amber >= 90 %, otherwise red)
- **Owner (accountable):** Steward
- **Source:** dbt manifest.json (nodes.*.description)
- **Frequency:** daily
- **Drill-down:** models with empty description
- **When red:** Steward acts within 7 day(s): Write the model description in schema.yml (purpose, grain, source). Escalate to Owner & Lead after 14 consecutive red day(s).

### DOC_02 - Column description coverage

- **Definition:** Share of columns (all models) with a non-empty description.
- **Formula:** `100 * count(columns where description != '') / count(columns)`
- **Numerator / denominator:** documented columns / all columns declared in manifest.json or catalog.json
- **Target:** >= 80 % (amber >= 60 %, otherwise red)
- **Owner (accountable):** Steward
- **Source:** dbt manifest.json + catalog.json
- **Frequency:** daily
- **Drill-down:** per model, columns without description
- **When red:** Steward acts within 10 day(s): Document the missing columns, starting with the models that have most gaps. Escalate to Owner & Lead after 21 consecutive red day(s).


## Quality

### QUA_01 - dbt test pass rate

- **Definition:** Share of executed dbt tests that pass (warn counts as pass, error/fail as failure).
- **Formula:** `100 * count(results where status = 'pass') / count(results)`
- **Numerator / denominator:** passing dbt tests / executed dbt tests in run_results.json
- **Target:** >= 98 % (amber >= 95 %, otherwise red)
- **Owner (accountable):** Quality & Privacy
- **Source:** dbt run_results.json
- **Frequency:** daily
- **Drill-down:** failing tests grouped by model
- **When red:** Quality & Privacy acts within 3 day(s): Triage failing tests, open a fix ticket on the model, or correct the test if it is wrong. Escalate to Owner & Lead after 7 consecutive red day(s).

### QUA_02 - Great Expectations success rate

- **Definition:** Share of GX expectations that succeed in the latest validation results.
- **Formula:** `100 * count(expectations where success) / count(expectations)`
- **Numerator / denominator:** successful expectations / all evaluated expectations
- **Target:** >= 98 % (amber >= 95 %, otherwise red)
- **Owner (accountable):** Quality & Privacy
- **Source:** GX validation results (uncommitted/validations/*.json)
- **Frequency:** daily
- **Drill-down:** failed expectations per table/column
- **When red:** Quality & Privacy acts within 3 day(s): Identify the failing expectation, fix the data issue at the source or adjust the rule. Escalate to Owner & Lead after 7 consecutive red day(s).

### QUA_03 - Duplicate primary-key rate

- **Definition:** Share of rows whose primary key appears more than once (customers, orders, ...).
- **Formula:** `100 * count(rows with duplicated pk) / count(rows)`
- **Numerator / denominator:** rows with a duplicated primary key / total rows
- **Target:** <= 0 % (amber <= 0.5 %, otherwise red)
- **Owner (accountable):** Quality & Privacy
- **Source:** DuckDB / Postgres query on staging tables (or dbt unique tests)
- **Frequency:** daily
- **Drill-down:** per table: number of duplicated keys (e.g. customers, orders)
- **When red:** Quality & Privacy acts within 5 day(s): Deduplicate in the staging model and add a unique test on the key. Escalate to Owner & Lead after 14 consecutive red day(s).

### QUA_04 - Orphan foreign-key rate

- **Definition:** Share of child rows pointing to a parent that does not exist (e.g. orders -> customers).
- **Formula:** `100 * count(child rows without parent) / count(child rows)`
- **Numerator / denominator:** orphan child rows / child rows checked
- **Target:** <= 0 % (amber <= 0.5 %, otherwise red)
- **Owner (accountable):** Quality & Privacy
- **Source:** DuckDB / Postgres query, or dbt relationships tests
- **Frequency:** daily
- **Drill-down:** per relationship (orders.customer_id -> customers, payments.order_id -> orders, ...)
- **When red:** Quality & Privacy acts within 5 day(s): Find the origin of the orphans (late load, deleted parent) and fix or quarantine rows. Escalate to Owner & Lead after 14 consecutive red day(s).

### QUA_05 - Standardised format rate

- **Definition:** Share of values in key fields that follow the standard format (ISO dates, ISO-2 country codes, clean status values).
- **Formula:** `100 * count(values matching standard format) / count(non-null values checked)`
- **Numerator / denominator:** values in standard format / non-null values checked
- **Target:** >= 98 % (amber >= 90 %, otherwise red)
- **Owner (accountable):** Quality & Privacy
- **Source:** DuckDB / Postgres query on raw + staging (customers.country, birth_date, signup_date, orders.status ...)
- **Frequency:** daily
- **Drill-down:** per table.column, share of non-standard values
- **When red:** Quality & Privacy acts within 7 day(s): Add the normalisation in the staging model (mapping table / strptime) and add a GX rule. Escalate to Owner & Lead after 14 consecutive red day(s).


## Freshness

### FRE_01 - Sources within freshness SLA

- **Definition:** Share of declared dbt sources whose latest load is within their freshness threshold.
- **Formula:** `100 * count(sources where status = 'pass') / count(sources)`
- **Numerator / denominator:** sources passing freshness / sources with a freshness rule
- **Target:** >= 100 % (amber >= 90 %, otherwise red)
- **Owner (accountable):** Custodian
- **Source:** dbt sources.json (dbt source freshness)
- **Frequency:** daily
- **Drill-down:** stale sources with max_loaded_at and age
- **When red:** Custodian acts within 1 day(s): Check the ingestion job for the stale source and re-run / fix the load. Escalate to Owner & Lead after 3 consecutive red day(s).

### FRE_02 - Hours since last successful collection

- **Definition:** Age of the most recent successful run of the metrics collection pipeline (health of the scorecard itself).
- **Formula:** `(now - max(collected_at where run succeeded)) in hours`
- **Numerator / denominator:** hours elapsed / n/a
- **Target:** <= 26 h (amber <= 48 h, otherwise red)
- **Owner (accountable):** Custodian
- **Source:** governance.kpi_metrics.collected_at / pipeline run log
- **Frequency:** daily
- **Drill-down:** pipeline run log: last runs and error messages
- **When red:** Custodian acts within 1 day(s): Fix the collection pipeline (scheduler, artifacts path, credentials) and backfill. Escalate to Owner & Lead after 2 consecutive red day(s).


## PII protection

### PII_01 - PII columns classified

- **Definition:** Share of columns detected as PII (name patterns / Presidio) that carry an explicit PII tag in the metadata.
- **Formula:** `100 * count(detected PII columns with meta.pii tag) / count(detected PII columns)`
- **Numerator / denominator:** detected PII columns tagged in dbt / PII columns detected by scan
- **Target:** >= 100 % (amber >= 90 %, otherwise red)
- **Owner (accountable):** Quality & Privacy
- **Source:** Presidio / regex scan of tables + dbt manifest.json (columns.*.meta.pii)
- **Frequency:** daily
- **Drill-down:** detected PII columns not tagged (table.column)
- **When red:** Quality & Privacy acts within 3 day(s): Tag the column (pii true, category) and decide masking / retention. Escalate to Owner & Lead after 7 consecutive red day(s).

### PII_02 - Unprotected PII columns in analytics layer

- **Definition:** Number of PII columns exposed in the marts / analytics schema without masking, hashing or removal.
- **Formula:** `count(PII columns in marts where meta.masking is null)`
- **Numerator / denominator:** unprotected PII columns / n/a
- **Target:** <= 0 (amber <= 2, otherwise red)
- **Owner (accountable):** Quality & Privacy
- **Source:** dbt manifest.json (marts models, columns.*.meta.pii / meta.masking)
- **Frequency:** daily
- **Drill-down:** marts model + column exposing raw PII
- **When red:** Quality & Privacy acts within 2 day(s): Mask / hash / drop the column in the mart before the next release. Escalate to CDO after 3 consecutive red day(s).

### PII_03 - Free-text records containing PII

- **Definition:** Share of free-text records (support ticket message and agent notes) where Presidio detects PII (phone, email, name, birth date).
- **Formula:** `100 * count(records with >=1 PII entity) / count(free-text records scanned)`
- **Numerator / denominator:** records with detected PII / free-text records scanned
- **Target:** <= 0 % (amber <= 1 %, otherwise red)
- **Owner (accountable):** Quality & Privacy
- **Source:** Presidio analyzer on support_tickets.message / agent_notes (curated layer)
- **Frequency:** weekly
- **Drill-down:** per column: number of records with PII and entity types
- **When red:** Quality & Privacy acts within 5 day(s): Redact the free text (Presidio anonymizer) in the curated layer and restrict raw access. Escalate to CDO after 7 consecutive red day(s).
