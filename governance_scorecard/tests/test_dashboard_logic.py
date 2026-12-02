from datetime import date, datetime, timedelta

import pandas as pd
import pytest

from governance import dashboard_logic as dl
from governance.cli import cmd_load
from governance.db import connect
from governance.kpi_registry import load_registry

REG = load_registry()
D0 = date(2026, 1, 1)


@pytest.fixture()
def con(tmp_path):
    db = str(tmp_path / "governance.duckdb")      # same name as the schema on purpose (catalog collision)

    class A:
        pass
    A.db = db
    assert cmd_load(A) == 0
    c = connect(db)
    yield c
    c.close()


def put(con, kpi_id, day, value, scope_type="global", scope_name="__global__", run="custodian-x"):
    con.execute("INSERT OR REPLACE INTO governance.kpi_metrics VALUES (?,?,?,?,?,?,?,?,?)",
                [day, run, kpi_id, scope_type, scope_name, None, None, value, datetime(2026, 1, 1)])


def series(con, kpi_id, values, run="custodian-x"):
    for i, v in enumerate(values):
        put(con, kpi_id, D0 + timedelta(days=i), v, run=run)


# ----- database helper -------------------------------------------------------
def test_view_status_is_computed_from_targets(con):
    series(con, "OWN_01", [100, 95, 80])             # target 100, warn 90
    df = dl.load_global_history(con, 60)
    assert list(df["status"]) == ["green", "amber", "red"]


def test_history_only_global_and_respects_period(con):
    series(con, "OWN_01", [10] * 10)
    put(con, "OWN_01", D0, 50, "model", "stg_customers")
    assert len(dl.load_global_history(con, 60)) == 10
    assert len(dl.load_global_history(con, 3)) == 3


# ----- states, trend, who acts -----------------------------------------------
def test_state_has_red_streak_and_responsible(con):
    series(con, "QUA_01", [99, 90, 90, 90])          # target 98 / warn 95 -> red x3
    st = {s.kpi.id: s for s in dl.build_states(REG, dl.load_global_history(con))}["QUA_01"]
    assert st.status == "red" and st.action["red_days"] == 3
    assert st.action["responsible"] == "Quality & Privacy" and st.action["overdue"] is False  # sla 3 d
    assert st.trend == "degrading"


def test_green_kpi_has_no_action(con):
    series(con, "OWN_01", [100, 100])
    st = {s.kpi.id: s for s in dl.build_states(REG, dl.load_global_history(con))}["OWN_01"]
    assert st.action is None and st.trend == "stable"


def test_kpi_without_data_is_unknown(con):
    series(con, "OWN_01", [100])
    st = {s.kpi.id: s for s in dl.build_states(REG, dl.load_global_history(con))}["DOC_01"]
    assert st.status == "unknown" and st.value is None


def test_demo_runs_are_flagged(con):
    series(con, "OWN_01", [100, 100], run="demo-2026-01-02")
    st = {s.kpi.id: s for s in dl.build_states(REG, dl.load_global_history(con))}["OWN_01"]
    assert st.is_demo


def test_who_acts_table_lists_only_red(con):
    series(con, "OWN_01", [100, 100])
    series(con, "QUA_01", [90, 90])
    t = dl.who_acts_table(dl.build_states(REG, dl.load_global_history(con)))
    assert list(t["KPI"]) == ["QUA_01"] and t.iloc[0]["Responsible"] == "Quality & Privacy"


def test_who_acts_table_empty_has_columns(con):
    series(con, "OWN_01", [100])
    t = dl.who_acts_table(dl.build_states(REG, dl.load_global_history(con)))
    assert t.empty and "Responsible" in t.columns


# ----- "Are we getting better?" ----------------------------------------------
def _verdict(con):
    hist = dl.load_global_history(con)
    return dl.verdict(dl.health_score_series(hist), dl.build_states(REG, hist))


def test_verdict_needs_history(con):
    series(con, "OWN_01", [100])
    assert _verdict(con)["answer"] == "unknown"


def test_verdict_yes_when_score_rises(con):
    series(con, "OWN_01", [50, 95, 100])             # red -> amber -> green
    series(con, "DOC_01", [50, 95, 100])
    v = _verdict(con)
    assert v["answer"] == "yes" and v["delta"] > 0


def test_verdict_no_when_score_drops(con):
    series(con, "OWN_01", [100, 95, 50])
    v = _verdict(con)
    assert v["answer"] == "no" and v["delta"] < 0 and "OWN_01" in v["degrading"]


def test_verdict_stable(con):
    series(con, "OWN_01", [100, 100, 100])
    assert _verdict(con)["answer"] == "stable"


def test_score_ignores_unknown_and_maps_points():
    hist = pd.DataFrame({"metric_date": pd.to_datetime(["2026-01-01"] * 3), "kpi_id": ["A", "B", "C"],
                         "status": ["green", "red", "unknown"]})
    s = dl.health_score_series(hist)
    assert s["score"].iloc[0] == 50.0 and s["n_kpis"].iloc[0] == 2


# ----- drill-down ------------------------------------------------------------
def test_drilldown_worst_first_higher_is_better(con):
    for name, v in [("m_ok", 100), ("m_bad", 10), ("m_mid", 95)]:
        put(con, "OWN_01", D0, v, "model", name)
    dd = dl.drilldown(con, REG["OWN_01"])
    assert list(dd["scope_name"]) == ["m_bad", "m_mid", "m_ok"]
    assert list(dd["to_fix"]) == [True, True, False]


def test_drilldown_worst_first_lower_is_better(con):
    for name, v in [("t_a", 0), ("t_b", 4), ("t_c", 0.2)]:
        put(con, "QUA_03", D0, v, "model", name)     # target 0 / warn 0.5
    dd = dl.drilldown(con, REG["QUA_03"])
    assert list(dd["scope_name"]) == ["t_b", "t_c", "t_a"]
    assert list(dd["status"]) == ["red", "amber", "green"]


def test_drilldown_uses_latest_day_and_empty_case(con):
    put(con, "OWN_01", D0, 0, "model", "old")
    put(con, "OWN_01", D0 + timedelta(days=1), 100, "model", "new")
    assert list(dl.drilldown(con, REG["OWN_01"])["scope_name"]) == ["new"]
    assert dl.drilldown(con, REG["DOC_01"]).empty


def test_format_value():
    assert dl.format_value(81.234, "pct") == "81.2 %"
    assert dl.format_value(20.04, "hours") == "20.0 h"
    assert dl.format_value(3.0, "count") == "3"
    assert dl.format_value(None, "pct") == "n/a"
