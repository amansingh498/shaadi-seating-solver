# Demo Video Runbook (Target 2:45, Max 3:00)

## Pre-Opened Browser Tabs (Left to Right)
1. **Tab 1 — Deployed Amplify App:** https://main.d3i18sc7mrym41.amplifyapp.com
2. **Tab 2 — AWS Step Functions Console (`ap-south-1`):** State Machine `SeatingStateMachine-6IWFoCqWVlhi` Executions list
3. **Tab 3 — AWS CloudWatch Logs (`ap-south-1`):** `/aws/lambda/shaadi-seating-solver-SolveFunction-L2keixPyuc55`
4. **Tab 4 — Amazon DynamoDB Console (`ap-south-1`):** Table `shaadi-seating-solver-ShaadiTable-DFXD9R9IKDHC` → Explore Items
5. **Tab 5 — Gmail Inbox (`amansingh969693@gmail.com`):** Showing live SNS `"Shaadi Seating Solver: Plan v2 ready"` email
6. **Tab 6 — Architecture Diagram:** In-app **Architecture** modal or `docs/architecture.svg`

## Shot-by-Shot Script

| Time | Screen | Clicks & Action | Narration Cue |
|---|---|---|---|
| 0:00–0:15 | Hook card / Excel chaos → Tab 1 | Show messy wedding spreadsheet, cut to Shaadi Seating Solver on Amplify | "Indian winter weddings seat 400+ guests—and every late RSVP breaks the Excel sheet..." |
| 0:15–0:35 | Tab 1 (Amplify App) | Click **Load Sample Winter Wedding (400 Guests)**. Point out heater halos, draughty doors, accessible aisles, and separation rules. | "One click loads 400 guests into DynamoDB across warm heater tables, accessible aisles, and draughty perimeter tables." |
| 0:35–1:15 | Tab 1 → Tab 2 → Tab 3 | Click **Generate Seating Plan**. Switch to **Tab 2 (Step Functions)** showing the live visual graph (`ValidateInput` → `HasNaturalLanguageRules` → `SolveSeating` → `VerifyPlan` → `SavePlan` → `NotifyPlanner`). Cut to **Tab 3 (CloudWatch)** showing `solveTimeMs` and CP-SAT branch stats. | "AWS Step Functions orchestrates validation, our OR-Tools CP-SAT container Lambda, an independent verifier, DynamoDB save, and SNS notification." |
| 1:15–1:40 | Tab 1 → Tab 4 | Show `Hard Violations: 0`, search `Dadi` (warm table), `Nana` (accessible wheelchair table), `Chacha` vs `Mama` (separated across the floor). Switch to **Tab 4 (DynamoDB)** showing `PLAN#000001`. | "Zero hard violations: elders sit by the heaters, wheelchairs have 2-seat aisle clearance, and feuding uncles sit far apart." |
| 1:40–2:20 | Tab 1 → Tab 5 | Click **Simulate Late RSVP Family**, submit the 5-guest Mehta family (including wheelchair elder). Show Plan v2 `Guests Moved <= 10`, red SVG move arrows + diff list, then switch briefly to **Tab 5 (Inbox)** showing the live SNS `"Plan v2 ready"` email. | "When 5 late guests RSVP, CP-SAT warm-starts with AddHint, moves only a handful of seated guests, and SNS emails the planner automatically." |
| 2:20–2:45 | Tab 6 (Architecture Modal / SVG) | Show architecture diagram, name each AWS service & pricing model (per-event / per-venue subscription). | "Built end-to-end on AWS serverless—ready for wedding planners and banquet venues this winter." |
