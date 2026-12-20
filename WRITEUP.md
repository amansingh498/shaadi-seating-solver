# Shaadi Seating Solver — Project Writeup

## 1. Problem & Who It's For
Wedding planners and banquet halls seat 300 to 500+ guests manually in spreadsheets. In Indian winter weddings, seating becomes an operational puzzle: elderly grandparents and young children must stay near radiant heaters and away from cold entrance draughts, wheelchair users need accessible aisle tables with extra clearance, and sensitive family dynamics require certain relatives to sit apart. Worse, every late RSVP family forces a manual reshuffle that upsets dozens of guests who were already placed.

**Target Users & Business Model:** Independent wedding planners and banquet venues running seasonal winter wedding calendars, offered as a per-event fee or per-venue seasonal subscription.

## 2. What I Built
**Shaadi Seating Solver** turns a guest list, winter banquet hall map, and relationship rules into a verified zero-conflict seating plan in seconds:
- One-click **400-guest winter wedding** dataset (or CSV/JSON/Textract import) with warm heater tables, accessible aisle tables, and draughty perimeter tables.
- An **OR-Tools CP-SAT** optimization workflow orchestrated by **AWS Step Functions** that guarantees zero hard-constraint violations via an independent verifier gate.
- A **Late RSVP minimal-move re-solve**: when a new family arrives, CP-SAT warm-starts from the existing plan (`AddHint`) with a stability penalty so typically fewer than 10 seated guests move, shown visually with before/after diff arrows.
- Plain-English rule translation powered by **Amazon Bedrock (Converse API)** with user confirmation before solving.

## 3. Where AWS Fits

| AWS Service | Role in Shaadi Seating Solver |
|---|---|
| **AWS Amplify Hosting** | Hosts the React + Vite + Tailwind web app directly from GitHub |
| **Amazon API Gateway (HTTP API)** | Exposes throttled REST endpoints with CORS |
| **AWS Step Functions (Standard)** | Visual orchestration across Validate → Choice → Bedrock → CP-SAT → Verify → DynamoDB → SNS, with Retry & Catch error handling |
| **AWS Lambda (Container + Zip)** | Hosts the `python:3.12` OR-Tools CP-SAT solver (2048 MB), API router, prechecks, Bedrock parser, and independent verifier |
| **Amazon DynamoDB** | On-demand single-table storage (`EVENT#`, `GUEST#`, `RULE#`, `PLAN#`, `RUN#` + `GSI1`) |
| **Amazon Bedrock (Converse API)** | Parses plain-English seating requests into structured constraints |
| **Amazon SNS & S3 + Textract** | Sends plan update emails (`Plan vN ready, K guests moved`) and extracts guest lists from uploaded photos/PDFs |
| **Amazon CloudWatch & AWS Budgets** | Solver runtime/branch logging and $5 / $20 cost guardrails |

## 4. How It Works
`ApiFunction` starts a Standard Step Functions execution. `ValidateInput` runs deterministic capacity/zone prechecks; if natural-language rules exist, a `Choice` state branches into `ParseRulesWithBedrock` (with `Retry` and fallback `Catch`). `SolveSeating` runs OR-Tools CP-SAT in a 2048 MB container Lambda, `VerifyPlan` independently confirms zero hard violations, and Step Functions persists `PLAN#` via native DynamoDB `PutItem` and notifies the planner via SNS.

## 5. AI Tools Used
- **Antigravity (Google DeepMind, Gemini Hydrogen):** Architecture, CP-SAT model, AWS SAM/Step Functions/Lambda code, React frontend, tests, and documentation (see `AI_TOOLS.md`).

## 6. Open-Source & Credits
- Google OR-Tools (Apache-2.0), AWS SAM & boto3 (Apache-2.0), React & Tailwind CSS (MIT), Vite (MIT), TypeScript (Apache-2.0), Lucide React (ISC), pytest (MIT) — full table in `THIRD_PARTY.md`.

## 7. Links
- **GitHub Repository:** https://github.com/amansingh498/shaadi-seating-solver
- **Live App (Amplify Hosting):** *(Added after deployment)*
- **Demo Video (YouTube):** *(Added after recording)*

## 8. What's Next
- Cognito multi-planner workspaces, printable PDF seating charts & QR table tent cards, and multi-function wedding weekends (Sangeet, Mehendi, Reception).
