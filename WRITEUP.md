# Submission Writeup — Shaadi Seating Solver

*Ready-to-paste copy for **Winter Hacks: WeMakeDevs × AWS Builder Center**. Both word counts are verified strictly below limit (`main < 600` words, `bullets < 120` words).*

---

## Main Writeup (`< 600` words)

<!-- MAIN_PROSE_START -->
Winter Indian weddings turn seating 400 guests into a delicate balancing act. Grandparents need warmth away from draughty doors, wheelchair users need wide aisle tables (two seats each, max two per table), and feuding uncles like Chacha and Mama cannot share a table. Worse, one late RSVP family after place cards are printed can ruin hours of careful planning.

**Shaadi Seating Solver** solves this with deterministic math on serverless AWS — zero LLM guesswork and zero silent rule breaks.

Load the built-in 400-guest winter pavilion (42 tables, 420 seats including two Reserve tables, two patio heaters, two cold doors, and three windows) or import your own CSV with forgiving row-level fix hints. Click **Try the demo wedding** and five parallel simulated-annealing seeds return three feasible plans in under a second of compute: **Comfort-first** (14/14 elders warm, 5 split families), **Family-together** (0 split families, 10/14 elders warm), and **Fewest-changes** (2 split families). Every seat is explainable through **Why here?**, feud arcs highlight separated rivals, and a **Compare with simple seating** view proves why naive list-order seating fails with 16 broken rules (7 draughty elders, 6 misplaced wheelchairs, 3 feud clashes, and 27 split families) versus zero broken rules from the solver.

When the real world breaks a plan, two features rescue planners. First, turning both heaters off routes to an exact **conflict explainer** — showing 14 elders need non-draughty seats with 0 available — and ranks four fixes; one click re-solves cleanly to zero violations. Second, **Late RSVP repair** locks printed cards, previews who will move, and inserts the 5-guest Kulkarni family (including a 74-year-old elder and two children) together at warm table **T28** by moving just 4 guests and touching 0 frozen cards. Planners can also drag and drop guests with instant browser rule checks, undo 20 steps, toggle **English/हिंदी** (leaving guest names untouched), share unguessable `?event=` links, copy a WhatsApp summary, or preview printable place cards.

Under the hood, the entire backend is pure Python 3.12 stdlib (0-byte `requirements.txt`) defined in AWS SAM for `ap-south-1`: **Amplify Hosting** serves the React/Vite app to a throttled **HTTP API Gateway** (10 req/s, burst 20, strict CORS) covering six routes (`GET /health`, `POST /events`, `POST /events/seed-demo`, `POST /solve`, `POST /repair`, `GET /plan/{eventId}`). Requests execute an **Express Step Functions** workflow (`Map` ×5 parallel 1769 MB `SolveWorker` Lambdas capped at reserved concurrency 5, `PickBest`, `Choice` `hv == 0`, `SavePlan` or `ExplainConflict`) backed by on-demand **DynamoDB** single-table storage, a 5-minute **EventBridge Scheduler** warmer, and **CloudWatch** alarms with 7-day logs. At sustained saturation, `SolveWorker` compute alone is `~$0.52/hr` (`5 × 1769/1024 × 3600 × $0.0000166667 = $0.518/hr`) and total `10 req/s` (`36k req/hr`) worst-case across HTTP API, SFN Express, Lambda, and DynamoDB is `~$0.94–$1.09/hr` outside free tier (estimates; `$0.00` inside free tier).

Quality is backed by measured tests: 90/90 pytest (91% coverage), 10,000-move delta fuzzing (`max_hv_err = 0`), 2.24× faster optimization than v1 (`10.24 → 4.58 ms/1k` moves), 12/12 scale tests up to 500 guests (max 0.508s), 1,000/1,000 Python-to-TypeScript rule parity, 44/44 Vitest, 11/11 Playwright E2E, and 22/22 axe-core screens with zero serious or critical issues. Live AWS deployment is scripted via `scripts/test_live.py` and ready once credentials are provided; an honest lazy-loaded offline sample keeps read-only exploration working if the API is unreachable.
<!-- MAIN_PROSE_END -->

---

## Short Bullet Version (`< 120` words)

<!-- SHORT_BULLETS_START -->
- **Problem:** Seat 400 winter-wedding guests while keeping elders warm, wheelchairs by aisles, feuding uncles apart, and printed cards intact during late RSVPs.
- **Optimization:** Pure-Python simulated annealing across 3 flavors (Comfort-first, Family-together, Fewest-changes) cuts violations from 16 (list-order) to 0.
- **Rescue flows:** Late RSVP repair seats a 5-guest family at warm **T28** (4 moved, 0 frozen); Heater-Off conflict explainer diagnoses 14/0 deficits and ranks 4 fixes.
- **AWS (`ap-south-1`):** Amplify, HTTP API (10/20 throttle), Lambda (pure stdlib), Step Functions Express (`Map` ×5), DynamoDB, EventBridge warmer, CloudWatch.
- **Quality:** 90/90 pytest, 1,000/1,000 rule parity, 44/44 Vitest, 11/11 Playwright, 0 serious/critical axe issues.
<!-- SHORT_BULLETS_END -->
