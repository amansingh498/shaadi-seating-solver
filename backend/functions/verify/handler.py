"""Step Functions VerifyPlan Lambda handler (independent constraint verifier)."""

from __future__ import annotations

import json
import logging
from typing import Any

from functions.shared import build_ddb_wire_value, update_run_status, utc_now_iso
from solver.models import Guest, HallConfig, Rule, Table
from solver.verifier import verify_plan

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


class VerificationFailedError(Exception):
    """Raised when the independent verifier finds any hard constraint violation."""


def lambda_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    """Independently verify hard constraints and format plan item for Step Functions DynamoDB PutItem."""
    event_id = str(event["eventId"])
    run_id = str(event["runId"])
    version = int(event.get("nextVersion", 1))
    assignments = {str(k): str(v) for k, v in (event.get("assignments") or {}).items()}
    previous_assignments = {str(k): str(v) for k, v in (event.get("previousAssignments") or {}).items()} or None

    update_run_status(event_id, run_id, status="RUNNING", current_step="VerifyPlan")

    hall = HallConfig.from_dict(event.get("hall"))
    tables = [Table.from_dict(t) for t in (event.get("tables") or [])]
    guests = [Guest.from_dict(g) for g in (event.get("guests") or [])]
    rules = [Rule.from_dict(r) for r in (event.get("rules") or [])]

    report = verify_plan(
        guests=guests,
        tables=tables,
        rules=rules,
        assignments=assignments,
        hall=hall,
        previous_assignments=previous_assignments,
    )

    logger.info(
        "VerifyPlan result: eventId=%s runId=%s version=%s valid=%s hard_violations=%s "
        "warm=%s soft=%s moved=%s",
        event_id,
        run_id,
        version,
        report.valid,
        report.hard_violations,
        report.warm_priority_score,
        report.soft_satisfaction_pct,
        report.moved_count,
    )

    if not report.valid:
        raise VerificationFailedError(json.dumps({"reasons": report.violations}))

    completed_at = utc_now_iso()
    score = {
        "hard_violations": report.hard_violations,
        "soft_satisfaction_pct": report.soft_satisfaction_pct,
        "warm_priority_score": report.warm_priority_score,
        "moved_count": report.moved_count,
    }
    diff = {
        "moved": report.moved,
        "moved_count": report.moved_count,
    }

    plan_ddb_raw = {
        "PK": f"EVENT#{event_id}",
        "SK": f"PLAN#{version:06d}",
        "eventId": event_id,
        "version": version,
        "runId": run_id,
        "assignments": assignments,
        "score": score,
        "diff": diff,
        "solveTimeMs": int(event.get("solveTimeMs", 0)),
        "solverEngine": str(event.get("solverEngine", "cpsat")),
        "createdAt": completed_at,
    }
    dynamo_plan_item = {k: build_ddb_wire_value(v) for k, v in plan_ddb_raw.items()}

    notification_email = str(event.get("notificationEmail") or "").strip()
    topic_configured = bool(event.get("hasNotificationTopic", True))
    should_notify = bool(notification_email or topic_configured)

    sns_subject = f"Shaadi Seating Solver: Plan v{version} ready ({report.moved_count} guests moved)"
    sns_message = (
        f"Seating plan v{version} for event {event_id} is verified and saved.\n"
        f"- Hard violations: {report.hard_violations}\n"
        f"- Warm priority score: {report.warm_priority_score}%\n"
        f"- Soft satisfaction: {report.soft_satisfaction_pct}%\n"
        f"- Guests moved vs previous plan: {report.moved_count}\n"
        f"- Solve time: {event.get('solveTimeMs', 0)} ms ({event.get('solverEngine', 'cpsat')})\n"
    )

    return {
        "eventId": event_id,
        "runId": run_id,
        "version": version,
        "score": score,
        "diff": diff,
        "solveTimeMs": int(event.get("solveTimeMs", 0)),
        "solverEngine": str(event.get("solverEngine", "cpsat")),
        "completedAt": completed_at,
        "dynamoPlanItem": dynamo_plan_item,
        "shouldNotify": should_notify,
        "snsSubject": sns_subject,
        "snsMessage": sns_message,
    }
