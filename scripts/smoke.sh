#!/usr/bin/env bash
set -euo pipefail

# End-to-end smoke test against the deployed AWS HTTP API.
# Usage: API_URL="https://xxxx.execute-api.ap-south-1.amazonaws.com" bash scripts/smoke.sh

API_URL="${API_URL:?Set API_URL to the deployed API Gateway base URL (no trailing slash)}"

echo "1) Health check..."
curl -fsS "$API_URL/health" | grep -q '"ok": true' && echo "   OK"

echo "2) Create 400-guest sample event..."
EVENT_PAYLOAD=$(python -c '
import json, sys
sys.path.insert(0, "scripts")
from seed_sample import generate_sample_wedding
s = generate_sample_wedding(400, 2026)
print(json.dumps({
    "name": s["name"],
    "hall": s["hall"],
    "tables": s["tables"],
    "guests": s["guests"],
    "rules": s["rules"]
}))
')

CREATE_RES=$(curl -fsS -X POST "$API_URL/events" -H "Content-Type: application/json" -d "$EVENT_PAYLOAD")
EVENT_ID=$(echo "$CREATE_RES" | python -c 'import json,sys; print(json.load(sys.stdin)["eventId"])')
echo "   Created eventId=$EVENT_ID"

echo "3) Start Step Functions solve..."
SOLVE_RES=$(curl -fsS -X POST "$API_URL/events/$EVENT_ID/solve" -H "Content-Type: application/json" -d '{}')
RUN_ID=$(echo "$SOLVE_RES" | python -c 'import json,sys; print(json.load(sys.stdin)["runId"])')
echo "   Started runId=$RUN_ID"

poll_run() {
  local rid="$1"
  for i in $(seq 1 40); do
    RES=$(curl -fsS "$API_URL/runs/$rid")
    STATUS=$(echo "$RES" | python -c 'import json,sys; print(json.load(sys.stdin)["status"])')
    STEP=$(echo "$RES" | python -c 'import json,sys; print(json.load(sys.stdin).get("currentStep",""))')
    echo "   poll #$i: status=$STATUS step=$STEP"
    if [ "$STATUS" = "SUCCEEDED" ]; then
      return 0
    elif [ "$STATUS" = "FAILED" ]; then
      echo "$RES"
      return 1
    fi
    sleep 2
  done
  echo "Timed out waiting for run $rid"
  return 1
}

poll_run "$RUN_ID"

echo "4) Fetch Plan v1..."
PLAN1=$(curl -fsS "$API_URL/events/$EVENT_ID/plan")
echo "$PLAN1" | python -c '
import json, sys
p = json.load(sys.stdin)
assert p["score"]["hard_violations"] == 0, p
print("   Plan v1 verified: hard_violations=0, warm=", p["score"]["warm_priority_score"], "soft=", p["score"]["soft_satisfaction_pct"])
'

echo "5) Submit Late RSVP (5 guests)..."
RSVP_PAYLOAD=$(python -c '
import json, sys
sys.path.insert(0, "scripts")
from seed_sample import generate_sample_wedding
s = generate_sample_wedding(400, 2026)
print(json.dumps({"guests": s["late_rsvp_sample"]["guests"]}))
')

RSVP_RES=$(curl -fsS -X POST "$API_URL/events/$EVENT_ID/rsvp" -H "Content-Type: application/json" -d "$RSVP_PAYLOAD")
RUN2_ID=$(echo "$RSVP_RES" | python -c 'import json,sys; print(json.load(sys.stdin)["runId"])')
echo "   Started RSVP runId=$RUN2_ID"

poll_run "$RUN2_ID"

echo "6) Fetch Plan v2 and assert minimal moves..."
PLAN2=$(curl -fsS "$API_URL/events/$EVENT_ID/plan")
echo "$PLAN2" | python -c '
import json, sys
p = json.load(sys.stdin)
assert p["score"]["hard_violations"] == 0, p
moved = p["diff"]["moved_count"]
assert moved <= 10, f"Too many moved: {moved}"
print(f"   Plan v{p[\"version\"]} verified: hard_violations=0, moved_count={moved}")
'

echo "SMOKE TEST PASSED!"
