# Judges Guide — Shaadi Seating Solver

**Winter Hacks: WeMakeDevs × AWS Builder Center** · Branch `win` (`v4-win`) · Region `ap-south-1` (Mumbai)

Shaadi Seating Solver seats 400 guests at an Indian winter wedding across 42 tables (420 seats, including 2 labeled Reserve tables) using deterministic simulated annealing on serverless AWS — zero LLM guesswork, zero broken hard rules, and minimal disruption when last-minute RSVPs arrive.

---

## Verify in 60 Seconds

1. **Open `#judge`** (or click **`For judges`** in the header) to open the 6-check verification view ([`JudgePage.tsx`](frontend/src/components/JudgePage.tsx)).
2. Click **`Run all 6 proofs`** — or walk the hall manually:
   - **`Try the demo wedding`**: solves `demo-baseline` (`400` guests, `42` tables, `2` patio heaters, `2` doors, `3` windows) across all 3 flavors (`Comfort-first`, `Family-together`, `Fewest-changes`) with **`0` rules broken** (`14/14` elders warm in `Comfort-first`, `6/6` wheelchairs at accessible aisle tables, `5/5` feud pairs separated).
   - **`Compare with simple seating`**: side-by-side live comparison against sequential list-order seating (`16` rules broken, `7` draughty elders, `6` wheelchair errors, `3` feud clashes, `27` split families, `2` warm elders vs solver's `0` broken, `0` draughty, `0` wheelchair errors, `0` feuds, `5` split families, `14` warm elders).
   - **`Heater Off`**: triggers `demo_heater_off.json` and displays exact math (**`14` elders need non-draughty seats, `0` available, deficit `14`**) plus **4 ranked fixes** (`Apply Fix` re-solves to `0` broken).
   - **`Late RSVP`**: freezes printed cards (`40` frozen in benchmark/sample; `1+` in interactive UI) and adds the 5-guest Kulkarni family (`Pooja Kulkarni`, age 74 elder + 2 minors) → **`+5` added, `4` moved, `0` frozen moved**, cohesive at warm table **`T28`**.
   - **`How this runs on AWS`**: opens the live pipeline SVG (`Amplify → API Gateway → Lambda → Step Functions → DynamoDB`), measured per-stage timing bars, Step Functions execution ARN/console link text, and per-solve cost formula labeled **`estimate`**.

> If the live AWS API is unreachable, click **`Load offline sample`** beside **`Retry`**. It lazy-loads [`offline_sample.json`](frontend/src/data/offline_sample.json) (`143,554` bytes of real solver output) and displays an unmistakable amber **`Offline sample, not live`** banner — never pretending cached data is live.

---

## Criteria Proof Matrix

| Winter Hacks Criterion | Concrete Proof in Repo / App | Exact File, Screen, or Route |
| --- | --- | --- |
| **1. Idea & Impact** | Solves a concrete winter-wedding coordination problem for 3 real personas (host family, small-town planner, venue manager): draught protection for grandparents, 2-seat wheelchair aisle access, feuding uncles separated, minimal-ripple late RSVPs, forgiving CSV import, WhatsApp summary, and printable place cards (`42` tables). EN/हिंदी toggle (`269/269` keys) keeps guest names untranslated. | [`IMPACT.md`](IMPACT.md) · [`ImpactCard.tsx`](frontend/src/components/ImpactCard.tsx) · `Place cards` modal · `EN / हिंदी` toggle · `Ceremony names` toggle ([`ceremonyNames.ts`](frontend/src/utils/ceremonyNames.ts)) |
| **2. Built on AWS** | Full serverless IaC in `ap-south-1`: **Amplify Hosting** (static Vite SPA), **HTTP API Gateway v2** (6 routes: `GET /health`, `POST /events`, `POST /events/seed-demo`, `POST /solve`, `POST /repair`, `GET /plan/{eventId}`; strict `AllowedOrigins`; throttling `10 req/s`, burst `20`), **Lambda** (Python 3.12 pure stdlib, `0`-byte `requirements.txt`, `ApiFunction` 512 MB/29s, `SolveWorkerFunction` 1769 MB/25s with `ReservedConcurrentExecutions: 5`, `Validate`/`PickBest`/`ExplainConflict` 512 MB/20s, `SavePlan` 512 MB/25s), **Step Functions Express** (`SeatingStateMachine`, `Map` ×5 parallel seeds, `Choice` `hv == 0`, `Retry`/`Catch → FormatError`), **DynamoDB** on-demand single-table (`SSEEnabled: true`, conditional versioned writes), **EventBridge Scheduler** (`rate(5 minutes)` warmer, `EnableWarmer`), **CloudWatch** (Dashboard, 3 Alarms, 7-day logs with `IncludeExecutionData: false`). Worst-case 1h saturated *SolveWorker compute only* (`5 × 1769/1024 × 3600 × $0.0000166667 = $0.518/hr`): `~$0.52/hr`; total sustained `10 req/s` (`36k req/hr`) worst-case including HTTP API, SFN Express, Lambda requests, `ApiFunction`, and DynamoDB: `~$0.94–$1.09/hr` outside free tier (`$0.00` inside free tier). | [`backend/template.yaml`](backend/template.yaml) · [`seating_workflow.asl.json`](backend/statemachine/seating_workflow.asl.json) · [`assets/architecture.svg`](assets/architecture.svg) · [`AwsPanel.tsx`](frontend/src/components/AwsPanel.tsx) · [`costEstimate.ts`](frontend/src/utils/costEstimate.ts) · [`WIN_LOG.md`](WIN_LOG.md) |
| **3. Design & Usability** | Warm maroon/marigold/ivory theme, non-color glyphs (flame/snowflake/hatched zones + feud arcs), pointer drag-and-drop & click-to-move with live `ruleCheck.ts` reasons, 20-step Undo/Redo, keyboard shortcuts (`?`, `/`, `Ctrl+Z`, `Ctrl+Shift+Z`, `Esc`), 2-round usability test logged honestly in `UX_LOG.md` (fixed lock-honoring re-solve, stale import/move banners, toast overlap, WhatsApp label, Place Cards preview, Hindi parity). **22/22 `@axe-core/playwright` screens: `0` critical / `0` serious / `0` moderate**. | [`UX_LOG.md`](UX_LOG.md) · [`ShortcutsModal.tsx`](frontend/src/components/ShortcutsModal.tsx) · [`NotFoundView.tsx`](frontend/src/components/NotFoundView.tsx) · [`JudgePage.tsx`](frontend/src/components/JudgePage.tsx) (`#judge`) |
| **4. Execution** | Deterministic pure-Python solver with incremental O(1)-style delta evaluation (`10.24 → 4.58 ms/1k` moves, `2.24×` faster vs v1), **90/90 pytest** (`91%` coverage on `v4-win`), **30/30 Hypothesis** checks, **10k-move fuzz** (`max_cost_err=3.725e-09`, `max_hv_err=0`), golden snapshot exact match (`+0.00` delta), **12/12 scale matrix** (`100–500` × `8/10/12`, max `0.508s ≤ 9.0s`), **15/15 T3 repair** (`mv=4, frz=0, hv=0`), **3/3 T4 conflict auto-apply** (`hv=0`), **1,000/1,000 Python↔TS rule parity**, **44/44 Vitest** (6 files), **11/11 Playwright E2E** (3 specs), `sam validate --lint` + `cfn-lint` + `bandit` + `pip-audit` + `npm audit` clean. Entry JS budget verified via `frontend/scripts/check_bundle.mjs`. | [`BENCHMARK.md`](BENCHMARK.md) · [`FINAL_REPORT.md`](FINAL_REPORT.md) · [`HARDEN_LOG.md`](HARDEN_LOG.md) · [`scripts/benchmark_solver.py`](scripts/benchmark_solver.py) · [`scripts/gen_win_assets.py`](scripts/gen_win_assets.py) |
| **5. Demo Video** | 8-scene script timed to **2:50 (170s)** covering hook, solve, rules held, simple-vs-solver compare, heater-off conflict, late RSVP ripple, AWS panel & Step Functions Express graph, and close — paired with an exact manual 1920×1080 shotlist and built-in `Play demo story` narration bar. | [`VOICEOVER.md`](VOICEOVER.md) · [`SHOTLIST.md`](SHOTLIST.md) · [`DEMO.md`](DEMO.md) |

---

## Honest Scope Notes

- **Live AWS deployment status:** AWS CLI credentials (`~/.aws` / `AWS*`) were absent in the local build environment, so live deployment (`sam deploy`, Amplify app, EventBridge ping verification, `scripts/test_live.py`) and W9 (Amazon Bedrock NL rules) were **not executed locally**. All IaC, `test_live.py`, and manual steps are ready in [`HUMAN_TODO.md`](HUMAN_TODO.md) and [`SUBMISSION_CHECKLIST.md`](SUBMISSION_CHECKLIST.md).
- **Cost figures:** Every dollar value in `AwsPanel` and docs is calculated from verified `ap-south-1` unit pricing (`WIN_LOG.md`, queried 2026-12-19) and explicitly labeled **`estimate`**.
- **Privacy:** Shareable `?event=<id>` links use unguessable `shaadi-<16-hex>` IDs (`secrets.token_hex(8)`) with no login wall — use demo or non-sensitive planning data.
