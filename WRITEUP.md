# Shaadi Seating Solver — Project Writeup

## 1. Problem & Who It's For
Wedding planners and banquet halls seat 300 to 500+ guests manually in Excel. In Indian winter weddings, seating becomes an operational puzzle: grandparents and young children need warm tables near radiant heaters away from draughty doors, wheelchair users require accessible aisle tables with extra clearance, and sensitive family relationships require certain relatives to sit apart. Worse, every late RSVP forces a manual reshuffle that upsets dozens of already-seated guests.

**Target Users & Pricing Idea:** Independent wedding planners and banquet venues running seasonal winter wedding calendars, offered on a per-event fee or per-venue seasonal subscription.

## 2. What I Built
**Shaadi Seating Solver** turns a guest list, winter banquet hall map, and relationship rules into a verified zero-conflict seating plan in seconds:
- One-click **400-guest winter wedding** dataset (plus CSV/JSON bulk import) mapped across warm heater tables, accessible aisle tables, and draughty perimeter tables.
- An **OR-Tools CP-SAT** optimization workflow orchestrated by **AWS Step Functions** that guarantees zero hard-constraint violations via an independent verifier gate.
- A **Late RSVP minimal-move re-solve**: when a late family arrives, CP-SAT warm-starts from the existing plan (`AddHint`) with a stability penalty so typically 10 or fewer seated guests move, shown visually with before/after diff arrows.

## 3. Where AWS Fits

| AWS Service | Role in Shaadi Seating Solver |
|---|---|
| **AWS Amplify Hosting** | Hosts the React + Vite + Tailwind interactive hall app |
| **Amazon API Gateway (HTTP API)** | Exposes throttled REST endpoints with CORS locked to Amplify |
| **AWS Step Functions (Standard)** | Visual orchestration across Validate → Choice → Solve → Verify → DynamoDB → SNS, with Retry & Catch (`InfeasibleReport`) |
| **AWS Lambda (Container + Zip)** | Hosts the `python:3.12` OR-Tools CP-SAT solver (2048 MB), API router, prechecks, and independent verifier |
| **Amazon DynamoDB** | On-demand single-table storage (`EVENT#`, `GUEST#`, `RULE#`, `PLAN#`, `RUN#` + `GSI1`) |
| **Amazon SNS & CloudWatch** | Plan update notifications (`Plan vN ready`) and CloudWatch solver timing/branch logs |

## 4. How It Works
`ApiFunction` starts a Standard Step Functions execution. `ValidateInput` runs deterministic capacity and zone prechecks against DynamoDB data. `SolveSeating` executes Google OR-Tools CP-SAT inside a 2048 MB container Lambda, `VerifyPlan` independently confirms `hard_violations == 0`, and Step Functions natively persists `PLAN#` via DynamoDB `PutItem`, marks `RUN#` complete, and publishes an SNS notification.

## 5. AI Tools Used
- **Antigravity (Google DeepMind, Gemini Hydrogen):** Architecture, CP-SAT model, AWS SAM/Step Functions/Lambda code, React frontend, tests, and documentation (see `AI_TOOLS.md`).

## 6. Open-Source & Credits
- Google OR-Tools (Apache-2.0), AWS SAM & boto3 (Apache-2.0), React & Tailwind CSS (MIT), Vite (MIT), TypeScript (Apache-2.0), Lucide React (ISC), pytest (MIT) — full table in `THIRD_PARTY.md`.

## 7. Links
- **GitHub Repository:** https://github.com/amansingh498/shaadi-seating-solver
- **Live App (AWS Amplify Hosting):** https://main.d3i18sc7mrym41.amplifyapp.com
- **Demo Video (YouTube):** https://www.youtube.com/watch?v=RNnAx_o5-2M

## 8. What's Next
- Plain-English constraint translation via Amazon Bedrock Converse API (scaffolded in `ParseRulesWithBedrock` with fallback `Catch`, awaiting account Bedrock enablement), photo/PDF guest list extraction via S3 + Textract, Cognito multi-planner auth, and printable PDF/QR table cards.
