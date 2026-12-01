"""KPI registry: load/validate the KPI definitions and apply the status / trend /
escalation rules. Shared by the Custodian pipeline, the dashboard and the tests.

Usage:
    from governance.kpi_registry import load_registry, status, trend, needs_escalation
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Sequence

import yaml

DEFAULT_PATH = Path(__file__).with_name("kpi_definitions.yml")

DIMENSIONS = ("ownership", "documentation", "quality", "freshness", "pii")
DIRECTIONS = ("higher_is_better", "lower_is_better")
UNITS = ("pct", "count", "hours")
FREQUENCIES = ("daily", "weekly")
REQUIRED_FIELDS = (
    "id", "name", "dimension", "definition", "formula", "numerator", "denominator",
    "unit", "direction", "target", "warn", "owner", "source", "frequency",
    "drill_down", "acts_when_red",
)
REQUIRED_ACTION_FIELDS = ("first_responder", "action", "sla_days", "escalate_to", "escalate_after_days")

GREEN, AMBER, RED, UNKNOWN = "green", "amber", "red", "unknown"
IMPROVING, STABLE, DEGRADING = "improving", "stable", "degrading"


@dataclass(frozen=True)
class KPI:
    id: str
    name: str
    dimension: str
    definition: str
    formula: str
    numerator: str
    denominator: str
    unit: str
    direction: str
    target: float
    warn: float
    owner: str
    source: str
    frequency: str
    drill_down: str
    acts_when_red: dict = field(default_factory=dict)
    trend_tolerance: Optional[float] = None  # optional override

    @property
    def higher_is_better(self) -> bool:
        return self.direction == "higher_is_better"


# --------------------------------------------------------------------------- #
# Loading / validation
# --------------------------------------------------------------------------- #
def load_raw(path: Path | str = DEFAULT_PATH) -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_registry(path: Path | str = DEFAULT_PATH) -> dict[str, KPI]:
    """Return {kpi_id: KPI}. Raises ValueError if the registry is invalid."""
    raw = load_raw(path)
    errors = validate(raw)
    if errors:
        raise ValueError("Invalid KPI registry:\n- " + "\n- ".join(errors))
    known = {f.name for f in KPI.__dataclass_fields__.values()}
    return {k["id"]: KPI(**{a: b for a, b in k.items() if a in known}) for k in raw["kpis"]}


def validate(raw: dict) -> list[str]:
    """Return a list of human-readable errors (empty list = valid)."""
    errors: list[str] = []
    roles = set((raw.get("roles") or {}).keys())
    if not roles:
        errors.append("roles: section missing or empty")
    kpis = raw.get("kpis") or []
    if not kpis:
        errors.append("kpis: section missing or empty")

    seen: set[str] = set()
    dims: set[str] = set()
    for i, k in enumerate(kpis):
        kid = k.get("id", f"#{i}")
        for f in REQUIRED_FIELDS:
            if k.get(f) in (None, ""):
                errors.append(f"{kid}: missing field '{f}'")
        if kid in seen:
            errors.append(f"{kid}: duplicated id")
        seen.add(kid)

        if k.get("dimension") not in DIMENSIONS:
            errors.append(f"{kid}: dimension must be one of {DIMENSIONS}")
        else:
            dims.add(k["dimension"])
        if k.get("direction") not in DIRECTIONS:
            errors.append(f"{kid}: direction must be one of {DIRECTIONS}")
        if k.get("unit") not in UNITS:
            errors.append(f"{kid}: unit must be one of {UNITS}")
        if k.get("frequency") not in FREQUENCIES:
            errors.append(f"{kid}: frequency must be one of {FREQUENCIES}")
        if k.get("owner") not in roles:
            errors.append(f"{kid}: owner '{k.get('owner')}' is not a declared role")

        # target / warn coherence
        t, w, d = k.get("target"), k.get("warn"), k.get("direction")
        if isinstance(t, (int, float)) and isinstance(w, (int, float)):
            if d == "higher_is_better" and not w <= t:
                errors.append(f"{kid}: higher_is_better requires warn <= target")
            if d == "lower_is_better" and not w >= t:
                errors.append(f"{kid}: lower_is_better requires warn >= target")
            if k.get("unit") == "pct" and not (0 <= t <= 100 and 0 <= w <= 100):
                errors.append(f"{kid}: pct target/warn must be within 0-100")
        elif t is not None and w is not None:
            errors.append(f"{kid}: target and warn must be numbers")

        # who acts when red
        act = k.get("acts_when_red") or {}
        for f in REQUIRED_ACTION_FIELDS:
            if act.get(f) in (None, ""):
                errors.append(f"{kid}: acts_when_red.{f} is missing")
        for f in ("first_responder", "escalate_to"):
            if act.get(f) and act[f] not in roles:
                errors.append(f"{kid}: acts_when_red.{f} '{act[f]}' is not a declared role")
        for f in ("sla_days", "escalate_after_days"):
            v = act.get(f)
            if v is not None and (not isinstance(v, int) or v <= 0):
                errors.append(f"{kid}: acts_when_red.{f} must be a positive integer")
        if (isinstance(act.get("sla_days"), int) and isinstance(act.get("escalate_after_days"), int)
                and act["escalate_after_days"] < act["sla_days"]):
            errors.append(f"{kid}: escalate_after_days must be >= sla_days")

    missing = set(DIMENSIONS) - dims
    if missing:
        errors.append(f"dimensions without any KPI: {sorted(missing)}")
    return errors


# --------------------------------------------------------------------------- #
# Business rules
# --------------------------------------------------------------------------- #
def status(kpi: KPI, value: Optional[float]) -> str:
    """green / amber / red / unknown for one value."""
    if value is None or value != value:  # None or NaN
        return UNKNOWN
    if kpi.higher_is_better:
        if value >= kpi.target:
            return GREEN
        return AMBER if value >= kpi.warn else RED
    if value <= kpi.target:
        return GREEN
    return AMBER if value <= kpi.warn else RED


def default_tolerance(kpi: KPI) -> float:
    if kpi.trend_tolerance is not None:
        return kpi.trend_tolerance
    return {"pct": 0.5, "hours": 1.0, "count": 0.0}[kpi.unit]


def trend(kpi: KPI, values: Sequence[Optional[float]], lookback: int = 7) -> str:
    """Compare the latest value with the one `lookback` points earlier.

    `values` is ordered oldest -> newest. Returns improving / stable / degrading,
    or unknown when there is not enough data.
    """
    clean = [v for v in values if v is not None and v == v]
    if len(clean) < 2:
        return UNKNOWN
    latest = clean[-1]
    ref = clean[-1 - lookback] if len(clean) > lookback else clean[0]
    delta = latest - ref
    if abs(delta) <= default_tolerance(kpi):
        return STABLE
    better = delta > 0 if kpi.higher_is_better else delta < 0
    return IMPROVING if better else DEGRADING


def consecutive_red_days(statuses: Sequence[str]) -> int:
    """Length of the current red streak at the end of a daily status list."""
    n = 0
    for s in reversed(statuses):
        if s != RED:
            break
        n += 1
    return n


def needs_escalation(kpi: KPI, statuses: Sequence[str]) -> bool:
    """True when the KPI has been red for at least `escalate_after_days` days."""
    return consecutive_red_days(statuses) >= kpi.acts_when_red["escalate_after_days"]


def who_acts(kpi: KPI, statuses: Sequence[str]) -> Optional[dict]:
    """Return the responsible role/action for a KPI, or None if it is not red."""
    if not statuses or statuses[-1] != RED:
        return None
    act = kpi.acts_when_red
    streak = consecutive_red_days(statuses)
    escalated = streak >= act["escalate_after_days"]
    return {
        "kpi_id": kpi.id,
        "red_days": streak,
        "responsible": act["escalate_to"] if escalated else act["first_responder"],
        "action": act["action"],
        "due_in_days": max(act["sla_days"] - streak, 0),
        "overdue": streak > act["sla_days"],
        "escalated": escalated,
    }
