"""Step Functions ValidateInput Lambda handler."""

from __future__ import annotations

import json
from typing import Any

from functions.shared import get_latest_plan, query_event_partition, update_run_status
from solver.models import Guest, HallConfig, Rule, Table
from solver.precheck import run_prechecks


class PrecheckInfeasibleError(Exception):
    """Raised when deterministic feasibility prechecks fail."""


def lambda_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    """Load event data from DynamoDB, validate feasibility, and prepare solver payload."""
    event_id = str(event["eventId"])
    run_id = str(event["runId"])
    mode = str(event.get("mode", "solve"))
    nl_rules = list(event.get("nlRules") or [])

    update_run_status(event_id, run_id, status="RUNNING", current_step="ValidateInput")

    items = query_event_partition(event_id)
    meta = next((item for item in items if item["SK"] == "META"), None)
    if not meta:
        raise ValueError(f"Event '{event_id}' not found.")

    guest_items = [item for item in items if item["SK"].startswith("GUEST#")]
    rule_items = [item for item in items if item["SK"].startswith("RULE#")]

    hall_raw = dict(meta.get("hall") or {})
    tables_raw = list(meta.get("tables") or [])
    guests_raw = [
        {
            "id": g.get("guestId") or g["SK"].replace("GUEST#", "", 1),
            "name": g.get("name", ""),
            "family_id": g.get("family_id", ""),
            "age_band": g.get("age_band", "adult"),
            "wheelchair": bool(g.get("wheelchair", False)),
            "warm_priority": bool(g.get("warm_priority", False)),
            "vip": bool(g.get("vip", False)),
            "side": g.get("side", "neutral"),
        }
        for g in guest_items
    ]

    structured_rules_raw: list[dict[str, Any]] = []
    for r in rule_items:
        if r.get("type") == "natural_language":
            text = str(r.get("description") or r.get("nl_text") or "").strip()
            if text:
                nl_rules.append(text)
            continue
        structured_rules_raw.append(
            {
                "id": r.get("ruleId") or r["SK"].replace("RULE#", "", 1),
                "type": r.get("type"),
                "guest_ids": list(r.get("guest_ids") or []),
                "hard": bool(r.get("hard", True)),
                "weight": int(r.get("weight", 50)),
                "zone": r.get("zone"),
                "description": r.get("description", ""),
            }
        )

    # Parse domain models & run deterministic prechecks
    hall = HallConfig.from_dict(hall_raw)
    tables = [Table.from_dict(t) for t in tables_raw]
    guests = [Guest.from_dict(g) for g in guests_raw]
    rules = [Rule.from_dict(r) for r in structured_rules_raw]

    reasons = run_prechecks(guests, tables, rules, hall)
    if reasons:
        raise PrecheckInfeasibleError(json.dumps({"reasons": reasons}))

    latest_plan = get_latest_plan(event_id)
    next_version = int(latest_plan["version"]) + 1 if latest_plan else 1
    previous_assignments = (
        dict(latest_plan.get("assignments") or {})
        if (mode == "rsvp" and latest_plan)
        else {}
    )

    return {
        "eventId": event_id,
        "runId": run_id,
        "mode": mode,
        "nextVersion": next_version,
        "hasNlRules": len(nl_rules) > 0,
        "nlRules": nl_rules,
        "notificationEmail": str(meta.get("notificationEmail") or ""),
        "previousAssignments": previous_assignments,
        "hall": hall_raw,
        "tables": tables_raw,
        "guests": guests_raw,
        "rules": structured_rules_raw,
    }
