"""Data models and JSON serialization helpers for the seating solver."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

AgeBand = Literal["child", "adult", "senior"]
ZoneTag = Literal["warm", "draughty", "accessible", "vip"]
RuleType = Literal["must_separate", "must_together", "prefer_together", "prefer_zone"]

VALID_AGE_BANDS = {"child", "adult", "senior"}
VALID_RULE_TYPES = {"must_separate", "must_together", "prefer_together", "prefer_zone"}


@dataclass(frozen=True)
class Guest:
    """Represents a wedding guest and seating constraints."""

    id: str
    name: str
    family_id: str
    age_band: AgeBand = "adult"
    wheelchair: bool = False
    warm_priority: bool = False
    vip: bool = False
    side: str = "neutral"

    @property
    def seat_cost(self) -> int:
        """Wheelchair users consume 2 seats for aisle and turning clearance."""
        return 2 if self.wheelchair else 1

    @property
    def no_draught(self) -> bool:
        """Seniors and children must never be placed at draughty tables."""
        return self.age_band in ("senior", "child")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Guest:
        """Parse a guest dictionary into a validated Guest dataclass."""
        needs = set(data.get("needs") or [])
        age_band = str(data.get("age_band", "adult")).lower()
        if age_band not in VALID_AGE_BANDS:
            raise ValueError(f"Invalid age_band '{age_band}' for guest '{data.get('id')}'")
        return cls(
            id=str(data["id"]),
            name=str(data.get("name") or data["id"]),
            family_id=str(data.get("family_id") or data.get("household_id") or f"solo_{data['id']}"),
            age_band=age_band,  # type: ignore[arg-type]
            wheelchair=bool(data.get("wheelchair", False) or ("wheelchair" in needs)),
            warm_priority=bool(
                data.get("warm_priority", False)
                or ("warm_priority" in needs)
                or age_band in ("senior", "child")
            ),
            vip=bool(data.get("vip", False)),
            side=str(data.get("side", "neutral")),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize guest to JSON-friendly dictionary."""
        needs = []
        if self.wheelchair:
            needs.append("wheelchair")
        if self.warm_priority:
            needs.append("warm_priority")
        return {
            "id": self.id,
            "name": self.name,
            "family_id": self.family_id,
            "age_band": self.age_band,
            "wheelchair": self.wheelchair,
            "warm_priority": self.warm_priority,
            "needs": needs,
            "vip": self.vip,
            "side": self.side,
        }


@dataclass(frozen=True)
class Table:
    """Represents a banquet table with physical coordinates and zone tags."""

    id: str
    label: str
    capacity: int
    x: float
    y: float
    zones: tuple[str, ...] = ()
    warmth_score: int = 50
    vip_score: int = 50

    @property
    def is_warm(self) -> bool:
        return "warm" in self.zones

    @property
    def is_draughty(self) -> bool:
        return "draughty" in self.zones

    @property
    def is_accessible(self) -> bool:
        return "accessible" in self.zones

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Table:
        """Parse a table dictionary into a validated Table dataclass."""
        capacity = int(data["capacity"])
        if capacity <= 0:
            raise ValueError(f"Table '{data.get('id')}' capacity must be positive")
        zones = tuple(str(z).lower() for z in (data.get("zones") or []))
        default_warmth = 90 if "warm" in zones else (10 if "draughty" in zones else 50)
        return cls(
            id=str(data["id"]),
            label=str(data.get("label") or data["id"]),
            capacity=capacity,
            x=float(data["x"]),
            y=float(data["y"]),
            zones=zones,
            warmth_score=int(data.get("warmth_score", default_warmth)),
            vip_score=int(data.get("vip_score", 85 if "vip" in zones else 50)),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize table to JSON-friendly dictionary."""
        return {
            "id": self.id,
            "label": self.label,
            "capacity": self.capacity,
            "x": self.x,
            "y": self.y,
            "zones": list(self.zones),
            "warmth_score": self.warmth_score,
            "vip_score": self.vip_score,
        }


@dataclass(frozen=True)
class Rule:
    """Represents a hard or soft seating rule."""

    id: str
    type: RuleType
    guest_ids: tuple[str, ...]
    hard: bool = True
    weight: int = 50
    zone: str | None = None
    description: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Rule:
        """Parse a rule dictionary into a validated Rule dataclass."""
        rtype = str(data["type"]).lower()
        if rtype not in VALID_RULE_TYPES:
            raise ValueError(f"Unsupported rule type '{rtype}'")
        default_hard = rtype in ("must_separate", "must_together")
        return cls(
            id=str(data.get("id") or f"rule_{rtype}"),
            type=rtype,  # type: ignore[arg-type]
            guest_ids=tuple(str(g) for g in (data.get("guest_ids") or [])),
            hard=bool(data.get("hard", default_hard)),
            weight=int(data.get("weight", 50)),
            zone=str(data["zone"]).lower() if data.get("zone") else None,
            description=str(data.get("description") or ""),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize rule to JSON-friendly dictionary."""
        return {
            "id": self.id,
            "type": self.type,
            "guest_ids": list(self.guest_ids),
            "hard": self.hard,
            "weight": self.weight,
            "zone": self.zone,
            "description": self.description,
        }


@dataclass(frozen=True)
class HallConfig:
    """Hall geometry and solver configuration parameters."""

    width: float = 28.0
    height: float = 18.0
    min_separation_distance: float = 5.0
    heaters: tuple[dict[str, Any], ...] = ()
    doors: tuple[dict[str, Any], ...] = ()
    stage: dict[str, Any] = field(default_factory=lambda: {"x": 14.0, "y": 1.6, "label": "Mandap / Stage"})

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> HallConfig:
        if not data:
            return cls()
        return cls(
            width=float(data.get("width", 28.0)),
            height=float(data.get("height", 18.0)),
            min_separation_distance=float(data.get("min_separation_distance", 5.0)),
            heaters=tuple(data.get("heaters") or ()),
            doors=tuple(data.get("doors") or ()),
            stage=dict(data.get("stage") or {"x": 14.0, "y": 1.6, "label": "Mandap / Stage"}),
        )


@dataclass
class SolveRequest:
    """Complete input payload to the seating solver."""

    guests: list[Guest]
    tables: list[Table]
    rules: list[Rule] = field(default_factory=list)
    hall: HallConfig = field(default_factory=HallConfig)
    previous_assignments: dict[str, str] | None = None
    time_limit_seconds: float = 20.0
    stability_weight: int = 1200


@dataclass
class VerificationReport:
    """Output of the independent plan verifier."""

    valid: bool
    hard_violations: int
    violations: list[str]
    soft_satisfaction_pct: float
    warm_priority_score: float
    moved_count: int
    moved: list[dict[str, str]]


@dataclass
class SolveResult:
    """Output returned by the CP-SAT or heuristic solver."""

    feasible: bool
    assignments: dict[str, str]
    status: str
    solve_time_ms: int
    solver_engine: str
    reasons: list[str] = field(default_factory=list)
    objective_value: float = 0.0
    moved_count: int = 0
    stats: dict[str, Any] = field(default_factory=dict)
