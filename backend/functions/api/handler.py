"""HTTP API Lambda handler (API Gateway v2) for Shaadi Seating Solver."""

from __future__ import annotations

import csv
import io
import json
import os
import re
from typing import Any
import uuid

import boto3
from boto3.dynamodb.conditions import Key

from functions.shared import (
    from_ddb_compatible,
    get_latest_plan,
    get_table,
    query_event_partition,
    to_ddb_compatible,
    utc_now_iso,
)
from solver.models import Guest, Rule, Table

STATE_MACHINE_ARN = os.environ.get("STATE_MACHINE_ARN", "")
UPLOAD_BUCKET = os.environ.get("UPLOAD_BUCKET", "")
MAX_BODY_BYTES = 1_000_000
MAX_GUESTS_PER_EVENT = 1200

_sfn = None
_s3 = None
_textract = None


def _get_sfn():
    global _sfn
    if _sfn is None:
        _sfn = boto3.client("stepfunctions")
    return _sfn


def _get_s3():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3")
    return _s3


def _get_textract():
    global _textract
    if _textract is None:
        _textract = boto3.client("textract")
    return _textract


def _response(status_code: int, payload: Any) -> dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(payload),
    }


def _parse_body(event: dict[str, Any]) -> dict[str, Any]:
    raw = event.get("body") or ""
    if len(raw) > MAX_BODY_BYTES:
        raise ValueError("Request payload exceeds 1 MB limit.")
    if not raw:
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("JSON body must be an object.")
    return data


def _parse_guests_csv(csv_text: str) -> list[dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    guests: list[dict[str, Any]] = []
    for idx, row in enumerate(reader, start=1):
        norm = {str(k).strip().lower(): (str(v).strip() if v is not None else "") for k, v in row.items()}
        gid = norm.get("id") or f"g{idx:03d}"
        name = norm.get("name") or f"Guest {idx}"
        fam = norm.get("family_id") or norm.get("household_id") or norm.get("family") or f"FAM_{idx:03d}"
        age = norm.get("age_band") or norm.get("age") or "adult"
        wc_raw = norm.get("wheelchair", "").lower()
        warm_raw = norm.get("warm_priority", "").lower()
        vip_raw = norm.get("vip", "").lower()
        guests.append(
            Guest.from_dict(
                {
                    "id": gid,
                    "name": name,
                    "family_id": fam,
                    "age_band": age,
                    "wheelchair": wc_raw in ("true", "1", "yes", "y"),
                    "warm_priority": warm_raw in ("true", "1", "yes", "y"),
                    "vip": vip_raw in ("true", "1", "yes", "y"),
                    "side": norm.get("side") or "neutral",
                }
            ).to_dict()
        )
    return guests


def _write_guests(event_id: str, guests_data: list[dict[str, Any]]) -> int:
    table = get_table()
    validated = [Guest.from_dict(g).to_dict() for g in guests_data]
    if len(validated) > MAX_GUESTS_PER_EVENT:
        raise ValueError(f"Guest count exceeds maximum of {MAX_GUESTS_PER_EVENT}.")
    with table.batch_writer() as batch:
        for g in validated:
            batch.put_item(
                Item=to_ddb_compatible(
                    {
                        "PK": f"EVENT#{event_id}",
                        "SK": f"GUEST#{g['id']}",
                        "guestId": g["id"],
                        **{k: v for k, v in g.items() if k != "id"},
                    }
                )
            )
    return len(validated)


def _write_rules(event_id: str, rules_data: list[dict[str, Any]]) -> list[dict[str, Any]]:
    table = get_table()
    saved: list[dict[str, Any]] = []
    with table.batch_writer() as batch:
        for r in rules_data:
            if str(r.get("type", "")).lower() == "natural_language":
                rid = str(r.get("id") or f"NL_{uuid.uuid4().hex[:6]}")
                item = {
                    "PK": f"EVENT#{event_id}",
                    "SK": f"RULE#{rid}",
                    "ruleId": rid,
                    "type": "natural_language",
                    "description": str(r.get("description") or r.get("text") or ""),
                    "nl_text": str(r.get("nl_text") or r.get("text") or r.get("description") or ""),
                }
                batch.put_item(Item=item)
                saved.append({"id": rid, "type": "natural_language", "description": item["description"]})
            else:
                rule_obj = Rule.from_dict(r).to_dict()
                batch.put_item(
                    Item=to_ddb_compatible(
                        {
                            "PK": f"EVENT#{event_id}",
                            "SK": f"RULE#{rule_obj['id']}",
                            "ruleId": rule_obj["id"],
                            **{k: v for k, v in rule_obj.items() if k != "id"},
                        }
                    )
                )
                saved.append(rule_obj)
    return saved


def _start_workflow(event_id: str, mode: str, nl_rules: list[str] | None = None) -> dict[str, Any]:
    run_id = f"{event_id}-{uuid.uuid4().hex[:8]}"
    now = utc_now_iso()
    sfn_input = {
        "eventId": event_id,
        "runId": run_id,
        "mode": mode,
        "nlRules": nl_rules or [],
    }
    exec_resp = _get_sfn().start_execution(
        stateMachineArn=STATE_MACHINE_ARN,
        name=run_id,
        input=json.dumps(sfn_input),
    )
    execution_arn = exec_resp["executionArn"]

    get_table().put_item(
        Item=to_ddb_compatible(
            {
                "PK": f"EVENT#{event_id}",
                "SK": f"RUN#{run_id}",
                "GSI1PK": f"RUN#{run_id}",
                "GSI1SK": f"EVENT#{event_id}",
                "eventId": event_id,
                "runId": run_id,
                "mode": mode,
                "status": "RUNNING",
                "currentStep": "Queued",
                "executionArn": execution_arn,
                "createdAt": now,
                "updatedAt": now,
            }
        )
    )
    return {
        "runId": run_id,
        "eventId": event_id,
        "mode": mode,
        "status": "RUNNING",
        "executionArn": execution_arn,
    }


def _handle_create_event(body: dict[str, Any]) -> dict[str, Any]:
    event_id = str(body.get("eventId") or f"evt-{uuid.uuid4().hex[:8]}")
    name = str(body.get("name") or "Winter Wedding Reception")
    hall = dict(body.get("hall") or {"width": 28.0, "height": 18.0, "min_separation_distance": 5.5})
    tables_raw = list(body.get("tables") or [])
    if not tables_raw:
        raise ValueError("Hall layout must include at least one table.")
    validated_tables = [Table.from_dict(t).to_dict() for t in tables_raw]
    now = utc_now_iso()

    get_table().put_item(
        Item=to_ddb_compatible(
            {
                "PK": f"EVENT#{event_id}",
                "SK": "META",
                "GSI1PK": "EVENT_LIST",
                "GSI1SK": now,
                "eventId": event_id,
                "name": name,
                "hall": hall,
                "tables": validated_tables,
                "notificationEmail": str(body.get("notificationEmail") or ""),
                "createdAt": now,
                "updatedAt": now,
            }
        )
    )

    guest_count = 0
    if body.get("guests"):
        guest_count = _write_guests(event_id, list(body["guests"]))

    rules_saved: list[dict[str, Any]] = []
    if body.get("rules"):
        rules_saved = _write_rules(event_id, list(body["rules"]))

    return _response(
        201,
        {
            "eventId": event_id,
            "name": name,
            "tableCount": len(validated_tables),
            "guestCount": guest_count,
            "ruleCount": len(rules_saved),
        },
    )


def _handle_get_event(event_id: str) -> dict[str, Any]:
    items = query_event_partition(event_id)
    meta = next((i for i in items if i["SK"] == "META"), None)
    if not meta:
        return _response(404, {"error": f"Event '{event_id}' not found."})

    guests = [
        {"id": g.get("guestId") or g["SK"].replace("GUEST#", "", 1), **{k: v for k, v in g.items() if k not in ("PK", "SK", "guestId")}}
        for g in items
        if g["SK"].startswith("GUEST#")
    ]
    rules = [
        {"id": r.get("ruleId") or r["SK"].replace("RULE#", "", 1), **{k: v for k, v in r.items() if k not in ("PK", "SK", "ruleId")}}
        for r in items
        if r["SK"].startswith("RULE#")
    ]
    plans = [p for p in items if p["SK"].startswith("PLAN#")]
    latest_plan = max(plans, key=lambda p: int(p.get("version", 0))) if plans else None

    return _response(
        200,
        {
            "eventId": event_id,
            "name": meta.get("name"),
            "hall": meta.get("hall"),
            "tables": meta.get("tables", []),
            "guests": guests,
            "rules": rules,
            "plan": (
                {
                    "version": latest_plan["version"],
                    "assignments": latest_plan["assignments"],
                    "score": latest_plan["score"],
                    "diff": latest_plan["diff"],
                    "solveTimeMs": latest_plan.get("solveTimeMs"),
                    "solverEngine": latest_plan.get("solverEngine"),
                    "createdAt": latest_plan.get("createdAt"),
                }
                if latest_plan
                else None
            ),
        },
    )


def _handle_rules(event_id: str, body: dict[str, Any]) -> dict[str, Any]:
    if body.get("naturalLanguage"):
        nl_text = str(body["naturalLanguage"]).strip()
        if len(nl_text) > 500:
            return _response(400, {"error": "Natural-language rule must be 500 characters or fewer."})
        guest_items = query_event_partition(event_id, "GUEST#")
        guests = [
            {
                "id": g.get("guestId") or g["SK"].replace("GUEST#", "", 1),
                "name": g.get("name", ""),
                "family_id": g.get("family_id", ""),
                "age_band": g.get("age_band", "adult"),
                "wheelchair": bool(g.get("wheelchair", False)),
            }
            for g in guest_items
        ]
        if body.get("previewOnly"):
            from functions.parse_rules.handler import parse_nl_rules_with_bedrock

            parsed = parse_nl_rules_with_bedrock([nl_text], guests)
            return _response(200, {"parsedRules": parsed, "source": "bedrock"})

        # Save as unparsed natural_language rule so Step Functions ParseRulesWithBedrock handles it
        saved = _write_rules(event_id, [{"type": "natural_language", "description": nl_text, "nl_text": nl_text}])
        return _response(201, {"saved": saved})

    rules_list = list(body.get("rules") or [])
    if not rules_list:
        return _response(400, {"error": "Provide either 'rules' or 'naturalLanguage'."})
    saved = _write_rules(event_id, rules_list)
    return _response(201, {"saved": saved, "count": len(saved)})


def _handle_get_run(run_id: str) -> dict[str, Any]:
    resp = get_table().query(
        IndexName="GSI1",
        KeyConditionExpression=Key("GSI1PK").eq(f"RUN#{run_id}"),
        Limit=1,
    )
    items = resp.get("Items", [])
    if not items:
        return _response(404, {"error": f"Run '{run_id}' not found."})

    run_item = from_ddb_compatible(items[0])
    exec_arn = run_item.get("executionArn")
    steps_timeline: list[dict[str, Any]] = []

    if exec_arn:
        try:
            sfn = _get_sfn()
            desc = sfn.describe_execution(executionArn=exec_arn)
            sfn_status = desc.get("status")
            if sfn_status in ("FAILED", "TIMED_OUT", "ABORTED") and run_item.get("status") == "RUNNING":
                run_item["status"] = "FAILED"
            hist = sfn.get_execution_history(
                executionArn=exec_arn,
                maxResults=30,
                reverseOrder=True,
            )
            seen_states: set[str] = set()
            for ev in hist.get("events", []):
                ev_type = ev.get("type", "")
                if ev_type == "TaskStateEntered" or ev_type == "ChoiceStateEntered" or ev_type == "SucceedStateEntered" or ev_type == "FailStateEntered":
                    details = ev.get("stateEnteredEventDetails") or {}
                    name = details.get("name")
                    if name and name not in seen_states:
                        seen_states.add(name)
                        steps_timeline.append(
                            {"state": name, "timestamp": ev["timestamp"].isoformat()}
                        )
            steps_timeline.reverse()
        except Exception:
            pass

    return _response(
        200,
        {
            "runId": run_item["runId"],
            "eventId": run_item["eventId"],
            "mode": run_item.get("mode", "solve"),
            "status": run_item.get("status", "RUNNING"),
            "currentStep": run_item.get("currentStep", ""),
            "executionArn": exec_arn,
            "planVersion": run_item.get("planVersion"),
            "movedCount": run_item.get("movedCount"),
            "hardViolations": run_item.get("hardViolations"),
            "softSatisfactionPct": run_item.get("softSatisfactionPct"),
            "warmPriorityScore": run_item.get("warmPriorityScore"),
            "solveTimeMs": run_item.get("solveTimeMs"),
            "solverEngine": run_item.get("solverEngine"),
            "reasons": run_item.get("reasons", []),
            "steps": steps_timeline,
            "createdAt": run_item.get("createdAt"),
            "completedAt": run_item.get("completedAt"),
        },
    )


def _handle_upload_url(event_id: str, body: dict[str, Any]) -> dict[str, Any]:
    if not UPLOAD_BUCKET:
        return _response(503, {"error": "S3 upload bucket is not configured."})
    filename = re.sub(r"[^a-zA-Z0-9._-]", "_", str(body.get("filename") or "guests.pdf"))
    content_type = str(body.get("contentType") or "application/pdf")
    key = f"uploads/{event_id}/{uuid.uuid4().hex[:8]}-{filename}"
    url = _get_s3().generate_presigned_url(
        "put_object",
        Params={"Bucket": UPLOAD_BUCKET, "Key": key, "ContentType": content_type},
        ExpiresIn=300,
    )
    return _response(200, {"uploadUrl": url, "key": key, "bucket": UPLOAD_BUCKET})


def _handle_extract_guests(event_id: str, body: dict[str, Any]) -> dict[str, Any]:
    if not UPLOAD_BUCKET:
        return _response(503, {"error": "S3 upload bucket is not configured."})
    key = str(body.get("key") or "")
    if not key.startswith(f"uploads/{event_id}/"):
        return _response(400, {"error": "Invalid S3 object key for this event."})

    resp = _get_textract().detect_document_text(
        Document={"S3Object": {"Bucket": UPLOAD_BUCKET, "Name": key}}
    )
    lines = [
        block["Text"].strip()
        for block in resp.get("Blocks", [])
        if block.get("BlockType") == "LINE" and block.get("Text")
    ]
    extracted: list[dict[str, Any]] = []
    for idx, line in enumerate(lines, start=1):
        # Skip likely header lines
        if idx == 1 and ("name" in line.lower() or "guest" in line.lower()):
            continue
        parts = [p.strip() for p in re.split(r"[,|\t]+", line) if p.strip()]
        name = parts[0] if parts else line
        if len(name) < 2:
            continue
        lower = line.lower()
        age_band = "senior" if any(k in lower for k in ("senior", "dadi", "dada", "nana", "nani", "elder")) else (
            "child" if any(k in lower for k in ("child", "kid")) else "adult"
        )
        extracted.append(
            {
                "id": f"tx{idx:03d}",
                "name": name[:80],
                "family_id": parts[1] if len(parts) > 1 else f"TX_FAM_{(idx + 2) // 3:02d}",
                "age_band": age_band,
                "wheelchair": "wheelchair" in lower,
                "warm_priority": age_band in ("senior", "child") or "warm" in lower,
                "vip": "vip" in lower,
                "side": "neutral",
            }
        )
    return _response(200, {"extractedGuests": extracted, "rawLines": lines[:50]})


def lambda_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    """Route HTTP API v2 requests to event, guest, rule, solve, RSVP, plan, run, and upload handlers."""
    try:
        rc = event.get("requestContext", {}).get("http", {})
        method = rc.get("method", "GET").upper()
        raw_path = event.get("rawPath") or rc.get("path") or "/"
        path_params = event.get("pathParameters") or {}

        if method == "OPTIONS":
            return _response(204, {})

        if raw_path == "/health" and method == "GET":
            return _response(200, {"ok": True, "service": "shaadi-seating-solver"})

        if raw_path == "/events" and method == "GET":
            resp = get_table().query(
                IndexName="GSI1",
                KeyConditionExpression=Key("GSI1PK").eq("EVENT_LIST"),
                ScanIndexForward=False,
                Limit=20,
            )
            events = [
                {
                    "eventId": item["eventId"],
                    "name": item.get("name"),
                    "tableCount": len(item.get("tables") or []),
                    "createdAt": item.get("createdAt"),
                }
                for item in from_ddb_compatible(resp.get("Items", []))
            ]
            return _response(200, {"events": events})

        if raw_path == "/events" and method == "POST":
            return _handle_create_event(_parse_body(event))

        if re.fullmatch(r"/events/[^/]+", raw_path) and method == "GET":
            event_id = path_params.get("id") or raw_path.split("/")[2]
            return _handle_get_event(event_id)

        if re.fullmatch(r"/events/[^/]+/guests", raw_path) and method == "POST":
            event_id = path_params.get("id") or raw_path.split("/")[2]
            body = _parse_body(event)
            if body.get("csv"):
                guests_data = _parse_guests_csv(str(body["csv"]))
            else:
                guests_data = list(body.get("guests") or [])
            if not guests_data:
                return _response(400, {"error": "Provide non-empty 'guests' array or 'csv' string."})
            count = _write_guests(event_id, guests_data)
            return _response(201, {"eventId": event_id, "imported": count})

        if re.fullmatch(r"/events/[^/]+/rules", raw_path) and method == "POST":
            event_id = path_params.get("id") or raw_path.split("/")[2]
            return _handle_rules(event_id, _parse_body(event))

        if re.fullmatch(r"/events/[^/]+/solve", raw_path) and method == "POST":
            event_id = path_params.get("id") or raw_path.split("/")[2]
            body = _parse_body(event)
            nl_rules = [str(x).strip() for x in (body.get("nlRules") or []) if str(x).strip()]
            return _response(202, _start_workflow(event_id, mode="solve", nl_rules=nl_rules))

        if re.fullmatch(r"/events/[^/]+/rsvp", raw_path) and method == "POST":
            event_id = path_params.get("id") or raw_path.split("/")[2]
            body = _parse_body(event)
            new_guests = list(body.get("guests") or [])
            if not new_guests:
                return _response(400, {"error": "Provide 'guests' list for late RSVP family."})
            _write_guests(event_id, new_guests)
            if body.get("rules"):
                _write_rules(event_id, list(body["rules"]))
            run_info = _start_workflow(event_id, mode="rsvp")
            run_info["addedGuests"] = len(new_guests)
            return _response(202, run_info)

        if re.fullmatch(r"/events/[^/]+/plan", raw_path) and method == "GET":
            event_id = path_params.get("id") or raw_path.split("/")[2]
            plan = get_latest_plan(event_id)
            if not plan:
                return _response(404, {"error": "No seating plan generated yet."})
            return _response(
                200,
                {
                    "version": plan["version"],
                    "assignments": plan["assignments"],
                    "score": plan["score"],
                    "diff": plan["diff"],
                    "solveTimeMs": plan.get("solveTimeMs"),
                    "solverEngine": plan.get("solverEngine"),
                    "createdAt": plan.get("createdAt"),
                },
            )

        if re.fullmatch(r"/runs/[^/]+", raw_path) and method == "GET":
            run_id = path_params.get("runId") or raw_path.split("/")[2]
            return _handle_get_run(run_id)

        if re.fullmatch(r"/events/[^/]+/upload-url", raw_path) and method == "POST":
            event_id = path_params.get("id") or raw_path.split("/")[2]
            return _handle_upload_url(event_id, _parse_body(event))

        if re.fullmatch(r"/events/[^/]+/extract-guests", raw_path) and method == "POST":
            event_id = path_params.get("id") or raw_path.split("/")[2]
            return _handle_extract_guests(event_id, _parse_body(event))

        return _response(404, {"error": f"Route not found: {method} {raw_path}"})
    except ValueError as exc:
        return _response(400, {"error": str(exc)})
    except Exception as exc:
        return _response(500, {"error": f"Internal error: {exc}"})
