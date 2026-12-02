"""Pure logic behind the dashboard (no Streamlit here, so it is unit-tested).

Rules of the project:
  * statuses are READ from governance.v_kpi_status (never recomputed from thresholds here);
  * trend / "who acts" / escalation use kpi_registry (single source of truth).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import pandas as pd

from governance.kpi_registry import KPI, trend, who_acts

STATUS_POINTS = {"green": 1.0, "amber": 0.5, "red": 0.0}      # "unknown" is excluded from the score
STATUS_RANK = {"red": 0, "amber": 1, "unknown": 2, "green": 3}
STATUS_ICON = {"green": "🟢", "amber": "🟠", "red": "🔴", "unknown": "⚪"}
TREND_ICON = {"improving": "▲ improving", "degrading": "▼ degrading", "stable": "▬ stable", "unknown": "– n/a"}
IMPROVE_THRESHOLD = 2.0     # score points (0-100) needed to call a change "better" or "worse"


@dataclass
class KpiState:
    kpi: KPI
    value: Optional[float] = None
    status: str = "unknown"
    trend: str = "unknown"
    last_date: Optional[pd.Timestamp] = None
    dates: list = field(default_factory=list)
    values: list = field(default_factory=list)
    statuses: list = field(default_factory=list)
    action: Optional[dict] = None          # result of who_acts(); None if not red
    is_demo: bool = False


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #
def load_global_history(con, days: int = 60) -> pd.DataFrame:
    """One row per (day, KPI) for the global scope over the last `days` days."""
    return con.execute(
        """
        SELECT metric_date, kpi_id, value, status, run_id, collected_at, numerator, denominator
        FROM governance.v_kpi_status
        WHERE scope_type = 'global'
          AND metric_date >= (SELECT max(metric_date) FROM governance.kpi_metrics) - CAST(? AS INTEGER)
        ORDER BY metric_date, kpi_id
        """,
        [max(days - 1, 0)],
    ).df()


def build_states(registry: dict[str, KPI], hist: pd.DataFrame) -> list[KpiState]:
    states = []
    for kpi_id, kpi in registry.items():
        h = hist[hist["kpi_id"] == kpi_id].sort_values("metric_date") if not hist.empty else hist
        if h.empty:
            states.append(KpiState(kpi=kpi))
            continue
        values = [None if pd.isna(v) else float(v) for v in h["value"]]
        statuses = [str(s) for s in h["status"]]
        st = KpiState(
            kpi=kpi, value=values[-1], status=statuses[-1], trend=trend(kpi, values),
            last_date=h["metric_date"].iloc[-1], dates=list(h["metric_date"]), values=values,
            statuses=statuses, is_demo=str(h["run_id"].iloc[-1]).startswith("demo-"),
        )
        st.action = who_acts(kpi, statuses)
        states.append(st)
    return states


# --------------------------------------------------------------------------- #
# Answer to the CDO: "Are we getting better at governance?"
# --------------------------------------------------------------------------- #
def health_score_series(hist: pd.DataFrame) -> pd.DataFrame:
    """Governance score per day = mean over KPIs of green=1 / amber=0.5 / red=0 (x100)."""
    if hist.empty:
        return pd.DataFrame(columns=["metric_date", "score", "n_kpis"])
    scored = hist[hist["status"].isin(STATUS_POINTS)].copy()
    scored["points"] = scored["status"].map(STATUS_POINTS)
    out = scored.groupby("metric_date").agg(score=("points", "mean"), n_kpis=("points", "size")).reset_index()
    out["score"] = out["score"] * 100
    return out.sort_values("metric_date").reset_index(drop=True)


def verdict(score_series: pd.DataFrame, states: list[KpiState], lookback: int = 7) -> dict:
    """Return {answer: yes|no|stable|unknown, headline, detail, score, delta}."""
    degrading = [s.kpi.id for s in states if s.trend == "degrading"]
    improving = [s.kpi.id for s in states if s.trend == "improving"]
    if len(score_series) < 2:
        score = float(score_series["score"].iloc[-1]) if len(score_series) else None
        return {"answer": "unknown", "score": score, "delta": None,
                "headline": "Not enough history yet to say whether we are improving.",
                "detail": "Only one measurement day is available. Trends appear after 2+ daily collections.",
                "improving": improving, "degrading": degrading}
    latest = float(score_series["score"].iloc[-1])
    ref_idx = max(len(score_series) - 1 - lookback, 0)
    ref = float(score_series["score"].iloc[ref_idx])
    days = (score_series["metric_date"].iloc[-1] - score_series["metric_date"].iloc[ref_idx]).days
    delta = latest - ref
    if delta >= IMPROVE_THRESHOLD:
        answer, headline = "yes", f"Yes - the governance score improved by {delta:+.1f} points over {days} days."
    elif delta <= -IMPROVE_THRESHOLD:
        answer, headline = "no", f"No - the governance score dropped by {delta:+.1f} points over {days} days."
    else:
        answer, headline = "stable", f"Stable - the governance score moved by only {delta:+.1f} points over {days} days."
    detail = (f"Score {latest:.0f}/100 (was {ref:.0f}). "
              f"{len(improving)} KPI(s) improving, {len(degrading)} degrading"
              + (f": {', '.join(degrading)}." if degrading else "."))
    return {"answer": answer, "score": latest, "delta": delta, "headline": headline,
            "detail": detail, "improving": improving, "degrading": degrading}


def status_counts(states: list[KpiState]) -> dict[str, int]:
    counts = {"green": 0, "amber": 0, "red": 0, "unknown": 0}
    for s in states:
        counts[s.status] += 1
    return counts


# --------------------------------------------------------------------------- #
# Who acts / drill-down
# --------------------------------------------------------------------------- #
def who_acts_table(states: list[KpiState]) -> pd.DataFrame:
    rows = []
    for s in states:
        a = s.action
        if not a:
            continue
        rows.append({
            "KPI": s.kpi.id, "Name": s.kpi.name, "Red for (days)": a["red_days"],
            "Responsible": a["responsible"], "Action": a["action"],
            "SLA": "OVERDUE" if a["overdue"] else f"due in {a['due_in_days']} d",
            "Escalated": "yes" if a["escalated"] else "no",
        })
    cols = ["KPI", "Name", "Red for (days)", "Responsible", "Action", "SLA", "Escalated"]
    return pd.DataFrame(rows, columns=cols)


def drilldown(con, kpi: KPI, metric_date=None) -> pd.DataFrame:
    """Models / columns behind a KPI for one day, worst first (what to fix)."""
    if metric_date is None:
        metric_date = con.execute(
            "SELECT max(metric_date) FROM governance.kpi_metrics WHERE kpi_id = ?", [kpi.id]).fetchone()[0]
    df = con.execute(
        """
        SELECT scope_type, scope_name, value, status
        FROM governance.v_kpi_status
        WHERE kpi_id = ? AND metric_date = ? AND scope_type <> 'global'
        """, [kpi.id, metric_date]).df()
    if df.empty:
        return df
    df["rank"] = df["status"].map(STATUS_RANK)
    # worst first: higher_is_better -> smallest value first; lower_is_better -> largest value first
    df = df.sort_values(["rank", "value"], ascending=[True, kpi.higher_is_better],
                        na_position="last").drop(columns=["rank"])
    df["to_fix"] = df["status"] != "green"
    return df.reset_index(drop=True)


def format_value(value: Optional[float], unit: str) -> str:
    if value is None or pd.isna(value):
        return "n/a"
    if unit == "pct":
        return f"{value:.1f} %"
    if unit == "hours":
        return f"{value:.1f} h"
    return f"{value:.0f}"
