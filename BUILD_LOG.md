# Build Log — Shaadi Seating Solver

- **Hackathon:** Hack Winter / Winter Hacks (WeMakeDevs × AWS Bharat Builds Tour 2026)
- **Timezone:** Asia/Kolkata (IST, UTC+05:30)
- **Event Window:** Opened 2026-12-17 | Submission Deadline: 2026-12-20 23:59 IST
- **Build Session Start:** 2026-12-20 17:05 IST
- **Remaining Build Window:** ~6h 54m (414 minutes)
- **Feature Freeze (85%):** 2026-12-20 22:57 IST

## Time-Boxed Phase Schedule (IST)

| Phase | % | Target Window (IST) | Status |
|---|---|---|---|
| 0. Setup & walking skeleton | 10% | 17:05 – 17:46 | Done |
| 1. Solver core (local) | 20% | 17:46 – 19:09 | Done (9/9 pytest passing) |
| 2. Solver on AWS | 15% | 19:09 – 20:11 | Done (`shaadi-seating-solver` live in `ap-south-1`) |
| 3. Frontend | 20% | 20:11 – 21:34 | Done (`https://main.d3i18sc7mrym41.amplifyapp.com`) |
| 4. Late RSVP & diff | 10% | 21:34 – 22:15 | Done (live smoke test verified `moved_count=10`) |
| 5. P1 extras (Bedrock, SNS) | 5% | 22:15 – 22:36 | SNS live; Bedrock & Textract cut/gated (pending AWS account verification) |
| 6. Hardening & docs | 5% | 22:36 – 22:57 | Done (CORS locked, smoke test green, runbook & writeup ready) |
| 7. Video, writeup & submission | 15% | 22:57 – 23:59 | Video uploaded & verified (`https://www.youtube.com/watch?v=RNnAx_o5-2M`); ready for form submit |

## Timestamped Progress

- **2026-12-20 17:05 IST** — Hackathon clock confirmed. Checked local environment (`git`, `python 3.14.2`, `node v22.12.0`, `docker 29.10.2`, `ortools 9.15.6755`, `pytest 9.1.1` ready; `aws` CLI & `sam` CLI pending user install). Initialized fresh Git repository and governance files (`LICENSE`, `AI_TOOLS.md`, `THIRD_PARTY.md`, `BUILD_LOG.md`).
- **2026-12-20 17:12 IST** — Implemented OR-Tools CP-SAT model, prechecks, independent verifier, fallback heuristic, and 400-guest synthetic winter wedding generator (`scripts/seed_sample.py`). Benchmark: initial 400-guest solve in ~20.4s (`hard_violations=0`, `warm=83.5%`), late RSVP of 5 guests in ~11.4s moving 6 guests.
- **2026-12-20 17:18 IST** — Built AWS SAM template (`template.yaml`), Step Functions ASL (`statemachine/seating.asl.json`), Lambda handlers (`api`, `validate`, `parse_rules`, `solve` container, `verify`, `infeasible`), and React + Vite + Tailwind interactive hall UI (`frontend/`). All 9 pytest unit tests passing.
- **2026-12-20 18:28 IST** — Deployed SAM stack `shaadi-seating-solver` to `ap-south-1` (`ApiUrl: https://w0y2qkmy9d.execute-api.ap-south-1.amazonaws.com`). End-to-end live `scripts/smoke.py` passed (`Plan v1`: 400 guests, `hard_violations=0`, `warm=83.2%`, `20.3s` in CloudWatch; `Plan v2`: 405 guests, `hard_violations=0`, `12.2s`, `moved_count=10`).
- **2026-12-20 18:38 IST** — Deployed frontend to AWS Amplify Hosting (`https://main.d3i18sc7mrym41.amplifyapp.com`). Probed Bedrock (`ValidationException: Operation not allowed` / account verification pending) and Textract (`SubscriptionRequiredException`); per cut rules, gated Bedrock & Textract UI behind `VITE_ENABLE_BEDROCK`/`VITE_ENABLE_TEXTRACT` so zero unverified features appear in the demo path. Locked CORS `AllowedOrigin` to Amplify domain. Estimated AWS cost: <$0.50 (Free Tier / on-demand pay-per-use only, no NAT gateways or always-on compute).
- **2026-12-20 18:56 IST** — Created AWS Budgets cost budget `ShaadiSeatingSolverMonthlyBudget` (`$20.0 USD/month`) with alerts at `25%` (`$5`) and `100%` (`$20`).
- **2026-12-20 22:04 IST** — Demo video recorded, uploaded to YouTube (`https://www.youtube.com/watch?v=RNnAx_o5-2M`), verified signed-out via oEmbed, and linked in `WRITEUP.md` and `README.md`.
