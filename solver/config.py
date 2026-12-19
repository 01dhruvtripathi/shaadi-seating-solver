"""Single source of truth for warmth physics, constraints, flavors, and SA budgets.

Pure Python stdlib only. Compatible with Python 3.10-3.12.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


FLAVOR_LABELS: dict[str, str] = {
    "comfort": "Comfort-first",
    "family": "Family-together-first",
    "fewest_changes": "Fewest-changes",
}

DEFAULT_SEEDS: tuple[int, ...] = (101, 202, 303, 404, 505)


@dataclass(frozen=True)
class WarmthConfig:
    """Physical warmth model constants: sum(w/(1+d^2)) heaters - doors/windows."""

    heater_weight: float = 10.0
    door_weight: float = 6.0
    window_weight: float = 3.5
    warm_threshold: float = 0.45
    draughty_threshold: float = -0.25
    default_width_m: float = 24.0
    default_height_m: float = 18.0


@dataclass(frozen=True)
class HardPenalties:
    """Huge penalties so zero hard violations always dominates soft costs."""

    capacity: float = 100_000.0
    feud: float = 200_000.0
    elder_draughty: float = 150_000.0
    wheelchair_inaccessible: float = 200_000.0
    wheelchair_over_limit: float = 200_000.0
    minor_without_guardian: float = 250_000.0
    frozen_moved: float = 500_000.0


@dataclass(frozen=True)
class SoftWeights:
    """Base soft objective weights (lower cost is better)."""

    family_split: float = 28.0
    elder_warmth_miss: float = 42.0
    elder_cold_rank: float = 10.0
    side_imbalance: float = 4.5
    diet_split: float = 2.0
    friend_split: float = 6.0
    move_penalty: float = 85.0


@dataclass(frozen=True)
class FlavorMultipliers:
    """Per-flavor scaling of base soft weights."""

    family_split: float = 1.0
    elder_warmth_miss: float = 1.0
    elder_cold_rank: float = 1.0
    side_imbalance: float = 1.0
    diet_split: float = 1.0
    friend_split: float = 1.0
    move_penalty: float = 1.0


@dataclass(frozen=True)
class SolverConfig:
    """Top-level immutable solver configuration.

    Amendment #1: API Gateway HTTP API hard limit is 30s.
    Default solve budget is 9.0s total per Solve Lambda (3.0s per flavor).
    """

    warmth: WarmthConfig = field(default_factory=WarmthConfig)
    hard: HardPenalties = field(default_factory=HardPenalties)
    soft: SoftWeights = field(default_factory=SoftWeights)
    flavors: dict[str, FlavorMultipliers] = field(
        default_factory=lambda: {
            "comfort": FlavorMultipliers(
                family_split=0.7,
                elder_warmth_miss=2.6,
                elder_cold_rank=2.5,
                side_imbalance=0.8,
                diet_split=1.3,
                friend_split=0.7,
                move_penalty=0.8,
            ),
            "family": FlavorMultipliers(
                family_split=3.0,
                elder_warmth_miss=1.0,
                elder_cold_rank=0.9,
                side_imbalance=1.1,
                diet_split=0.9,
                friend_split=2.4,
                move_penalty=0.7,
            ),
            "fewest_changes": FlavorMultipliers(
                family_split=1.1,
                elder_warmth_miss=1.1,
                elder_cold_rank=1.0,
                side_imbalance=0.9,
                diet_split=0.8,
                friend_split=1.0,
                move_penalty=6.5,
            ),
        }
    )
    solve_budget_sec: float = 9.0
    per_flavor_budget_sec: float = 3.0
    seeds: tuple[int, ...] = DEFAULT_SEEDS
    max_wheelchairs_per_table: int = 2
    wheelchair_extra_seats: int = 1
    elder_age_threshold: int = 70
    minor_age_threshold: int = 18
    sa_initial_temp: float = 400.0
    sa_min_temp: float = 0.25
    sa_reheat_hard_temp: float = 2000.0
    prob_move_guest: float = 0.45
    prob_swap_guests: float = 0.35
    prob_move_family: float = 0.20
    repair_max_moves_family_5: int = 12
    repair_default_move_penalty: float = 180.0
    repair_fewest_changes_multiplier: float = 8.0

    def effective_weights(
        self,
        flavor: str,
        move_penalty_override: float | None = None,
        repair_mode: bool = False,
    ) -> SoftWeights:
        """Return effective SoftWeights for a given flavor and mode."""
        if flavor not in self.flavors:
            raise ValueError(f"Unknown flavor: {flavor!r}")
        mult = self.flavors[flavor]
        base_move = (
            move_penalty_override
            if move_penalty_override is not None
            else (
                self.repair_default_move_penalty
                if repair_mode
                else self.soft.move_penalty
            )
        )
        move_mult = (
            self.repair_fewest_changes_multiplier
            if (repair_mode and flavor == "fewest_changes")
            else mult.move_penalty
        )
        return SoftWeights(
            family_split=self.soft.family_split * mult.family_split,
            elder_warmth_miss=self.soft.elder_warmth_miss * mult.elder_warmth_miss,
            elder_cold_rank=self.soft.elder_cold_rank * mult.elder_cold_rank,
            side_imbalance=self.soft.side_imbalance * mult.side_imbalance,
            diet_split=self.soft.diet_split * mult.diet_split,
            friend_split=self.soft.friend_split * mult.friend_split,
            move_penalty=base_move * move_mult,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "warmth": dict(self.warmth.__dict__),
            "hard": dict(self.hard.__dict__),
            "soft": dict(self.soft.__dict__),
            "flavors": {k: dict(v.__dict__) for k, v in self.flavors.items()},
            "solve_budget_sec": self.solve_budget_sec,
            "per_flavor_budget_sec": self.per_flavor_budget_sec,
            "seeds": list(self.seeds),
            "max_wheelchairs_per_table": self.max_wheelchairs_per_table,
            "wheelchair_extra_seats": self.wheelchair_extra_seats,
            "elder_age_threshold": self.elder_age_threshold,
            "minor_age_threshold": self.minor_age_threshold,
            "sa_initial_temp": self.sa_initial_temp,
            "sa_min_temp": self.sa_min_temp,
            "prob_move_guest": self.prob_move_guest,
            "prob_swap_guests": self.prob_swap_guests,
            "prob_move_family": self.prob_move_family,
            "repair_max_moves_family_5": self.repair_max_moves_family_5,
            "repair_default_move_penalty": self.repair_default_move_penalty,
            "repair_fewest_changes_multiplier": self.repair_fewest_changes_multiplier,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SolverConfig":
        if not data:
            return cls()
        warmth = WarmthConfig(**data.get("warmth", {}))
        hard = HardPenalties(**data.get("hard", {}))
        soft = SoftWeights(**data.get("soft", {}))
        flavors_raw = data.get("flavors")
        if flavors_raw:
            flavors = {k: FlavorMultipliers(**v) for k, v in flavors_raw.items()}
        else:
            flavors = cls().flavors
        seeds_raw = data.get("seeds", DEFAULT_SEEDS)
        return cls(
            warmth=warmth,
            hard=hard,
            soft=soft,
            flavors=flavors,
            solve_budget_sec=float(data.get("solve_budget_sec", 9.0)),
            per_flavor_budget_sec=float(data.get("per_flavor_budget_sec", 3.0)),
            seeds=tuple(int(s) for s in seeds_raw),
            max_wheelchairs_per_table=int(data.get("max_wheelchairs_per_table", 2)),
            wheelchair_extra_seats=int(data.get("wheelchair_extra_seats", 1)),
            elder_age_threshold=int(data.get("elder_age_threshold", 70)),
            minor_age_threshold=int(data.get("minor_age_threshold", 18)),
            sa_initial_temp=float(data.get("sa_initial_temp", 400.0)),
            sa_min_temp=float(data.get("sa_min_temp", 0.25)),
            sa_reheat_hard_temp=float(data.get("sa_reheat_hard_temp", 2000.0)),
            prob_move_guest=float(data.get("prob_move_guest", 0.45)),
            prob_swap_guests=float(data.get("prob_swap_guests", 0.35)),
            prob_move_family=float(data.get("prob_move_family", 0.20)),
            repair_max_moves_family_5=int(data.get("repair_max_moves_family_5", 12)),
            repair_default_move_penalty=float(
                data.get("repair_default_move_penalty", 180.0)
            ),
            repair_fewest_changes_multiplier=float(
                data.get("repair_fewest_changes_multiplier", 8.0)
            ),
        )


DEFAULT_CONFIG = SolverConfig()
