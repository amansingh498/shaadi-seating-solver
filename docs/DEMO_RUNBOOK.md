# Demo Video Runbook (Target 2:45, Max 3:00)

## Pre-Opened Browser Tabs (Left to Right)
1. **Tab 1 — Deployed Amplify App:** `https://<amplify-domain>` (clean state, API Connected)
2. **Tab 2 — AWS Step Functions Console:** State Machine `SeatingStateMachine` Executions list
3. **Tab 3 — AWS CloudWatch Logs:** `/aws/lambda/<stack>-SolveFunction-...` log group
4. **Tab 4 — Amazon DynamoDB Console:** `ShaadiTable` Explore Items filtered by `EVENT#...`
5. **Tab 5 — Architecture Diagram:** `docs/architecture.svg` (or in-app Architecture modal)
6. **Tab 6 — Inbox (if SNS subscribed):** showing `Plan v2 ready` email

## Shot-by-Shot Script

| Time | Screen | Clicks & Action | Narration Cue |
|---|---|---|---|
| 0:00–0:15 | Slide / Messy Excel screenshot → App | Show cluttered wedding spreadsheet, cut to Shaadi Seating Solver | "Indian winter weddings seat 400+ guests—and every late RSVP breaks the Excel sheet..." |
| 0:15–0:35 | Tab 1 (App) | Click **Load Sample Winter Wedding (400 Guests)**. Hover heaters, doors, aisles; point out rules (Chacha vs Mama). | "One click loads 400 guests into DynamoDB across warm heater tables, accessible aisles, and draughty doors." |
| 0:35–1:10 | Tab 1 → Tab 2 → Tab 3 | Click **Generate Seating Plan**. Copy Execution ARN or switch to **Tab 2 (Step Functions)** showing live graph (`ValidateInput` → `SolveSeating` → `VerifyPlan` → `SavePlan`). Switch to **Tab 3 (CloudWatch)** showing `solveTimeMs` and `OR-Tools CP-SAT` stats. | "AWS Step Functions orchestrates validation, our OR-Tools CP-SAT container Lambda, and an independent verifier." |
| 1:10–1:35 | Tab 1 → Tab 4 | Show `Hard Violations: 0`, search `Dadi` (warm table), `Nana` (accessible wheelchair table), `Chacha` vs `Mama` (opposite sides). Switch to **Tab 4 (DynamoDB)** showing `PLAN#000001`. | "Zero hard violations: elders sit by the heaters, wheelchairs have 2-seat clearance, and feuding uncles sit apart." |
| 1:35–2:15 | Tab 1 | Click **Simulate Late RSVP Family**, submit the 5-guest Mehta family (with wheelchair elder). Show Plan v2 `Guests Moved: <= 10` and red SVG move arrows + diff list. | "When 5 late guests RSVP, CP-SAT warm-starts with AddHint and moves only a handful of seated guests." |
| 2:15–2:35 | Tab 1 → Tab 6 | Type plain-English rule into **Amazon Bedrock** box, click **Parse & Preview** → confirm. Show SNS email (if enabled). | "Planners can even add constraints in plain English via Amazon Bedrock Converse API." |
| 2:35–2:55 | Tab 5 (Diagram) | Show `docs/architecture.svg`. State pricing model (per-event / venue subscription). | "Built end-to-end on AWS serverless—ready for wedding planners and banquet venues this season." |
