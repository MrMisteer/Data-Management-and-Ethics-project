# Governance Scorecard - Roles, RACI and escalation

## 1. Who does what

| Activity | Owner & Lead | Steward | Custodian | Quality & Privacy | CDO |
|---|---|---|---|---|---|
| Define KPIs, formulas, targets | **A/R** | C | C | C | I |
| Review targets (monthly) | **A/R** | C | C | C | I (approves) |
| Metadata on ShopFast models (owner, steward, descriptions, pii tags) | A | **R** | I | C | I |
| Daily collection pipeline -> `governance.kpi_metrics` | A | I | **R** | C | I |
| Quality & PII KPI computation + unit tests | A | I | C | **R** | I |
| Dashboard (trends, drill-down) | **A/R** (integration) | C | C | C | I |
| Fixing a red KPI (see section 2) | A | R (OWN/DOC) | R (FRE) | R (QUA/PII) | I |

R = Responsible, A = Accountable, C = Consulted, I = Informed.

## 2. Who acts when a KPI is red

| Dimension | KPIs | First responder | Fix within | Escalate to | After (consecutive red days) |
|---|---|---|---|---|---|
| Ownership | OWN_01, OWN_02 | Steward | 5 days | Owner & Lead | 14 |
| Documentation | DOC_01, DOC_02 | Steward | 7-10 days | Owner & Lead | 14-21 |
| Quality | QUA_01..QUA_05 | Quality & Privacy | 3-7 days | Owner & Lead | 7-14 |
| Freshness | FRE_01, FRE_02 | Custodian | 1 day | Owner & Lead | 2-3 |
| PII | PII_01 | Quality & Privacy | 3 days | Owner & Lead | 7 |
| PII | PII_02, PII_03 | Quality & Privacy | 2-5 days | **CDO** | 3-7 |

Exact values per KPI: `governance/kpi_definitions.yml` (field `acts_when_red`) and `docs/kpi_catalog.md`.

## 3. Operating rules

1. **Amber** = watch: the owner is informed on the dashboard, no ticket required.
2. **Red** = a ticket is opened for the first responder; the dashboard shows the responsible role,
   the number of red days and whether the SLA is overdue (`who_acts()` in `kpi_registry.py`).
3. **Escalation**: when the red streak reaches `escalate_after_days`, the Owner & Lead takes over
   (or the CDO for PII_02 / PII_03) and reports it in the weekly review.
4. **Drill-down**: from a red KPI, the dashboard lists the models / columns to fix (`scope_type = model | column`).
5. **Target changes** are made only by pull request on `kpi_definitions.yml`, reviewed by the Lead,
   and are never used to hide a degradation (the change is logged in the monthly review).
6. **Weekly review (15 min)**: Lead + 3 roles go through the red/amber KPIs and the trends.
