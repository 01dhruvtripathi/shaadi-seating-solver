# Demo Video Script — Shaadi Seating Solver (3:00 / 180s)

Timed script for the **Winter Hacks: WeMakeDevs x AWS Builder Center** submission video.

---

## Pre-Recording Checklist

- [ ] **Decide recording target:** Live AWS Amplify + `ap-south-1` stack (preferred once [HUMAN_TODO.md](HUMAN_TODO.md) is done) **or** local (`py -3.12 -m backend.lambdas.local_api --port 8787` + `npm run dev`) as backup.
- [ ] **Clean starting state:** Freshly seeded `demo-baseline` (unsolved or ready to click `Solve Seating`).
- [ ] **Screen resolution & zoom:** 1920×1080 (or 1280×720), browser at 100% zoom, bookmarks bar hidden, OS notifications silenced (Do Not Disturb ON).
- [ ] **Browser tabs pre-opened in order:**
  1. Shaadi Seating Solver app (`Baseline · 2 Heaters` view)
  2. AWS Step Functions Console → `SeatingStateMachine` graph definition *(note: Express workflows show the state graph + CloudWatch Logs rather than Standard per-execution history)*
  3. CloudWatch Log Group `/aws/vendedlogs/states/shaadi-seating-solver-seating-workflow` (recent execution stream)
  4. DynamoDB Console → `SeatingTable` → Explore table items (`PK = demo-baseline`, showing `plan#0001#meta`, `plan#0001#comfort`, etc.)
  5. Code tab or terminal ready with `backend/template.yaml` visible (`ap-south-1`)
- [ ] **Privacy & secret check:** Confirm zero AWS access keys, session tokens, `.env` secrets, or personal emails appear on screen. Blur/hide AWS Account ID in console header if desired.
- [ ] **Audio check:** Quick 5-second mic test; speak calmly at ~135–145 words/min (target durations below leave natural breathing room for clicks).

---

## Timed Segment Breakdown

| Timestamp | Duration | Segment | Core Proof |
| --- | ---: | --- | --- |
| `0:00–0:20` | 20s | The Problem | 400-guest Indian winter shaadi constraints & card-reprint pain |
| `0:20–1:00` | 40s | Load & Solve | Warmth heatmap, 3 flavors, `<20s` solve (`hv = 0`), search/table inspector |
| `1:00–1:40` | 40s | Rules Held | "Why here?", elders warm, wheelchairs, Chacha/Mama feud, heater-off explainer |
| `1:40–2:20` | 40s | Late RSVP Ripple | Freeze card toggle, add family of 5, **`+5 Added / 4 Moved / 0 Frozen Moved`** at warm `T28` |
| `2:20–2:50` | 30s | AWS Step Functions Graph | Express `StartSyncExecution`, Map ×5 parallel, CloudWatch Logs, DynamoDB, SAM `ap-south-1` |
| `2:50–3:00` | 10s | Close & Impact | Honest zero-hallucination math, print/CSV export & takeaway |

---

### 0:00–0:20 (20s) — The Problem

**On-Screen / Camera Cue:**
- Start on the Shaadi Seating Solver app showing the 24m × 18m pavilion (`Baseline · 2 Heaters`), hovering briefly across the patio heaters, central accessible aisle, entrance doors, and `T41 (Reserve)` / `T42 (Reserve)`.

**Spoken Narration:**
> "Every winter Indian wedding turns seating 400 guests into family diplomacy. Elders need heat away from draughty doors, wheelchair guests need wide aisle tables, kids need guardians, and feuding uncles can't share a table. Worse, one late RSVP family usually forces you to reprint half the place cards. Meet **Shaadi Seating Solver**."

---

### 0:20–1:00 (40s) — Load & Solve

**On-Screen / Camera Cue:**
- Show the warmth heatmap across the pavilion (`4` warm tables with flame badges, `19` neutral, `19` draughty with hatch/snowflake glyphs).
- Point out the honest seat math (`400` guests + `6` wheelchair extra seats = `406` seat-equivalents; `40` main + `2` Reserve tables = `420` seats).
- Click **`Solve Seating`** and keep the live stopwatch visible until it completes (well under `20s`, `0` hard violations).
- Quickly click through **`Comfort-first`**, **`Family-together`**, and **`Fewest-changes`**, then tap a table circle to flash the **Table Inspector** (warmth score, accessible slots, occupants). Return to **`Comfort-first`**.

**Spoken Narration:**
> "Here's a realistic 400-guest winter pavilion — two patio heaters, cold doors, windows, and a central accessible aisle, plus two clearly labeled Reserve tables for 420 seats total because six wheelchair guests need extra space.
> Let's hit **Solve Seating**. Five parallel simulated-annealing seeds optimize three distinct plans in seconds — zero hard violations: **Comfort-first** puts all 14 elders near heaters, **Family-together** keeps families intact, and **Fewest-changes** minimizes reprints. Click any table for live warmth and occupancy."

---

### 1:00–1:40 (40s) — Rules Held & Conflict Explainer

**On-Screen / Camera Cue:**
- Type `Chacha` into **guest search** to show instant floor-plan highlighting, click the match to jump straight to **`Why here?`** and display the dashed maroon feud arc connecting **Ramesh Sharma (Chacha)** and **Suresh Verma (Mama)** across separate tables (`separated` pill).
- Quickly click **`Warm-zone elder`** and **`Wheelchair aisle seat`** quick checks to prove warmth + accessible aisle bullets.
- Switch scenario pill to **`Heater Off · Infeasible`**, click **`Solve Seating`**.
- Pause 2 seconds on the maroon **`Conflict`** panel showing exact shortage numbers (`14` elders need non-draughty seats, `0` available, deficit `14`) and `4` ranked fixes (`enable H1+H2`, `enable H2`, `portable heater near T22`, `relax elder_draughty`).
- Click **`Apply Fix: Turn Heaters On`** to snap cleanly back to a solved baseline plan.

**Spoken Narration:**
> "Every seat is explainable — no LLM guesswork. Search **Chacha** to highlight him and open **Why here?**: you'll see the feud arc keeping him separated from **Mama**, plus quick checks confirming elders sit warm and wheelchairs sit by the aisle.
> Now let's turn both heaters off. Our deterministic conflict explainer reports the exact math: **14 elders need non-draughty seats, zero are available** — and ranks four concrete fixes. One click on **Apply Fix: Turn Heaters On** restores a feasible plan."

---

### 1:40–2:20 (40s) — Late RSVP Ripple

**On-Screen / Camera Cue:**
- Click any seated guest (e.g., an elder) and click **`Freeze / Printed Card`** so the lock badge appears.
- Click **`+ Late RSVP`** in the top bar.
- In the modal, confirm **`Freeze current elders before repairing?`** is checked, load the **5-guest demo family (`F_LATE_DEMO` — Kulkarni family: 2 adults, 1 elder age 74, 2 minors)**, and submit repair.
- When repair completes, highlight the **Ripple Diff** panel showing **`+5 Added`**, **`4 Moved`** (cohesive arrival at warm **`T28`** with exact causal move reasons!), and **`0 Frozen Moved`** in emerald.
- Point briefly to **`Export CSV`** and **`Print`** (print-friendly seating chart).

**Spoken Narration:**
> "Now for every wedding planner's nightmare. We lock a printed card with **Freeze / Printed Card**, then hit **+ Late RSVP** to add a last-minute family of five — two adults, a 74-year-old elder, and two kids — keeping elders frozen.
> Our 3-stage repair pipeline seats the whole Kulkarni family together at warm table **T28**: **+5 added, just 4 guests moved** with exact reasons explaining who moved to free a warm seat, and **zero frozen cards touched**. Then export a formula-safe **CSV** or hit **Print** for a clean hall chart."

---

### 2:20–2:50 (30s) — AWS Step Functions Graph & Serverless Stack

**On-Screen / Camera Cue:**
- Switch to Tab 2 (**AWS Step Functions Console** → `SeatingStateMachine` graph definition). Trace `CheckMode` → `ValidateSolve` / `ValidateRepair` → `SolveMap` (`MaxConcurrency: 5`) → `PickBest` → `IsFeasible` (`hv == 0`) → `SavePlan` / `ExplainConflict` (and `FormatError` catch path).
- Switch briefly to Tab 3 (**CloudWatch Logs**: `/aws/vendedlogs/states/shaadi-seating-solver-seating-workflow`) showing structured logs with `request_id`.
- Switch briefly to Tab 4 (**DynamoDB `SeatingTable`**): point out single-table keys (`event#meta`, `plan#0001#meta`, `plan#0001#comfort`, `plan#0001#family`, `plan#0001#fewest_changes`).
- Flash `backend/template.yaml` (`ap-south-1`, strict `AllowedOrigins` CORS, `PAY_PER_REQUEST`, reserved concurrency `5`, zero NAT gateways).

**Spoken Narration:**
> "Under the hood, everything runs serverless in **`ap-south-1`** via AWS SAM. **Amplify Hosting** serves the React app to a throttled **HTTP API Gateway** with strict CORS, invoking a **Step Functions Express** workflow via `StartSyncExecution`. It branches on solve vs. repair, fans out **five parallel seeds** on 1769 MB Python 3.12 Lambdas, drops heavy payloads at `PickBest`, and either writes conditional plans to **DynamoDB** or runs `ExplainConflict` — traced end-to-end with `request_id` in **CloudWatch**."

---

### 2:50–3:00 (10s) — Close & Impact

**On-Screen / Camera Cue:**
- Cut back to the solved pavilion floor plan (`0` hard violations, warm glow around heaters). End cleanly on the hero view or a simple title card with the repo name.

**Spoken Narration:**
> "Deterministic math, zero hallucinated seats, real winter physics, 78 passing tests, zero axe-core serious issues, and free-tier-friendly AWS serverless scale. That's **Shaadi Seating Solver** — keeping the whole family warm, close, and happily seated."

---

## Quick Post-Record Verification

- [ ] Total runtime is **<= 3:00 (180s)** (trim dead loading pauses if needed).
- [ ] All spoken numbers match the screen (`400` guests, `420` seats, `14` elders, `0` available with heaters off, `+5` added, `4` moved at warm `T28`, `0` frozen moved, `ap-south-1`).
- [ ] Upload link works in an incognito browser (Public or Unlisted as required by Winter Hacks).
- [ ] Paste the verified video link into the submission form checklist in [HUMAN_TODO.md](HUMAN_TODO.md).
