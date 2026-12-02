-- =============================================================================
-- Data contract of the governance metrics store (DuckDB file: governance.duckdb)
-- Owner & Lead defines it, Custodian fills kpi_metrics, Dashboard reads it.
-- =============================================================================
CREATE SCHEMA IF NOT EXISTS governance.governance;

-- 1) KPI dimension: loaded from governance/kpi_definitions.yml (python -m governance.cli load)
CREATE TABLE IF NOT EXISTS governance.governance.dim_kpi (
    kpi_id              VARCHAR PRIMARY KEY,
    name                VARCHAR NOT NULL,
    dimension           VARCHAR NOT NULL,
    definition          VARCHAR NOT NULL,
    formula             VARCHAR NOT NULL,
    unit                VARCHAR NOT NULL,        -- pct | count | hours
    direction           VARCHAR NOT NULL,        -- higher_is_better | lower_is_better
    target              DOUBLE  NOT NULL,
    warn                DOUBLE  NOT NULL,
    owner_role          VARCHAR NOT NULL,
    source              VARCHAR NOT NULL,
    frequency           VARCHAR NOT NULL,
    drill_down          VARCHAR NOT NULL,
    first_responder     VARCHAR NOT NULL,
    action_when_red     VARCHAR NOT NULL,
    sla_days            INTEGER NOT NULL,
    escalate_to         VARCHAR NOT NULL,
    escalate_after_days INTEGER NOT NULL
);

-- 2) Metrics fact table (long format, one row per KPI x day x scope).
--    scope_type = 'global' -> exactly ONE row per (metric_date, kpi_id), scope_name = '__global__'
--    scope_type = 'model'  -> one row per dbt model / table, used for the drill-down
--    scope_type = 'column' -> optional, finer drill-down (scope_name = 'table.column')
--    value is in the unit of the KPI (pct 0-100, hours, count).
--    value = 100 * numerator / denominator for pct KPIs (numerator/denominator kept for audit).
CREATE TABLE IF NOT EXISTS governance.governance.kpi_metrics (
    metric_date  DATE        NOT NULL,
    run_id       VARCHAR     NOT NULL,             -- one id per pipeline execution
    kpi_id       VARCHAR     NOT NULL,             -- FK -> dim_kpi.kpi_id
    scope_type   VARCHAR     NOT NULL,             -- global | model | column
    scope_name   VARCHAR     NOT NULL,             -- '__global__' | model name | table.column
    numerator    DOUBLE,
    denominator  DOUBLE,
    value        DOUBLE,                           -- NULL if not computable (denominator = 0)
    collected_at TIMESTAMP   NOT NULL,
    PRIMARY KEY (metric_date, kpi_id, scope_type, scope_name)
);

-- 3) Dashboard view: status is computed from the targets in dim_kpi.
CREATE OR REPLACE VIEW governance.governance.v_kpi_status AS
SELECT
    m.metric_date, m.kpi_id, d.name, d.dimension, d.unit, d.direction, d.target, d.warn,
    d.owner_role, m.scope_type, m.scope_name, m.numerator, m.denominator, m.value,
    CASE
        WHEN m.value IS NULL THEN 'unknown'
        WHEN d.direction = 'higher_is_better' AND m.value >= d.target THEN 'green'
        WHEN d.direction = 'higher_is_better' AND m.value >= d.warn   THEN 'amber'
        WHEN d.direction = 'lower_is_better'  AND m.value <= d.target THEN 'green'
        WHEN d.direction = 'lower_is_better'  AND m.value <= d.warn   THEN 'amber'
        ELSE 'red'
    END AS status
FROM governance.governance.kpi_metrics m
JOIN governance.governance.dim_kpi d USING (kpi_id);
