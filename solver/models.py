"""Frozen domain data models and validators for Shaadi Seating Solver.

Contract frozen after initial schema commit (Amendment #2).
Changes require a logged, deliberate edit with all dependents updated and retested.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SIDES: tuple[str, ...] = ("bride", "groom", "both")
DIETS: tuple[str, ...] = ("veg", "jain", "non_veg")
WARMTH_ZONES: tuple[str, ...] = ("warm", "neutral", "draughty")
FLAVORS: tuple[str, ...] = ("comfort", "family", "fewest_changes")
FIXTURE_TYPES: tuple[str, ...] = ("heater", "door", "window")
VIOLATION_KINDS: tuple[str, ...] = (
    "capacity",
    "feud",
    "elder_draughty",
    "wheelchair_inaccessible",
    "wheelchair_over_limit",
    "minor_without_guardian",
    "frozen_moved",
)
ACTION_TYPES: tuple[str, ...] = (
    "add_heater",
    "convert_accessible",
    "relax_rule",
    "add_table",
    "split_feud",
)


def _require_str(data: dict[str, Any], key: str, allow_empty: bool = False) -> str:
    if key not in data or not isinstance(data[key], str):
        raise ValueError(f"Field '{key}' must be a string")
    if not allow_empty and not data[key].strip():
        raise ValueError(f"Field '{key}' must be non-empty")
    return data[key]


def _require_num(data: dict[str, Any], key: str) -> float:
    val = data.get(key)
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"Field '{key}' must be a number")
    return float(val)


def _require_int(data: dict[str, Any], key: str, min_val: int | None = None) -> int:
    val = data.get(key)
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"Field '{key}' must be an integer")
    if min_val is not None and val < min_val:
        raise ValueError(f"Field '{key}' must be >= {min_val}")
    return val


def _require_bool(data: dict[str, Any], key: str, default: bool = False) -> bool:
    if key not in data:
        return default
    if not isinstance(data[key], bool):
        raise ValueError(f"Field '{key}' must be a boolean")
    return data[key]


@dataclass
class Fixture:
    """Physical venue fixture affecting table warmth (heater, door, or window)."""

    id: str
    type: str
    x: float
    y: float
    weight: float | None = None
    enabled: bool = True
    label: str = ""

    def __post_init__(self) -> None:
        if self.type not in FIXTURE_TYPES:
            raise ValueError(f"Invalid fixture type: {self.type!r}")
        if not self.label:
            self.label = self.id

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "x": self.x,
            "y": self.y,
            "weight": self.weight,
            "enabled": self.enabled,
            "label": self.label,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Fixture":
        fid = _require_str(data, "id")
        ftype = _require_str(data, "type")
        if ftype not in FIXTURE_TYPES:
            raise ValueError(f"Invalid fixture type: {ftype!r}")
        raw_w = data.get("weight")
        if raw_w is not None and (isinstance(raw_w, bool) or not isinstance(raw_w, (int, float))):
            raise ValueError("Field 'weight' must be a number or null")
        return cls(
            id=fid,
            type=ftype,
            x=_require_num(data, "x"),
            y=_require_num(data, "y"),
            weight=float(raw_w) if raw_w is not None else None,
            enabled=_require_bool(data, "enabled", True),
            label=str(data.get("label", fid)),
        )


@dataclass
class Venue:
    """Banquet hall geometry, accessible aisle band, and warmth fixtures."""

    width_m: float
    height_m: float
    aisle_x_min: float
    aisle_x_max: float
    fixtures: list[Fixture] = field(default_factory=list)
    name: str = "Winter Shaadi Pavilion"

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "width_m": self.width_m,
            "height_m": self.height_m,
            "aisle_x_min": self.aisle_x_min,
            "aisle_x_max": self.aisle_x_max,
            "fixtures": [f.to_dict() for f in self.fixtures],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Venue":
        width_m = _require_num(data, "width_m")
        height_m = _require_num(data, "height_m")
        if width_m <= 0 or height_m <= 0:
            raise ValueError("Venue dimensions must be positive")
        aisle_min = _require_num(data, "aisle_x_min")
        aisle_max = _require_num(data, "aisle_x_max")
        if aisle_min >= aisle_max:
            raise ValueError("aisle_x_min must be < aisle_x_max")
        fixtures_raw = data.get("fixtures", [])
        if not isinstance(fixtures_raw, list):
            raise ValueError("Field 'fixtures' must be a list")
        return cls(
            name=str(data.get("name", "Winter Shaadi Pavilion")),
            width_m=width_m,
            height_m=height_m,
            aisle_x_min=aisle_min,
            aisle_x_max=aisle_max,
            fixtures=[Fixture.from_dict(f) for f in fixtures_raw],
        )


@dataclass
class Guest:
    """Single wedding guest with family, accessibility, warmth, diet, and feud info."""

    id: str
    name: str
    family_id: str
    age: int
    is_elder: bool = False
    elder_priority: int = 0
    wheelchair: bool = False
    is_minor: bool = False
    can_be_guardian: bool = True
    side: str = "both"
    diet: str = "veg"
    friend_group: str | None = None
    feud_ids: list[str] = field(default_factory=list)
    is_late_rsvp: bool = False
    frozen: bool = False
    relation_note: str = ""

    def __post_init__(self) -> None:
        if self.side not in SIDES:
            raise ValueError(f"Invalid side: {self.side!r}")
        if self.diet not in DIETS:
            raise ValueError(f"Invalid diet: {self.diet!r}")
        if self.age < 0 or self.age > 120:
            raise ValueError(f"Invalid age: {self.age}")
        if self.age < 18:
            self.is_minor = True
            self.can_be_guardian = False
        if self.age >= 70:
            self.is_elder = True
        if self.is_elder and self.elder_priority == 0:
            self.elder_priority = max(1, self.age) + (15 if self.wheelchair else 0)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "family_id": self.family_id,
            "age": self.age,
            "is_elder": self.is_elder,
            "elder_priority": self.elder_priority,
            "wheelchair": self.wheelchair,
            "is_minor": self.is_minor,
            "can_be_guardian": self.can_be_guardian,
            "side": self.side,
            "diet": self.diet,
            "friend_group": self.friend_group,
            "feud_ids": list(self.feud_ids),
            "is_late_rsvp": self.is_late_rsvp,
            "frozen": self.frozen,
            "relation_note": self.relation_note,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Guest":
        side = str(data.get("side", "both"))
        diet = str(data.get("diet", "veg"))
        if side not in SIDES:
            raise ValueError(f"Invalid side: {side!r}")
        if diet not in DIETS:
            raise ValueError(f"Invalid diet: {diet!r}")
        feud_raw = data.get("feud_ids", [])
        if not isinstance(feud_raw, list) or not all(isinstance(x, str) for x in feud_raw):
            raise ValueError("Field 'feud_ids' must be a list of strings")
        fg = data.get("friend_group")
        if fg is not None and not isinstance(fg, str):
            raise ValueError("Field 'friend_group' must be a string or null")
        age = _require_int(data, "age", min_val=0)
        elder_priority_raw = data.get("elder_priority", 0)
        if isinstance(elder_priority_raw, bool) or not isinstance(elder_priority_raw, int):
            raise ValueError("Field 'elder_priority' must be an integer")
        return cls(
            id=_require_str(data, "id"),
            name=_require_str(data, "name"),
            family_id=_require_str(data, "family_id"),
            age=age,
            is_elder=_require_bool(data, "is_elder", age >= 70),
            elder_priority=elder_priority_raw,
            wheelchair=_require_bool(data, "wheelchair", False),
            is_minor=_require_bool(data, "is_minor", age < 18),
            can_be_guardian=_require_bool(data, "can_be_guardian", age >= 18),
            side=side,
            diet=diet,
            friend_group=fg,
            feud_ids=list(feud_raw),
            is_late_rsvp=_require_bool(data, "is_late_rsvp", False),
            frozen=_require_bool(data, "frozen", False),
            relation_note=str(data.get("relation_note", "")),
        )


@dataclass
class Table:
    """Banquet table with coordinates, capacity, accessibility, and computed warmth."""

    id: str
    x: float
    y: float
    capacity: int = 10
    accessible: bool = False
    near_aisle: bool = False
    warmth: float = 0.0
    zone: str = "neutral"
    label: str = ""

    def __post_init__(self) -> None:
        if self.capacity <= 0:
            raise ValueError(f"Table capacity must be positive, got {self.capacity}")
        if self.zone not in WARMTH_ZONES:
            raise ValueError(f"Invalid warmth zone: {self.zone!r}")
        if not self.label:
            self.label = self.id

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "x": self.x,
            "y": self.y,
            "capacity": self.capacity,
            "accessible": self.accessible,
            "near_aisle": self.near_aisle,
            "warmth": round(self.warmth, 4),
            "zone": self.zone,
            "label": self.label,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Table":
        zone = str(data.get("zone", "neutral"))
        if zone not in WARMTH_ZONES:
            raise ValueError(f"Invalid warmth zone: {zone!r}")
        warmth_raw = data.get("warmth", 0.0)
        if isinstance(warmth_raw, bool) or not isinstance(warmth_raw, (int, float)):
            raise ValueError("Field 'warmth' must be a number")
        tid = _require_str(data, "id")
        return cls(
            id=tid,
            x=_require_num(data, "x"),
            y=_require_num(data, "y"),
            capacity=_require_int(data, "capacity", min_val=1),
            accessible=_require_bool(data, "accessible", False),
            near_aisle=_require_bool(data, "near_aisle", False),
            warmth=float(warmth_raw),
            zone=zone,
            label=str(data.get("label", tid)),
        )


@dataclass
class Violation:
    """Single hard-constraint violation."""

    kind: str
    table_id: str | None
    guest_ids: list[str]
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "table_id": self.table_id,
            "guest_ids": list(self.guest_ids),
            "message": self.message,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Violation":
        kind = _require_str(data, "kind")
        if kind not in VIOLATION_KINDS:
            raise ValueError(f"Invalid violation kind: {kind!r}")
        table_id = data.get("table_id")
        if table_id is not None and not isinstance(table_id, str):
            raise ValueError("Field 'table_id' must be a string or null")
        gids = data.get("guest_ids", [])
        if not isinstance(gids, list) or not all(isinstance(x, str) for x in gids):
            raise ValueError("Field 'guest_ids' must be a list of strings")
        return cls(
            kind=kind,
            table_id=table_id,
            guest_ids=list(gids),
            message=_require_str(data, "message"),
        )


@dataclass
class CostBreakdown:
    """Decomposed objective value for explainability and flavor comparison."""

    hard_cost: float
    soft_cost: float
    total_cost: float
    family_split: float = 0.0
    elder_warmth: float = 0.0
    side_imbalance: float = 0.0
    diet_split: float = 0.0
    friend_split: float = 0.0
    move_penalty: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "hard_cost": round(self.hard_cost, 3),
            "soft_cost": round(self.soft_cost, 3),
            "total_cost": round(self.total_cost, 3),
            "family_split": round(self.family_split, 3),
            "elder_warmth": round(self.elder_warmth, 3),
            "side_imbalance": round(self.side_imbalance, 3),
            "diet_split": round(self.diet_split, 3),
            "friend_split": round(self.friend_split, 3),
            "move_penalty": round(self.move_penalty, 3),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CostBreakdown":
        return cls(
            hard_cost=_require_num(data, "hard_cost"),
            soft_cost=_require_num(data, "soft_cost"),
            total_cost=_require_num(data, "total_cost"),
            family_split=float(data.get("family_split", 0.0)),
            elder_warmth=float(data.get("elder_warmth", 0.0)),
            side_imbalance=float(data.get("side_imbalance", 0.0)),
            diet_split=float(data.get("diet_split", 0.0)),
            friend_split=float(data.get("friend_split", 0.0)),
            move_penalty=float(data.get("move_penalty", 0.0)),
        )


@dataclass
class GuestMove:
    """One guest's seat change during repair mode."""

    guest_id: str
    name: str
    from_table: str | None
    to_table: str
    is_new: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "guest_id": self.guest_id,
            "name": self.name,
            "from_table": self.from_table,
            "to_table": self.to_table,
            "is_new": self.is_new,
            "reason": self.reason,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GuestMove":
        ft = data.get("from_table")
        if ft is not None and not isinstance(ft, str):
            raise ValueError("Field 'from_table' must be a string or null")
        return cls(
            guest_id=_require_str(data, "guest_id"),
            name=_require_str(data, "name"),
            from_table=ft,
            to_table=_require_str(data, "to_table"),
            is_new=_require_bool(data, "is_new", False),
            reason=_require_str(data, "reason"),
        )


@dataclass
class RippleDiff:
    """Summary of disruption caused by repair mode."""

    added_guests: list[str]
    moved_guests: list[GuestMove]
    moved_count: int
    frozen_moved_count: int
    frozen_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "added_guests": list(self.added_guests),
            "moved_guests": [m.to_dict() for m in self.moved_guests],
            "moved_count": self.moved_count,
            "frozen_moved_count": self.frozen_moved_count,
            "frozen_count": self.frozen_count,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RippleDiff":
        added = data.get("added_guests", [])
        if not isinstance(added, list) or not all(isinstance(x, str) for x in added):
            raise ValueError("Field 'added_guests' must be a list of strings")
        moved_raw = data.get("moved_guests", [])
        if not isinstance(moved_raw, list):
            raise ValueError("Field 'moved_guests' must be a list")
        return cls(
            added_guests=list(added),
            moved_guests=[GuestMove.from_dict(m) for m in moved_raw],
            moved_count=_require_int(data, "moved_count", min_val=0),
            frozen_moved_count=_require_int(data, "frozen_moved_count", min_val=0),
            frozen_count=_require_int(data, "frozen_count", min_val=0),
        )


@dataclass
class PlanResult:
    """Full seating plan output for one flavor."""

    flavor: str
    flavor_label: str
    seed: int
    assignment: dict[str, str]
    reasons: dict[str, list[str]]
    violations: list[Violation]
    hard_violations: int
    cost: CostBreakdown
    elapsed_sec: float
    iterations: int
    diff: RippleDiff | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "flavor": self.flavor,
            "flavor_label": self.flavor_label,
            "seed": self.seed,
            "assignment": dict(self.assignment),
            "reasons": {k: list(v) for k, v in self.reasons.items()},
            "violations": [v.to_dict() for v in self.violations],
            "hard_violations": self.hard_violations,
            "cost": self.cost.to_dict(),
            "elapsed_sec": round(self.elapsed_sec, 4),
            "iterations": self.iterations,
            "diff": self.diff.to_dict() if self.diff is not None else None,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PlanResult":
        flavor = _require_str(data, "flavor")
        if flavor not in FLAVORS:
            raise ValueError(f"Invalid flavor: {flavor!r}")
        assignment = data.get("assignment")
        if not isinstance(assignment, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in assignment.items()
        ):
            raise ValueError("Field 'assignment' must map guest_id -> table_id")
        reasons = data.get("reasons", {})
        if not isinstance(reasons, dict) or not all(
            isinstance(k, str) and isinstance(v, list) and all(isinstance(s, str) for s in v)
            for k, v in reasons.items()
        ):
            raise ValueError("Field 'reasons' must map guest_id -> list[str]")
        viols = data.get("violations", [])
        if not isinstance(viols, list):
            raise ValueError("Field 'violations' must be a list")
        diff_raw = data.get("diff")
        return cls(
            flavor=flavor,
            flavor_label=_require_str(data, "flavor_label"),
            seed=_require_int(data, "seed"),
            assignment=dict(assignment),
            reasons={k: list(v) for k, v in reasons.items()},
            violations=[Violation.from_dict(v) for v in viols],
            hard_violations=_require_int(data, "hard_violations", min_val=0),
            cost=CostBreakdown.from_dict(data["cost"]),
            elapsed_sec=_require_num(data, "elapsed_sec"),
            iterations=_require_int(data, "iterations", min_val=0),
            diff=RippleDiff.from_dict(diff_raw) if diff_raw is not None else None,
        )


@dataclass
class CompactPlanResult:
    """Compact Step Functions payload representation (safe under 256 KB Express limit)."""

    flavor: str
    flavor_label: str
    seed: int
    table_indices: list[int]
    hard_violations: int
    violations_count: int
    cost: CostBreakdown
    elapsed_sec: float
    iterations: int
    moved_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "flavor": self.flavor,
            "flavor_label": self.flavor_label,
            "seed": self.seed,
            "table_indices": list(self.table_indices),
            "hard_violations": self.hard_violations,
            "violations_count": self.violations_count,
            "cost": self.cost.to_dict(),
            "elapsed_sec": round(self.elapsed_sec, 4),
            "iterations": self.iterations,
            "moved_count": self.moved_count,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CompactPlanResult":
        flavor = _require_str(data, "flavor")
        if flavor not in FLAVORS:
            raise ValueError(f"Invalid flavor: {flavor!r}")
        tidx = data.get("table_indices", [])
        if not isinstance(tidx, list) or not all(
            isinstance(x, int) and not isinstance(x, bool) for x in tidx
        ):
            raise ValueError("Field 'table_indices' must be a list of ints")
        return cls(
            flavor=flavor,
            flavor_label=_require_str(data, "flavor_label"),
            seed=_require_int(data, "seed"),
            table_indices=list(tidx),
            hard_violations=_require_int(data, "hard_violations", min_val=0),
            violations_count=_require_int(data, "violations_count", min_val=0),
            cost=CostBreakdown.from_dict(data["cost"]),
            elapsed_sec=_require_num(data, "elapsed_sec"),
            iterations=_require_int(data, "iterations", min_val=0),
            moved_count=_require_int(data, "moved_count", min_val=0),
        )


@dataclass
class ConflictItem:
    """Single arithmetic conflict finding."""

    kind: str
    message: str
    required: int
    available: int
    deficit: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "message": self.message,
            "required": self.required,
            "available": self.available,
            "deficit": self.deficit,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ConflictItem":
        return cls(
            kind=_require_str(data, "kind"),
            message=_require_str(data, "message"),
            required=_require_int(data, "required", min_val=0),
            available=_require_int(data, "available", min_val=0),
            deficit=_require_int(data, "deficit", min_val=0),
        )


@dataclass
class ConflictFix:
    """Deterministic actionable fix proposal."""

    id: str
    title: str
    description: str
    impact: str
    action_type: str
    params: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "impact": self.impact,
            "action_type": self.action_type,
            "params": dict(self.params),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ConflictFix":
        action_type = _require_str(data, "action_type")
        if action_type not in ACTION_TYPES:
            raise ValueError(f"Invalid action_type: {action_type!r}")
        params = data.get("params", {})
        if not isinstance(params, dict):
            raise ValueError("Field 'params' must be a dict")
        return cls(
            id=_require_str(data, "id"),
            title=_require_str(data, "title"),
            description=_require_str(data, "description"),
            impact=_require_str(data, "impact"),
            action_type=action_type,
            params=dict(params),
        )


@dataclass
class ConflictReport:
    """Structured infeasibility explanation with numbers and ranked fixes."""

    feasible: bool
    hard_violations: int
    summary: str
    conflicts: list[ConflictItem]
    fixes: list[ConflictFix]

    def to_dict(self) -> dict[str, Any]:
        return {
            "feasible": self.feasible,
            "hard_violations": self.hard_violations,
            "summary": self.summary,
            "conflicts": [c.to_dict() for c in self.conflicts],
            "fixes": [f.to_dict() for f in self.fixes],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ConflictReport":
        conflicts_raw = data.get("conflicts", [])
        fixes_raw = data.get("fixes", [])
        if not isinstance(conflicts_raw, list) or not isinstance(fixes_raw, list):
            raise ValueError("conflicts and fixes must be lists")
        return cls(
            feasible=_require_bool(data, "feasible", False),
            hard_violations=_require_int(data, "hard_violations", min_val=0),
            summary=_require_str(data, "summary"),
            conflicts=[ConflictItem.from_dict(c) for c in conflicts_raw],
            fixes=[ConflictFix.from_dict(f) for f in fixes_raw],
        )


@dataclass
class RepairRequest:
    """Input payload for repair mode (late RSVP with optional frozen guests)."""

    event_id: str
    new_guests: list[Guest]
    frozen_ids: list[str] = field(default_factory=list)
    base_version: int | None = None
    base_flavor: str = "comfort"
    current_assignment: dict[str, str] = field(default_factory=dict)
    move_penalty: float | None = None
    seed: int | None = None
    solve_budget_sec: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "base_version": self.base_version,
            "base_flavor": self.base_flavor,
            "current_assignment": dict(self.current_assignment),
            "new_guests": [g.to_dict() for g in self.new_guests],
            "frozen_ids": list(self.frozen_ids),
            "move_penalty": self.move_penalty,
            "seed": self.seed,
            "solve_budget_sec": self.solve_budget_sec,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RepairRequest":
        base_flavor = str(data.get("base_flavor", "comfort"))
        if base_flavor not in FLAVORS:
            raise ValueError(f"Invalid base_flavor: {base_flavor!r}")
        new_guests_raw = data.get("new_guests", [])
        if not isinstance(new_guests_raw, list) or len(new_guests_raw) == 0:
            raise ValueError("Field 'new_guests' must be a non-empty list")
        frozen_raw = data.get("frozen_ids", [])
        if not isinstance(frozen_raw, list) or not all(isinstance(x, str) for x in frozen_raw):
            raise ValueError("Field 'frozen_ids' must be a list of strings")
        ca = data.get("current_assignment", {})
        if not isinstance(ca, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in ca.items()
        ):
            raise ValueError("Field 'current_assignment' must map guest_id -> table_id")
        bv = data.get("base_version")
        if bv is not None and (isinstance(bv, bool) or not isinstance(bv, int) or bv < 1):
            raise ValueError("Field 'base_version' must be a positive int or null")
        mp = data.get("move_penalty")
        if mp is not None and (isinstance(mp, bool) or not isinstance(mp, (int, float)) or mp < 0):
            raise ValueError("Field 'move_penalty' must be a non-negative number or null")
        seed = data.get("seed")
        if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
            raise ValueError("Field 'seed' must be an int or null")
        budget = data.get("solve_budget_sec")
        if budget is not None and (
            isinstance(budget, bool) or not isinstance(budget, (int, float)) or budget <= 0
        ):
            raise ValueError("Field 'solve_budget_sec' must be positive or null")
        return cls(
            event_id=_require_str(data, "event_id"),
            new_guests=[Guest.from_dict(g) for g in new_guests_raw],
            frozen_ids=list(frozen_raw),
            base_version=bv,
            base_flavor=base_flavor,
            current_assignment=dict(ca),
            move_penalty=float(mp) if mp is not None else None,
            seed=seed,
            solve_budget_sec=float(budget) if budget is not None else None,
        )


@dataclass
class RepairResponse:
    """Output payload for repair mode including ripple diff and optional conflict."""

    event_id: str
    version: int | None
    feasible: bool
    plans: dict[str, PlanResult]
    best_flavor: str
    diff: RippleDiff | None
    conflict: ConflictReport | None
    elapsed_sec: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "version": self.version,
            "feasible": self.feasible,
            "plans": {k: v.to_dict() for k, v in self.plans.items()},
            "best_flavor": self.best_flavor,
            "diff": self.diff.to_dict() if self.diff is not None else None,
            "conflict": self.conflict.to_dict() if self.conflict is not None else None,
            "elapsed_sec": round(self.elapsed_sec, 4),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RepairResponse":
        best_flavor = _require_str(data, "best_flavor")
        if best_flavor not in FLAVORS:
            raise ValueError(f"Invalid best_flavor: {best_flavor!r}")
        plans_raw = data.get("plans", {})
        if not isinstance(plans_raw, dict):
            raise ValueError("Field 'plans' must be a dict")
        version = data.get("version")
        if version is not None and (isinstance(version, bool) or not isinstance(version, int)):
            raise ValueError("Field 'version' must be an int or null")
        diff_raw = data.get("diff")
        conflict_raw = data.get("conflict")
        return cls(
            event_id=_require_str(data, "event_id"),
            version=version,
            feasible=_require_bool(data, "feasible", False),
            plans={k: PlanResult.from_dict(v) for k, v in plans_raw.items()},
            best_flavor=best_flavor,
            diff=RippleDiff.from_dict(diff_raw) if diff_raw is not None else None,
            conflict=ConflictReport.from_dict(conflict_raw) if conflict_raw is not None else None,
            elapsed_sec=_require_num(data, "elapsed_sec"),
        )


def validate_guest_dict(data: dict[str, Any]) -> Guest:
    return Guest.from_dict(data)


def validate_table_dict(data: dict[str, Any]) -> Table:
    return Table.from_dict(data)


def validate_venue_dict(data: dict[str, Any]) -> Venue:
    return Venue.from_dict(data)


def validate_plan_dict(data: dict[str, Any]) -> PlanResult:
    return PlanResult.from_dict(data)


def validate_repair_request_dict(data: dict[str, Any]) -> RepairRequest:
    return RepairRequest.from_dict(data)


def validate_repair_response_dict(data: dict[str, Any]) -> RepairResponse:
    return RepairResponse.from_dict(data)
