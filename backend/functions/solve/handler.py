"""Step Functions SolveSeating Lambda handler (container image with OR-Tools CP-SAT)."""

from __future__ import annotations

import json
import logging
from typing import Any

from functions.shared import update_run_status
from solver.models import Guest, HallConfig, Rule, SolveRequest, Table

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


class SolveInfeasibleError(Exception):
    """Raised when no feasible seating plan exists."""


def lambda_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    """Solve the wedding seating problem using OR-Tools CP-SAT (or heuristic fallback)."""
    event_id = str(event["eventId"])
    run_id = str(event["runId"])
    mode = str(event.get("mode", "solve"))

    update_run_status(event_id, run_id, status="RUNNING", current_step="SolveSeating")

    hall = HallConfig.from_dict(event.get("hall"))
    tables = [Table.from_dict(t) for t in (event.get("tables") or [])]
    guests = [Guest.from_dict(g) for g in (event.get("guests") or [])]
    rules = [Rule.from_dict(r) for r in (event.get("rules") or [])]
    prev = dict(event.get("previousAssignments") or {}) or None

    time_limit = 12.0 if mode == "rsvp" else 20.0
    req = SolveRequest(
        guests=guests,
        tables=tables,
        rules=rules,
        hall=hall,
        previous_assignments=prev,
        time_limit_seconds=time_limit,
    )

    try:
        from solver.cpsat_model import solve_with_cpsat

        result = solve_with_cpsat(req)
    except ImportError:
        logger.warning("OR-Tools unavailable; falling back to pure-Python heuristic solver.")
        from solver.heuristic import solve_with_heuristic

        result = solve_with_heuristic(req)

    logger.info(
        "SolveSeating complete: eventId=%s runId=%s engine=%s status=%s feasible=%s "
        "solveTimeMs=%s moved=%s stats=%s",
        event_id,
        run_id,
        result.solver_engine,
        result.status,
        result.feasible,
        result.solve_time_ms,
        result.moved_count,
        json.dumps(result.stats),
    )

    if not result.feasible:
        raise SolveInfeasibleError(json.dumps({"reasons": result.reasons}))

    out = dict(event)
    out["assignments"] = result.assignments
    out["solveTimeMs"] = result.solve_time_ms
    out["solverEngine"] = result.solver_engine
    out["solverStatus"] = result.status
    out["solverStats"] = result.stats
    return out
