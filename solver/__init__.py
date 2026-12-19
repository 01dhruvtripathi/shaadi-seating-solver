"""Shaadi Seating Solver — pure-Python stdlib optimization package."""

from solver.config import SolverConfig, DEFAULT_CONFIG
from solver.models import (
    Fixture,
    Venue,
    Guest,
    Table,
    Violation,
    CostBreakdown,
    GuestMove,
    RippleDiff,
    PlanResult,
    CompactPlanResult,
    ConflictItem,
    ConflictFix,
    ConflictReport,
    RepairRequest,
    RepairResponse,
)

__all__ = [
    "SolverConfig",
    "DEFAULT_CONFIG",
    "Fixture",
    "Venue",
    "Guest",
    "Table",
    "Violation",
    "CostBreakdown",
    "GuestMove",
    "RippleDiff",
    "PlanResult",
    "CompactPlanResult",
    "ConflictItem",
    "ConflictFix",
    "ConflictReport",
    "RepairRequest",
    "RepairResponse",
]
