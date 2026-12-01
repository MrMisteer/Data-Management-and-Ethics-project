import copy

import pytest

from governance import kpi_registry as kr


@pytest.fixture(scope="module")
def registry():
    return kr.load_registry()


@pytest.fixture()
def raw():
    return copy.deepcopy(kr.load_raw())


def kpi(direction="higher_is_better", target=95, warn=80, unit="pct", **kw):
    return kr.KPI(id="T_01", name="t", dimension="quality", definition="d", formula="f",
                  numerator="n", denominator="d", unit=unit, direction=direction, target=target,
                  warn=warn, owner="Steward", source="s", frequency="daily", drill_down="x",
                  acts_when_red={"first_responder": "Steward", "action": "fix", "sla_days": 3,
                                 "escalate_to": "Owner & Lead", "escalate_after_days": 7}, **kw)


# ----- registry content (the "You succeed if" criteria) ----------------------
def test_registry_is_valid(raw):
    assert kr.validate(raw) == []


def test_every_dimension_has_a_kpi(registry):
    assert {k.dimension for k in registry.values()} == set(kr.DIMENSIONS)


def test_every_kpi_has_definition_formula_target_owner(registry):
    for k in registry.values():
        assert k.definition and k.formula and k.owner
        assert k.target is not None and k.warn is not None


# ----- validation catches mistakes -------------------------------------------
@pytest.mark.parametrize("field", ["definition", "formula", "target", "owner", "acts_when_red"])
def test_missing_field_is_detected(raw, field):
    del raw["kpis"][0][field]
    assert any(field in e for e in kr.validate(raw))


def test_unknown_owner_role_is_detected(raw):
    raw["kpis"][0]["owner"] = "Nobody"
    assert any("not a declared role" in e for e in kr.validate(raw))


def test_duplicate_id_is_detected(raw):
    raw["kpis"][1]["id"] = raw["kpis"][0]["id"]
    assert any("duplicated id" in e for e in kr.validate(raw))


def test_incoherent_thresholds_are_detected(raw):
    k = raw["kpis"][0]                  # higher_is_better
    k["target"], k["warn"] = 50, 90
    assert any("warn <= target" in e for e in kr.validate(raw))


def test_pct_out_of_range_is_detected(raw):
    raw["kpis"][0]["target"] = 150
    assert any("0-100" in e for e in kr.validate(raw))


# ----- status ----------------------------------------------------------------
@pytest.mark.parametrize("value,expected", [
    (100, "green"), (95, "green"), (94.99, "amber"), (80, "amber"), (79.99, "red"),
    (0, "red"), (None, "unknown"), (float("nan"), "unknown"),
])
def test_status_higher_is_better(value, expected):
    assert kr.status(kpi(), value) == expected


@pytest.mark.parametrize("value,expected", [
    (0, "green"), (1, "green"), (1.01, "amber"), (5, "amber"), (5.01, "red"), (None, "unknown"),
])
def test_status_lower_is_better(value, expected):
    assert kr.status(kpi("lower_is_better", target=1, warn=5), value) == expected


# ----- trend -----------------------------------------------------------------
def test_trend_improving_higher_is_better():
    assert kr.trend(kpi(), [50, 55, 60, 70]) == "improving"


def test_trend_improving_lower_is_better():
    assert kr.trend(kpi("lower_is_better", 1, 5), [9, 8, 6, 3]) == "improving"


def test_trend_degrading():
    assert kr.trend(kpi(), [90, 88, 80]) == "degrading"
    assert kr.trend(kpi("lower_is_better", 1, 5), [1, 2, 4]) == "degrading"


def test_trend_stable_within_tolerance():
    assert kr.trend(kpi(), [90.0, 90.3]) == "stable"


def test_trend_needs_two_points():
    assert kr.trend(kpi(), [90]) == "unknown"
    assert kr.trend(kpi(), [None, 90, None]) == "unknown"


def test_trend_uses_lookback_window():
    series = [10, 50, 60, 70, 80, 90, 91, 92, 93]       # 9 points
    assert kr.trend(kpi(), series, lookback=7) == "improving"   # 93 vs 50


# ----- escalation ("who acts when red") --------------------------------------
def test_consecutive_red_days():
    assert kr.consecutive_red_days(["green", "red", "red", "red"]) == 3
    assert kr.consecutive_red_days(["red", "red", "amber"]) == 0
    assert kr.consecutive_red_days([]) == 0


def test_no_action_when_not_red():
    assert kr.who_acts(kpi(), ["red", "amber"]) is None
    assert kr.who_acts(kpi(), []) is None


def test_first_responder_acts_first():
    a = kr.who_acts(kpi(), ["green", "red", "red"])
    assert a["responsible"] == "Steward" and a["red_days"] == 2
    assert not a["escalated"] and not a["overdue"] and a["due_in_days"] == 1


def test_overdue_after_sla():
    a = kr.who_acts(kpi(), ["red"] * 5)            # sla 3 days
    assert a["overdue"] and a["responsible"] == "Steward"


def test_escalation_after_threshold():
    k = kpi()                                      # escalate after 7 days
    assert not kr.needs_escalation(k, ["red"] * 6)
    assert kr.needs_escalation(k, ["red"] * 7)
    assert kr.who_acts(k, ["red"] * 7)["responsible"] == "Owner & Lead"
