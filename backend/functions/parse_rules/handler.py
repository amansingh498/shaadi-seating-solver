"""Amazon Bedrock Converse API parser for plain-English winter wedding rules."""

from __future__ import annotations

import json
import os
import re
from typing import Any

import boto3

from functions.shared import update_run_status
from solver.models import VALID_RULE_TYPES

BEDROCK_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "apac.amazon.nova-lite-v1:0")
BEDROCK_REGION = os.environ.get("BEDROCK_REGION") or os.environ.get("AWS_REGION", "ap-south-1")

_bedrock_client = None


def get_bedrock_client():
    """Return a cached Bedrock Runtime client."""
    global _bedrock_client
    if _bedrock_client is None:
        _bedrock_client = boto3.client("bedrock-runtime", region_name=BEDROCK_REGION)
    return _bedrock_client


def parse_nl_rules_with_bedrock(
    nl_rules: list[str],
    guests: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Convert natural-language seating instructions into validated structured rule dicts via Bedrock Converse."""
    if not nl_rules:
        return []

    guest_roster = [
        {
            "id": g["id"],
            "name": g["name"],
            "family_id": g.get("family_id"),
            "age_band": g.get("age_band", "adult"),
            "wheelchair": bool(g.get("wheelchair", False)),
        }
        for g in guests
    ]

    system_prompt = (
        "You convert Indian wedding seating requests written in plain English into a strict JSON array "
        "of constraint objects. Use ONLY the provided guest IDs. Allowed rule types: "
        "'must_separate', 'must_together', 'prefer_together', 'prefer_zone'. "
        "Allowed zones for 'prefer_zone': 'warm', 'accessible', 'vip'. "
        "Output ONLY valid JSON (an array of objects with keys: type, guest_ids, hard, weight, zone, description). "
        "If a phrase mentions 'warm' or 'heater', use type='prefer_zone' with zone='warm'. "
        "If it mentions 'different tables' or 'apart' or 'separate', use type='must_separate', hard=true."
    )

    user_prompt = (
        f"Guest roster (first {min(len(guest_roster), 120)} shown, prioritize exact name matches):\n"
        f"{json.dumps(guest_roster[:120])}\n\n"
        f"Plain-English requests to convert:\n{json.dumps(nl_rules)}\n\n"
        "Return ONLY a raw JSON array."
    )

    client = get_bedrock_client()
    response = client.converse(
        modelId=BEDROCK_MODEL_ID,
        system=[{"text": system_prompt}],
        messages=[{"role": "user", "content": [{"text": user_prompt}]}],
        inferenceConfig={"maxTokens": 800, "temperature": 0.0},
    )

    raw_text = "".join(
        block.get("text", "")
        for block in response.get("output", {}).get("message", {}).get("content", [])
        if "text" in block
    ).strip()

    # Strip optional markdown fences
    match = re.search(r"\[.*\]", raw_text, flags=re.DOTALL)
    if not match:
        raise ValueError(f"Bedrock response did not contain a JSON array: {raw_text[:200]}")

    parsed_items = json.loads(match.group(0))
    valid_ids = {str(g["id"]) for g in guests}
    name_to_id = {str(g["name"]).lower(): str(g["id"]) for g in guests}

    cleaned: list[dict[str, Any]] = []
    for idx, item in enumerate(parsed_items, start=1):
        rtype = str(item.get("type", "")).lower()
        if rtype not in VALID_RULE_TYPES:
            continue
        resolved_ids: list[str] = []
        for raw_gid in item.get("guest_ids") or []:
            s = str(raw_gid)
            if s in valid_ids:
                resolved_ids.append(s)
            elif s.lower() in name_to_id:
                resolved_ids.append(name_to_id[s.lower()])
        if not resolved_ids:
            continue
        if rtype in ("must_separate", "must_together", "prefer_together") and len(resolved_ids) < 2:
            continue
        zone = str(item["zone"]).lower() if item.get("zone") else None
        cleaned.append(
            {
                "id": f"NL_{idx:03d}",
                "type": rtype,
                "guest_ids": resolved_ids,
                "hard": bool(item.get("hard", rtype in ("must_separate", "must_together"))),
                "weight": int(item.get("weight", 80)),
                "zone": zone,
                "description": str(item.get("description") or f"Parsed via Bedrock ({rtype})"),
            }
        )
    return cleaned


def lambda_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    """Step Functions task to enrich event rules from natural-language text via Bedrock."""
    event_id = str(event["eventId"])
    run_id = str(event["runId"])
    update_run_status(event_id, run_id, status="RUNNING", current_step="ParseRulesWithBedrock")

    nl_rules = list(event.get("nlRules") or [])
    guests = list(event.get("guests") or [])
    existing_rules = list(event.get("rules") or [])

    parsed = parse_nl_rules_with_bedrock(nl_rules, guests)
    out = dict(event)
    out["rules"] = existing_rules + parsed
    out["bedrockParsedCount"] = len(parsed)
    return out
