"""Shared DynamoDB and domain serialization helpers for AWS Lambda handlers."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import json
import os
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key

TABLE_NAME = os.environ.get("TABLE_NAME", "ShaadiSeatingTable")

_dynamodb = None


def get_table():
    """Return a cached DynamoDB Table resource."""
    global _dynamodb
    if _dynamodb is None:
        _dynamodb = boto3.resource("dynamodb")
    return _dynamodb.Table(TABLE_NAME)


def utc_now_iso() -> str:
    """Return current UTC ISO-8601 timestamp string."""
    return datetime.now(timezone.utc).isoformat()


def to_ddb_compatible(obj: Any) -> Any:
    """Recursively convert floats into Decimals for boto3 DynamoDB resource writes."""
    if isinstance(obj, float):
        return Decimal(str(obj))
    if isinstance(obj, dict):
        return {k: to_ddb_compatible(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [to_ddb_compatible(v) for v in obj]
    return obj


def from_ddb_compatible(obj: Any) -> Any:
    """Recursively convert DynamoDB Decimals back into int/float for JSON serialization."""
    if isinstance(obj, Decimal):
        if obj % 1 == 0:
            return int(obj)
        return float(obj)
    if isinstance(obj, dict):
        return {k: from_ddb_compatible(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [from_ddb_compatible(v) for v in obj]
    return obj


def query_event_partition(event_id: str, sk_prefix: str | None = None) -> list[dict[str, Any]]:
    """Query items in EVENT#<eventId> partition, optionally filtered by SK prefix."""
    table = get_table()
    pk = f"EVENT#{event_id}"
    if sk_prefix:
        kce = Key("PK").eq(pk) & Key("SK").begins_with(sk_prefix)
    else:
        kce = Key("PK").eq(pk)

    items: list[dict[str, Any]] = []
    kwargs: dict[str, Any] = {"KeyConditionExpression": kce}
    while True:
        resp = table.query(**kwargs)
        items.extend(from_ddb_compatible(item) for item in resp.get("Items", []))
        last_key = resp.get("LastEvaluatedKey")
        if not last_key:
            break
        kwargs["ExclusiveStartKey"] = last_key
    return items


def get_latest_plan(event_id: str) -> dict[str, Any] | None:
    """Fetch the latest saved PLAN#<version> item for an event."""
    table = get_table()
    resp = table.query(
        KeyConditionExpression=Key("PK").eq(f"EVENT#{event_id}") & Key("SK").begins_with("PLAN#"),
        ScanIndexForward=False,
        Limit=1,
    )
    items = resp.get("Items", [])
    return from_ddb_compatible(items[0]) if items else None


def update_run_status(
    event_id: str,
    run_id: str,
    status: str,
    current_step: str,
    extra: dict[str, Any] | None = None,
) -> None:
    """Update RUN#<runId> status and step progress in DynamoDB."""
    table = get_table()
    expr_parts = ["#st = :st", "currentStep = :cs", "updatedAt = :ua"]
    attr_names = {"#st": "status"}
    attr_values: dict[str, Any] = {
        ":st": status,
        ":cs": current_step,
        ":ua": utc_now_iso(),
    }
    if extra:
        for idx, (k, v) in enumerate(extra.items()):
            placeholder_name = f"#k{idx}"
            placeholder_val = f":v{idx}"
            attr_names[placeholder_name] = k
            attr_values[placeholder_val] = to_ddb_compatible(v)
            expr_parts.append(f"{placeholder_name} = {placeholder_val}")

    table.update_item(
        Key={"PK": f"EVENT#{event_id}", "SK": f"RUN#{run_id}"},
        UpdateExpression="SET " + ", ".join(expr_parts),
        ExpressionAttributeNames=attr_names,
        ExpressionAttributeValues=attr_values,
    )


def build_ddb_wire_value(val: Any) -> dict[str, Any]:
    """Convert a Python primitive/dict/list into low-level DynamoDB AttributeValue JSON."""
    if val is None:
        return {"NULL": True}
    if isinstance(val, bool):
        return {"BOOL": val}
    if isinstance(val, (int, float, Decimal)):
        return {"N": str(val)}
    if isinstance(val, str):
        return {"S": val}
    if isinstance(val, list):
        return {"L": [build_ddb_wire_value(v) for v in val]}
    if isinstance(val, dict):
        return {"M": {str(k): build_ddb_wire_value(v) for k, v in val.items()}}
    return {"S": json.dumps(val)}
