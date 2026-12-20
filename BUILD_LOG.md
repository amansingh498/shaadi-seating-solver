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
| 0. Setup & walking skeleton | 10% | 17:05 – 17:46 | Done locally (AWS deploy pending CLI auth) |
| 1. Solver core (local) | 20% | 17:46 – 19:09 | Done (9/9 pytest passing) |
| 2. Solver on AWS | 15% | 19:09 – 20:11 | In progress (SAM + ASL ready) |
| 3. Frontend | 20% | 20:11 – 21:34 | Done locally (Amplify deploy next) |
| 4. Late RSVP & diff | 10% | 21:34 – 22:15 | Done locally & tested in CP-SAT |
| 5. P1 extras (Bedrock, SNS) | 5% | 22:15 – 22:36 | Coded & mocked; live AWS verification next |
| 6. Hardening & docs | 5% | 22:36 – 22:57 | In progress |
| 7. Video, writeup & submission | 15% | 22:57 – 23:59 | Pending |

## Timestamped Progress

- **2026-12-20 17:05 IST** — Hackathon clock confirmed. Checked local environment (`git`, `python 3.14.2`, `node v22.12.0`, `docker 29.10.2`, `ortools 9.15.6755`, `pytest 9.1.1` ready; `aws` CLI & `sam` CLI pending user install). Initialized fresh Git repository and governance files (`LICENSE`, `AI_TOOLS.md`, `THIRD_PARTY.md`, `BUILD_LOG.md`).
- **2026-12-20 17:12 IST** — Implemented OR-Tools CP-SAT model, prechecks, independent verifier, fallback heuristic, and 400-guest synthetic winter wedding generator (`scripts/seed_sample.py`). Benchmark: initial 400-guest solve in ~20.4s (`hard_violations=0`, `warm=83.5%`), late RSVP of 5 guests in ~11.4s moving 6 guests.
- **2026-12-20 17:18 IST** — Built AWS SAM template (`template.yaml`), Step Functions ASL (`statemachine/seating.asl.json`), Lambda handlers (`api`, `validate`, `parse_rules`, `solve` container, `verify`, `infeasible`), and React + Vite + Tailwind interactive hall UI (`frontend/`). All 9 pytest unit tests passing.
