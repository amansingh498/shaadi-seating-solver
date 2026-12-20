# Demo Video Runbook & Full Script (Target 2:45, Max 3:00)

## How to Record on Windows (1080p, Clean Audio)

1. **Best free recorder:** **OBS Studio** (or **Microsoft Clipchamp** / **Windows Snipping Tool** video mode).
   - Canvas & Output Resolution: **1920x1080**, **30 fps**, format **MP4** (or MKV remuxed to MP4).
   - Capture your **browser window** cleanly (hide bookmarks bar with `Ctrl+Shift+B`, zoom browser to `100%` or `110%` so text and SVG tables are crisp).
   - Use a headset/quiet room for mic audio; pause for 1 second before clicking if you want clean cuts.
2. **Pre-run once before recording** (optional warm-up so Lambda container is warm ~20s instead of cold start, and you have a saved Step Functions execution ready if needed—then trigger a fresh live run during recording!).
3. **Upload to YouTube** as **Unlisted** or **Public**, verify the **2:45** runtime (`<= 3:00` strict limit), enable/review captions, and test the link in an **Incognito / signed-out browser window**.

---

## Pre-Opened Browser Tabs (Left to Right)

1. **Tab 1 — Deployed Amplify App:** `https://main.d3i18sc7mrym41.amplifyapp.com` (fresh page)
2. **Tab 2 — AWS Step Functions Console (`ap-south-1`):** State Machine `SeatingStateMachine-6IWFoCqWVlhi` (Executions view)
3. **Tab 3 — AWS CloudWatch Logs (`ap-south-1`):** Log group `/aws/lambda/shaadi-seating-solver-SolveFunction-L2keixPyuc55`
4. **Tab 4 — Amazon DynamoDB Console (`ap-south-1`):** Table `shaadi-seating-solver-ShaadiTable-DFXD9R9IKDHC` → Explore Items
5. **Tab 5 — Gmail Inbox (`amansingh969693@gmail.com`):** Filtered to `Shaadi Seating Solver`

---

## What Must Appear in the Video (Checklist)

- [ ] Who it's for (wedding planners & banquet halls) and winter-wedding problem
- [ ] One-click 400-guest sample load + warm/draughty/accessible zones visible
- [ ] Live Step Functions execution graph running (`ValidateInput` → `SolveSeating` → `VerifyPlan` → `SavePlan` → `NotifyPlanner`)
- [ ] CloudWatch Lambda logs showing OR-Tools CP-SAT stats (`solveTimeMs`, `num_branches`)
- [ ] App verification: `Hard Violations: 0`, searching `Dadi` (warm), `Nana` (wheelchair accessible), `Chacha` vs `Mama` (separated)
- [ ] DynamoDB console showing saved `PLAN#000001` item
- [ ] Late RSVP family of 5 → minimal moves (`<= 10`) + red SVG diff arrows + moved guest list
- [ ] SNS `"Plan v2 ready"` email in Gmail inbox
- [ ] Architecture diagram modal + pricing model (per-event / per-venue subscription)
- [ ] **Do NOT mention** Bedrock or Textract (cut from scope on this build)

---

## Word-for-Word Narration Script (~380 words ≈ 2:40)

### 0:00 – 0:15 | Hook & Problem *(Start on Tab 1 or a quick Excel screenshot → cut to Tab 1)*
> "Every Indian winter wedding seats 300 to 500 guests—and wedding planners and banquet halls still do it by hand in Excel. In winter, grandparents must stay near heaters away from door draughts, wheelchairs need wide aisle clearance, and feuding relatives must stay apart. Worse, one late RSVP family forces a manual reshuffle that upsets dozens of already-seated guests. That's why I built **Shaadi Seating Solver** on AWS."

### 0:15 – 0:35 | Load 400 Guests & Winter Hall Zones *(Tab 1 — Amplify App)*
> *(Click **Load Sample Winter Wedding (400 Guests)**)*
> "With one click, 400 guests and 53 tables load into Amazon DynamoDB. Look at the floor plan: orange halos mark radiant heaters for warm-priority elders, blue dashed tables mark draughty entrance doors, and teal aisle tables mark wheelchair-accessible seating. On the left, hard rules keep Chacha Mahendra and Mama Suresh apart."

### 0:35 – 1:15 | Live AWS Step Functions + CP-SAT + CloudWatch *(Tab 1 → Tab 2 → Tab 3)*
> *(Click **Generate Seating Plan** → switch to **Tab 2: Step Functions** → click the running execution to show the visual graph → switch to **Tab 3: CloudWatch Logs**)*
> "Clicking Generate triggers an API Gateway HTTP API, which starts an **AWS Step Functions** standard workflow. You can watch the live execution graph: `ValidateInput` runs capacity and accessibility prechecks, `SolveSeating` invokes a 2-gigabyte **container Lambda** running **Google OR-Tools CP-SAT**, `VerifyPlan` independently proves zero hard violations, `SavePlan` writes directly to **DynamoDB**, and `NotifyPlanner` publishes to **SNS**. In **CloudWatch Logs**, you can see CP-SAT solving all 400 guests in ~20 seconds."

### 1:15 – 1:40 | Verified Seating & DynamoDB *(Tab 1 → Tab 4)*
> *(Switch back to **Tab 1**. Point at `Hard Violations: 0`, search `Dadi`, then `Nana`, then `Chacha` and `Mama` → briefly show **Tab 4: DynamoDB**)*
> "Back in the app, our independent verifier confirms **zero hard violations** and high warm-priority satisfaction. Searching **Dadi** finds her seated warmly near the central heaters; **Nana** has 2-seat wheelchair clearance on the accessible aisle; and **Chacha** and **Mama** are separated across the hall. Here is that exact `PLAN#000001` record stored in DynamoDB."

### 1:40 – 2:20 | Late RSVP Minimal-Move Diff + SNS Email *(Tab 1 → Tab 5)*
> *(Click **Simulate Late RSVP Family** → click **Add 5 Guests & Re-Solve** → wait ~14s → point at `Guests Moved` and red arrows → switch to **Tab 5: Gmail**)*
> "Now the real magic: a late RSVP family of five arrives, including a wheelchair senior. Instead of scrambling the whole wedding, our solver passes the previous seating via CP-SAT `AddHint` with a move penalty. In under 15 seconds, all 405 guests are verified with **zero hard violations** and only a handful of already-seated guests moved, shown clearly by these diff arrows. And right in my inbox, **Amazon SNS** delivers the updated plan summary automatically."

### 2:20 – 2:45 | Architecture & Wrap-Up *(Tab 1 → Click **Architecture** button)*
> *(Show the Architecture modal)*
> "Shaadi Seating Solver runs completely serverless on AWS—Amplify Hosting, HTTP API, Step Functions, container Lambda, DynamoDB, SNS, and CloudWatch—with zero idle compute cost. Banquet venues and planners can adopt it on a per-event fee or seasonal venue subscription. Thank you!"
