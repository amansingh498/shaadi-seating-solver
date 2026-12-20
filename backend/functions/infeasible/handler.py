"""Step Functions InfeasibleReport Lambda handler."""

from __future__ import annotations

import json
from typing import Any

from functions.shared import update_run_status, utc_now_iso


def _extract_reasons(error_info: dict[str, Any] | None) -> list[str]:
    if not error_info:
        return ["Seating plan generation failed unexpectedly."]
    cause_raw = error_info.get("Cause") or ""
    try:
        cause_obj = json.loads(cause_raw)
        # Step Functions Lambda errors wrap Python exception message inside errorMessage
        err_msg = cause_obj.get("errorMessage", cause_raw)
        if isinstance(err_msg, str):
            try:
                inner = json.loads(err_msg)
                if isinstance(inner, dict) and isinstance(inner.get("reasons"), list):
                    return [str(r) for r in inner["reasons"]]
            except json.JSONDecodeError:
                return [err_msg]
    except json.JSONDecodeError:
        pass
    return [str(cause_raw) or str(error_info.get("Error") or "Infeasible constraints")]


def lambda_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    """Persist human-readable failure reasons on RUN#<runId> before transitioning to FailWithReport."""
    event_id = str(event["eventId"])
    run_id = str(event["runId"])
    reasons = _extract_reasons(event.get("errorInfo"))

    update_run_status(
        event_id,
        run_id,
        status="FAILED",
        current_step="InfeasibleReport",
        extra={"reasons": reasons, "completedAt": utc_now_iso()},
    )
    return {
        "eventId": event_id,
        "runId": run_id,
        "status": "FAILED",
        "reasons": reasons,
    }
