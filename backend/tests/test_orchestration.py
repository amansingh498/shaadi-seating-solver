"""End-to-end orchestration tests for Lambda handlers using in-memory AWS stubs."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import sys
import types
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))


def _install_boto3_stubs() -> dict[str, dict[str, Any]]:
    """Install lightweight boto3 + DynamoDB stubs into sys.modules for local testing."""
    store: dict[str, dict[str, Any]] = {}
    started_executions: list[dict[str, Any]] = []

    class FakeCondition:
        def __init__(self, fn):
            self.fn = fn

        def __and__(self, other):
            return FakeCondition(lambda item: self.fn(item) and other.fn(item))

    class FakeKey:
        def __init__(self, name: str):
            self.name = name

        def eq(self, val: Any) -> FakeCondition:
            return FakeCondition(lambda item: item.get(self.name) == val)

        def begins_with(self, prefix: str) -> FakeCondition:
            return FakeCondition(lambda item: str(item.get(self.name, "")).startswith(prefix))

    class FakeBatchWriter:
        def __init__(self, tbl):
            self.tbl = tbl

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def put_item(self, Item: dict[str, Any]):
            self.tbl.put_item(Item=Item)

    class FakeTable:
        def put_item(self, Item: dict[str, Any]):
            key = f"{Item['PK']}|{Item['SK']}"
            store[key] = dict(Item)

        def batch_writer(self):
            return FakeBatchWriter(self)

        def query(self, **kwargs):
            kce = kwargs.get("KeyConditionExpression")
            items = [dict(v) for v in store.values() if (kce is None or kce.fn(v))]
            idx = kwargs.get("IndexName")
            if idx == "GSI1":
                items.sort(key=lambda x: str(x.get("GSI1SK", "")), reverse=kwargs.get("ScanIndexForward", True) is False)
            else:
                items.sort(key=lambda x: str(x.get("SK", "")), reverse=kwargs.get("ScanIndexForward", True) is False)
            limit = kwargs.get("Limit")
            if limit:
                items = items[:limit]
            return {"Items": items}

        def update_item(self, Key: dict[str, Any], UpdateExpression: str, ExpressionAttributeNames: dict[str, str], ExpressionAttributeValues: dict[str, Any]):
            k = f"{Key['PK']}|{Key['SK']}"
            item = store.setdefault(k, dict(Key))
            expr = UpdateExpression.replace("SET ", "", 1)
            for part in expr.split(","):
                lhs, rhs = [p.strip() for p in part.split("=", 1)]
                field = ExpressionAttributeNames.get(lhs, lhs)
                item[field] = ExpressionAttributeValues[rhs]

    class FakeDDBResource:
        def Table(self, _name: str):
            return FakeTable()

    class FakeSFNClient:
        def start_execution(self, stateMachineArn: str, name: str, input: str):
            arn = f"arn:aws:states:ap-south-1:123456789012:execution:Shaadi:{name}"
            started_executions.append({"arn": arn, "input": json.loads(input)})
            return {"executionArn": arn}

        def describe_execution(self, executionArn: str):
            return {"executionArn": executionArn, "status": "SUCCEEDED"}

        def get_execution_history(self, **_kwargs):
            return {"events": []}

    class FakeBedrockClient:
        def converse(self, **_kwargs):
            return {
                "output": {
                    "message": {
                        "content": [
                            {
                                "text": json.dumps(
                                    [
                                        {
                                            "type": "must_separate",
                                            "guest_ids": ["g003", "g005"],
                                            "hard": True,
                                            "weight": 100,
                                            "zone": None,
                                            "description": "Separate Chacha and Mama",
                                        }
                                    ]
                                )
                            }
                        ]
                    }
                }
            }

    boto3_mod = types.ModuleType("boto3")
    boto3_mod.resource = lambda svc, **_kw: FakeDDBResource()
    boto3_mod.client = lambda svc, **_kw: (
        FakeSFNClient() if svc == "stepfunctions" else FakeBedrockClient()
    )

    ddb_pkg = types.ModuleType("boto3.dynamodb")
    ddb_cond = types.ModuleType("boto3.dynamodb.conditions")
    ddb_cond.Key = FakeKey

    sys.modules["boto3"] = boto3_mod
    sys.modules["boto3.dynamodb"] = ddb_pkg
    sys.modules["boto3.dynamodb.conditions"] = ddb_cond

    return store


def test_full_lambda_pipeline_with_stubs() -> None:
    """Exercise API create -> Validate -> ParseRules -> Solve -> Verify -> Infeasible handler."""
    store = _install_boto3_stubs()
    from seed_sample import generate_sample_wedding
    from functions.api import handler as api_handler
    from functions.validate import handler as validate_handler
    from functions.parse_rules import handler as parse_handler
    from functions.solve import handler as solve_handler
    from functions.verify import handler as verify_handler
    from functions.infeasible import handler as infeasible_handler

    sample = generate_sample_wedding(total_guests=40, seed=7)
    create_resp = api_handler.lambda_handler(
        {
            "requestContext": {"http": {"method": "POST"}},
            "rawPath": "/events",
            "body": json.dumps(
                {
                    "eventId": "evt-test",
                    "name": "Test Winter Wedding",
                    "hall": sample["hall"],
                    "tables": sample["tables"],
                    "guests": sample["guests"],
                    "rules": [r for r in sample["rules"] if all(g in {x["id"] for x in sample["guests"]} for g in r["guest_ids"])],
                }
            ),
        },
        None,
    )
    assert create_resp["statusCode"] == 201

    # Start solve
    solve_api_resp = api_handler.lambda_handler(
        {
            "requestContext": {"http": {"method": "POST"}},
            "rawPath": "/events/evt-test/solve",
            "pathParameters": {"id": "evt-test"},
            "body": json.dumps({"nlRules": ["Keep Chacha Mahendra Singh and Mama Suresh Kapoor apart"]}),
        },
        None,
    )
    assert solve_api_resp["statusCode"] == 202
    run_id = json.loads(solve_api_resp["body"])["runId"]

    # Step 1: Validate
    val_out = validate_handler.lambda_handler(
        {"eventId": "evt-test", "runId": run_id, "mode": "solve", "nlRules": ["Keep Chacha and Mama apart"]},
        None,
    )
    assert val_out["hasNlRules"] is True

    # Step 2: Bedrock ParseRules (stubbed)
    parsed_out = parse_handler.lambda_handler(val_out, None)
    assert parsed_out["bedrockParsedCount"] == 1

    # Step 3: CP-SAT Solve
    solve_out = solve_handler.lambda_handler(parsed_out, None)
    assert len(solve_out["assignments"]) == 40

    # Step 4: Verify
    ver_out = verify_handler.lambda_handler(solve_out, None)
    assert ver_out["score"]["hard_violations"] == 0
    assert "dynamoPlanItem" in ver_out

    # Test InfeasibleReport extracts clean reasons
    inf_out = infeasible_handler.lambda_handler(
        {
            "eventId": "evt-test",
            "runId": run_id,
            "errorInfo": {
                "Error": "PrecheckInfeasibleError",
                "Cause": json.dumps({"errorMessage": json.dumps({"reasons": ["Need 2 more accessible seats"]})}),
            },
        },
        None,
    )
    assert inf_out["status"] == "FAILED"
    assert inf_out["reasons"] == ["Need 2 more accessible seats"]
    assert store[f"EVENT#evt-test|RUN#{run_id}"]["status"] == "FAILED"

    # Test CSV bulk import + late RSVP route
    csv_resp = api_handler.lambda_handler(
        {
            "requestContext": {"http": {"method": "POST"}},
            "rawPath": "/events/evt-test/guests",
            "pathParameters": {"id": "evt-test"},
            "body": json.dumps(
                {
                    "csv": "id,name,family_id,age_band,wheelchair,warm_priority,vip,side\n"
                           "g901,Guest CSV,FAM901,senior,true,true,false,bride\n"
                }
            ),
        },
        None,
    )
    assert csv_resp["statusCode"] == 201
    assert json.loads(csv_resp["body"])["imported"] == 1

