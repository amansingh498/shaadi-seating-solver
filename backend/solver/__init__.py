"""Shaadi Seating Solver domain models, prechecks, CP-SAT solver, verifier, and fallback heuristic."""

from .models import (
    AgeBand,
    Guest,
    HallConfig,
    Rule,
    RuleType,
    SolveRequest,
    SolveResult,
    Table,
    VerificationReport,
)
from .precheck import run_prechecks
from .verifier import verify_plan

__all__ = [
    "AgeBand",
    "Guest",
    "HallConfig",
    "Rule",
    "RuleType",
    "SolveRequest",
    "SolveResult",
    "Table",
    "VerificationReport",
    "run_prechecks",
    "verify_plan",
]
