# Shaadi Seating Solver

**Winter Wedding Seating Optimization on AWS** — built for **WeMakeDevs × AWS Winter Hacks 2026**.

- **Live App (AWS Amplify Hosting):** https://main.d3i18sc7mrym41.amplifyapp.com
- **Demo Video (YouTube):** https://www.youtube.com/watch?v=RNnAx_o5-2M
- **Backend Region:** `ap-south-1` (Mumbai)

Indian winter weddings seat 300–500+ guests across complex banquet halls: elders and children need tables near radiant heaters away from cold door draughts, wheelchair users require 2-seat aisle clearance at accessible tables, feuding relatives must stay separated across the floor, and every late RSVP family shouldn't force a manual Excel reshuffle that upsets already-seated guests.

## Core Capabilities

- **OR-Tools CP-SAT Solver (Container Lambda):** Models 400+ guests with exact seat capacity, 2-seat wheelchair clearance, zone restrictions (`warm`, `draughty`, `accessible`, `vip`), minimum floor separation distance, household grouping (with minimal-table splitting for oversized families), warm-table fairness, and late-RSVP stability (`AddHint` + move penalty).
- **Independent Verifier Gate:** Separate Python module independently verifies `hard_violations == 0` before Step Functions writes any plan to DynamoDB.
- **AWS Step Functions Visual Workflow:** Orchestrates `ValidateInput` → `HasNaturalLanguageRules` (`Choice`) → `ParseRulesWithBedrock` (`Retry` + fallback `Catch`) → `SolveSeating` → `VerifyPlan` → `SavePlan` (DynamoDB) → `NotifyPlanner` (SNS), plus `Catch → InfeasibleReport`.
- **Interactive SVG Hall UI (React + Vite + Tailwind on Amplify):** Color-coded hall zones, radiant heaters, draughty entrances, guest search, table guest inspector, live Step Functions execution progress, and Late RSVP move-arrow diff view.
- **Optional P1 Extensions (Feature-Gated):** Plain-English rule parsing via Amazon Bedrock Converse API (`VITE_ENABLE_BEDROCK=true`) and photo/PDF guest list extraction via S3 + Textract (`VITE_ENABLE_TEXTRACT=true`) are implemented in backend & frontend and gated off by default when an AWS account has Bedrock/Textract verification pending.

## Repository Structure

```text
frontend/                  React + Vite + TypeScript + Tailwind frontend (Amplify Hosting)
backend/
  solver/                  CP-SAT model, independent verifier, prechecks, pure-Python fallback
  functions/               api, validate, parse_rules, solve (Docker), verify, infeasible
  tests/                   Unit tests for solver, verifier, and mocked orchestration pipeline
statemachine/
  seating.asl.json         AWS Step Functions Standard Workflow definition
template.yaml              AWS SAM infrastructure-as-code template
scripts/
  seed_sample.py           Deterministic 400-guest winter wedding generator
  smoke.sh                 End-to-end smoke test against deployed HTTP API
docs/
  architecture.svg         System architecture diagram
  DEMO_RUNBOOK.md          3-minute demo script and console tab checklist
```

## Architecture

![Shaadi Seating Solver AWS Architecture](docs/architecture.svg)

## Local Development & Tests

```bash
# 1. Regenerate deterministic 400-guest sample dataset
python scripts/seed_sample.py

# 2. Run solver, verifier, and orchestration unit tests
python -m pytest -v backend/tests/

# 3. Run frontend locally
cd frontend
npm install
npm run dev
```

## Deploy to AWS (SAM + Amplify Hosting)

Prerequisites: AWS CLI v2, AWS SAM CLI, Docker Desktop running, and an authenticated AWS profile.

```bash
sam build
sam deploy --guided \
  --stack-name shaadi-seating-solver \
  --region ap-south-1 \
  --resolve-image-repos \
  --capabilities CAPABILITY_IAM
```

After deployment:
1. Note the `ApiUrl` stack output.
2. Run the end-to-end smoke test against your deployed backend:
   ```bash
   API_URL="https://<your-api-id>.execute-api.ap-south-1.amazonaws.com" bash scripts/smoke.sh
   ```
3. Connect this GitHub repository to **AWS Amplify Hosting** (build spec at `amplify.yml`, `appRoot: frontend`), set environment variable `VITE_API_URL` to `ApiUrl`, and update SAM parameter `AllowedOrigin` to your Amplify URL for strict CORS.

## Credits & Disclosures

- [AI_TOOLS.md](AI_TOOLS.md) — AI coding tools used
- [THIRD_PARTY.md](THIRD_PARTY.md) — Open-source libraries, licences, and attributions
- [BUILD_LOG.md](BUILD_LOG.md) — Timestamped build log
- [LICENSE](LICENSE) — MIT License
