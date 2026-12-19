# Demo Video Script — Shaadi Seating Solver (3:00 / 180s)

Timed script for the **Winter Hacks: WeMakeDevs x AWS Builder Center** submission video (`v3-ux`).

> **Tip:** You can either click through live using the cues below **or** hit **`Play demo story`** in the top bar to drive the built-in 5-step pausable narration bar (`Pause` / `Next` / `Skip`) automatically!

---

## Pre-Recording Checklist

- [ ] **Decide recording target:** Live AWS Amplify + `ap-south-1` stack (preferred once [HUMAN_TODO.md](HUMAN_TODO.md) is done) **or** local (`py -3.12 -m backend.lambdas.local_api --port 8787` + `npm run dev`) as backup.
- [ ] **Clean starting state:** Freshly seeded `demo-baseline` showing the Welcome ribbon (`Try the demo wedding` / `Start with my guests`) and **EN** selected.
- [ ] **Screen resolution & zoom:** 1920×1080 (or 1280×720), browser at 100% zoom, bookmarks bar hidden, OS notifications silenced (Do Not Disturb ON).
- [ ] **Browser tabs pre-opened in order:**
  1. Shaadi Seating Solver app (`Baseline · 2 Heaters` view)
  2. AWS Step Functions Console → `SeatingStateMachine` graph definition *(Express workflows show the state graph + CloudWatch Logs rather than Standard per-execution history)*
  3. CloudWatch Log Group `/aws/vendedlogs/states/shaadi-seating-solver-seating-workflow` (recent execution stream with `request_id`)
  4. DynamoDB Console → `SeatingTable` → Explore table items (`PK = demo-baseline`, showing `plan#0001#meta`, `plan#0001#comfort`, etc.)
  5. Code tab ready with `backend/template.yaml` (`ap-south-1`)
- [ ] **Privacy & secret check:** Zero AWS keys, session tokens, `.env` secrets, or personal emails on screen.
- [ ] **Audio check:** Quick 5-second mic test at ~135–145 words/min.

---

## Timed Segment Breakdown

| Timestamp | Duration | Segment | Core Proof |
| --- | ---: | --- | --- |
| `0:00–0:20` | 20s | The Problem | 400-guest Indian winter shaadi constraints & card-reprint pain |
| `0:20–1:00` | 40s | Load & Solve | Warmth heatmap, 3 flavors, `<20s` solve, EN/हिंदी toggle, `Play demo story` |
| `1:00–1:40` | 40s | Rules Held | Search `Chacha`, "Why here?", elders warm, wheelchairs, heater-off explainer |
| `1:40–2:20` | 40s | Late RSVP Ripple | Lock card, **`+5 Added / 4 Moved / 0 Frozen Moved`** at `T28`, **`Place cards`** preview |
| `2:20–2:50` | 30s | AWS Step Functions Graph | Express `StartSyncExecution`, Map ×5 parallel, CloudWatch Logs, DynamoDB, SAM `ap-south-1` |
| `2:50–3:00` | 10s | Close & Impact | Deterministic math, 86 tests, 1,000/1,000 rule parity & takeaway |

---

### 0:00–0:20 (20s) — The Problem

**On-Screen / Camera Cue:**
- Start on the Shaadi Seating Solver Welcome ribbon above the 24m × 18m pavilion (`Baseline · 2 Heaters`), hovering briefly over the patio heaters, central accessible aisle, entrance doors, and `T41 (Reserve)` / `T42 (Reserve)`.

**Spoken Narration:**
> "Every winter Indian wedding turns seating 400 guests into family diplomacy. Grandparents need warmth away from draughty doors, wheelchair guests need wide aisle tables, and feuding uncles can't share a table. Worse, one late RSVP family ruins printed place cards. Meet **Shaadi Seating Solver** — built for planners, not just engineers."

---

### 0:20–1:00 (40s) — Load & Solve

**On-Screen / Camera Cue:**
- Click **`Try the demo wedding`** (or **`Solve Seating`**); point briefly to the 3-step live progress (`Checking rules` → `Trying 5 layouts` → `Picking the best`).
- Show the plain-language Summary Card (`All 400 guests seated. 0 rules broken...`), warmth heatmap (`4` warm with flame glyphs, `19` neutral, `19` draughty with hatch/snowflake glyphs), and the 3 flavors (**`Comfort-first`**, **`Family-together`**, **`Fewest-changes`**).
- Flash the **`हिंदी`** toggle for 2 seconds (pointing out guest names never translate!), flip back to **EN**, and note **`Play demo story`** in the bar.

**Spoken Narration:**
> "Here's a 400-guest winter pavilion — two patio heaters, cold doors, a central wheelchair aisle, plus two labeled Reserve tables for 420 seats total.
> Hit **Try the demo wedding** and five parallel simulated-annealing seeds solve three plans in seconds with **zero rules broken**: **Comfort-first**, **Family-together**, and **Fewest-changes**. Families can even switch to **Hindi** with guest names untouched, or click **Play demo story** for a guided walkthrough."

---

### 1:00–1:40 (40s) — Rules Held & Conflict Explainer

**On-Screen / Camera Cue:**
- Type `Chacha` into **guest search**, click the match to jump straight to **`Why here?`** and display the dashed maroon feud arc separating **Ramesh Sharma (Chacha)** and **Suresh Verma (Mama)**.
- Briefly tap **`Warm-zone elder`** and **`Wheelchair aisle seat`**.
- Switch to **`Heater Off · Infeasible`**, click **`Solve Seating`**.
- Pause 2 seconds on **`Conflict`** (`14` elders need non-draughty seats, `0` available, deficit `14`, `4` ranked fixes), then click **`Apply Fix: Turn Heaters On`**.

**Spoken Narration:**
> "Every seat is explainable — zero LLM guesswork. Search **Chacha** to open **Why here?** and see the feud arc keeping him apart from **Mama**. Quick checks confirm elders sit warm and wheelchairs sit by the aisle.
> Now turn both heaters off: our conflict explainer reports the exact math — **14 elders need non-draughty seats, zero available** — and ranks four fixes. One click on **Apply Fix: Turn Heaters On** recovers."

---

### 1:40–2:20 (40s) — Late RSVP Ripple & Place Cards Preview

**On-Screen / Camera Cue:**
- Click a seated guest → click **`Freeze / Printed Card`** (lock badge appears).
- Click **`+ Late RSVP`** → keep **`Freeze current elders before repairing?`** checked → click **`Use Demo Family of 5 (Kulkarni)`** → briefly glance at **`Preview who moves`** → submit repair.
- Highlight **Ripple Diff**: **`+5 Added`**, **`4 Moved`** (cohesive at warm **`T28`** with causal reasons), **`0 Frozen Moved`**.
- Click **`Place cards`** for 2 seconds to flash the printable **`Table Place Cards (42 tables)`** preview modal (noting **`Copy summary (WhatsApp)`** and **`Export CSV`**), then close.

**Spoken Narration:**
> "Lock a printed card, then click **+ Late RSVP** to add a family of five — including a 74-year-old elder and two kids. Planners can preview who shifts before applying.
> Our 3-stage repair seats the whole Kulkarni family together at warm table **T28**: **+5 added, just 4 moved** with exact reasons, and **zero frozen cards touched**. Preview all 42 **Place cards** right on screen, copy a **WhatsApp** summary, or export a **CSV**."

---

### 2:20–2:50 (30s) — AWS Step Functions Graph & Serverless Stack

**On-Screen / Camera Cue:**
- Tab 2 (**AWS Step Functions Console** → `SeatingStateMachine`): trace `CheckMode` → `ValidateSolve`/`ValidateRepair` → `SolveMap` (`MaxConcurrency: 5`) → `PickBest` → `IsFeasible` (`hv == 0`) → `SavePlan`/`ExplainConflict` (and `FormatError` catch path).
- Tab 3 (**CloudWatch Logs**: `/aws/vendedlogs/states/shaadi-seating-solver-seating-workflow`) showing structured logs with `request_id`.
- Tab 4 (**DynamoDB `SeatingTable`**): single-table keys (`event#meta`, `plan#0001#meta`, `plan#0001#comfort`, etc.).
- Flash `backend/template.yaml` (`ap-south-1`, `POST /events`, strict `AllowedOrigins`, `PAY_PER_REQUEST`, reserved concurrency `5`).

**Spoken Narration:**
> "Everything runs serverless in **`ap-south-1`** via AWS SAM. **Amplify Hosting** serves the React app to a throttled **HTTP API Gateway** with strict CORS, calling a **Step Functions Express** workflow via `StartSyncExecution`. Five parallel seeds run on 1769 MB Python 3.12 Lambdas, `PickBest` trims payloads, and **DynamoDB** stores conditional versioned plans — plus `POST /events` for shareable custom weddings — all traced with `request_id` in **CloudWatch**."

---

### 2:50–3:00 (10s) — Close & Impact

**On-Screen / Camera Cue:**
- Cut back to the solved pavilion floor plan (`0` rules broken, warm glow around heaters). End on the title/hero view.

**Spoken Narration:**
> "Deterministic math, 86 passing tests, 1,000-for-1,000 live rule parity, zero serious accessibility issues, and free-tier-friendly AWS scale. That's **Shaadi Seating Solver** — keeping the whole family warm, close, and happily seated."

---

## Quick Post-Record Verification

- [ ] Total runtime is **<= 3:00 (180s)** (trim any dead loading pauses).
- [ ] All spoken numbers match the screen (`400` guests, `420` seats, `14` elders, `0` available with heaters off, `+5` added, `4` moved at warm `T28`, `0` frozen moved, `86` tests, `1,000/1,000` parity, `ap-south-1`).
- [ ] Video link opens cleanly in an incognito browser (Public / Unlisted) and is added to [HUMAN_TODO.md](HUMAN_TODO.md).
