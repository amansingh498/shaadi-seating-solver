"""End-to-end smoke test against the deployed AWS HTTP API (Windows/cross-platform companion to smoke.sh)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from seed_sample import generate_sample_wedding


def http_json(method: str, url: str, payload: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{method} {url} failed ({err.code}): {body}") from err


def poll_run(api_url: str, run_id: str, timeout_s: int = 90) -> dict:
    deadline = time.time() + timeout_s
    attempt = 0
    while time.time() < deadline:
        attempt += 1
        _code, res = http_json("GET", f"{api_url}/runs/{run_id}")
        status = res.get("status")
        step = res.get("currentStep", "")
        print(f"   poll #{attempt}: status={status} step={step}")
        if status == "SUCCEEDED":
            return res
        if status == "FAILED":
            raise RuntimeError(f"Run {run_id} FAILED: {res.get('reasons')}")
        time.sleep(2)
    raise TimeoutError(f"Timed out waiting for run {run_id}")


def main() -> None:
    api_url = (sys.argv[1] if len(sys.argv) > 1 else os.environ.get("API_URL", "")).rstrip("/")
    if not api_url:
        raise SystemExit("Usage: python scripts/smoke.py <API_URL>")

    print("1) Health check...")
    code, health = http_json("GET", f"{api_url}/health")
    assert code == 200 and health.get("ok") is True, health
    print("   OK:", health)

    print("2) Create 400-guest sample event...")
    sample = generate_sample_wedding(total_guests=400, seed=2026)
    code, created = http_json(
        "POST",
        f"{api_url}/events",
        {
            "name": sample["name"],
            "hall": sample["hall"],
            "tables": sample["tables"],
            "guests": sample["guests"],
            "rules": sample["rules"],
        },
    )
    assert code == 201
    event_id = created["eventId"]
    print(f"   Created eventId={event_id} ({created['guestCount']} guests)")

    print("3) Start Step Functions solve...")
    code, solve_res = http_json("POST", f"{api_url}/events/{event_id}/solve", {})
    assert code == 202
    run1_id = solve_res["runId"]
    print(f"   Started runId={run1_id} arn={solve_res['executionArn']}")
    poll_run(api_url, run1_id)

    print("4) Fetch Plan v1...")
    _code, plan1 = http_json("GET", f"{api_url}/events/{event_id}/plan")
    assert plan1["score"]["hard_violations"] == 0, plan1
    print(
        f"   Plan v{plan1['version']} verified: hard_violations=0, "
        f"warm={plan1['score']['warm_priority_score']}%, soft={plan1['score']['soft_satisfaction_pct']}%"
    )

    print("5) Submit Late RSVP (5 guests)...")
    code, rsvp_res = http_json(
        "POST",
        f"{api_url}/events/{event_id}/rsvp",
        {"guests": sample["late_rsvp_sample"]["guests"]},
    )
    assert code == 202
    run2_id = rsvp_res["runId"]
    print(f"   Started RSVP runId={run2_id}")
    poll_run(api_url, run2_id)

    print("6) Fetch Plan v2 and assert minimal moves...")
    _code, plan2 = http_json("GET", f"{api_url}/events/{event_id}/plan")
    assert plan2["score"]["hard_violations"] == 0, plan2
    moved = plan2["diff"]["moved_count"]
    assert moved <= 10, f"Too many guests moved: {moved}"
    print(f"   Plan v{plan2['version']} verified: hard_violations=0, moved_count={moved}")
    print("SMOKE TEST PASSED!")


if __name__ == "__main__":
    main()
