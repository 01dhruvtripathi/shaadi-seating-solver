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
| `0:20–1:00` | 40s | Load & Solve | Warmth heatmap, 3 flavors, `<20s` solve (`hv = 0`) |
| `1:00–1:40` | 40s | Rules Held | "Why here?", elders warm, wheelchairs, Chacha/Mama feud, heater-off explainer |
| `1:40–2:20` | 40s | Late RSVP Ripple | Freeze card toggle, add family of 5, ripple diff `<=12` moved, `0` frozen moved |
| `2:20–2:50` | 30s | AWS Step Functions Graph | Express `StartSyncExecution`, Map ×5 parallel, CloudWatch Logs, DynamoDB, SAM `ap-south-1` |
| `2:50–3:00` | 10s | Close & Impact | Honest zero-hallucination math & takeaway |

---

### 0:00–0:20 (20s) — The Problem

**On-Screen / Camera Cue:**
- Start on the Shaadi Seating Solver app showing the 24m × 18m pavilion (`Baseline · 2 Heaters`), hovering briefly across the patio heaters, central accessible aisle, entrance doors, and `T41 (Reserve)` / `T42 (Reserve)`.

**Spoken Narration:**
> "Every winter Indian wedding turns seating 400 guests into family diplomacy. Elders need heat away from draughty doors, wheelchair guests need wide aisle tables, kids need guardians, and feuding uncles can't share a table. Worse, one late RSVP family usually forces you to reprint half the place cards. Meet **Shaadi Seating Solver**."

---

### 0:20–1:00 (40s) — Load & Solve

**On-Screen / Camera Cue:**
- Show the warmth heatmap across the pavilion (`4` warm tables, `19` neutral, `19` draughty).
- Point out the honest seat math (`400` guests + `6` wheelchair extra seats = `406` seat-equivalents; `40` main + `2` Reserve tables = `420` seats).
- Click **`Solve Seating`** and keep the live stopwatch visible until it completes (`~2–9s`, well under `20s`, `0` hard violations).
- Quickly click through all 3 flavor tabs: **`Comfort-first`**, **`Family-together`**, and **`Fewest-changes`** (highlighting how soft costs and elder warmth vs. split-family trade-offs shift). Return to **`Comfort-first`**.

**Spoken Narration:**
> "Here's a realistic 400-guest winter pavilion — complete with two patio heaters, cold entrance doors, windows, and a central accessible aisle. Notice we include two clearly labeled Reserve tables for 420 seats total, because six wheelchair guests need extra space.
> Let's hit **Solve Seating**. In parallel, five deterministic simulated-annealing seeds optimize three distinct plans and finish in just seconds — well under twenty seconds — with **zero hard violations**.
> We get **Comfort-first** putting all 14 elders near heaters, **Family-together** minimizing split families, and **Fewest-changes** protecting printed cards."

---

### 1:00–1:40 (40s) — Rules Held & Conflict Explainer

**On-Screen / Camera Cue:**
- Click **`Warm-zone elder`** quick check → point to the **`Why here?`** panel (warmth score, nearest heater, family co-seated).
- Click **`Wheelchair aisle seat`** quick check → point to accessible aisle table (`T09`/`T10`/`T21`/`T22`/`T33`/`T34`, 2-seat allocation).
- Click **`Feuding uncle check`** → highlight the dashed maroon feud arc connecting **Ramesh Sharma (Chacha)** and **Suresh Verma (Mama)** across separate tables (`separated` pill).
- Switch scenario pill to **`Heater Off · Infeasible`**, click **`Solve Seating`**.
- Pause 2 seconds on the maroon **`Conflict`** panel showing exact shortage numbers (`14` elders need non-draughty seats, `0` available, deficit `14`) and ranked fixes (`enable H1+H2`, `enable H2`, `portable heater near T22`, `relax elder_draughty`).
- Click **`Apply Fix: Turn Heaters On`** to snap cleanly back to a solved baseline plan.

**Spoken Narration:**
> "Every seat is explainable — no LLM guesswork. Click an elder to see **Why here?**: exact warmth zone, nearest heater, and family nearby. Click a wheelchair guest to confirm accessible aisle seating. Click **Chacha** and you'll see the feud arc keeping him separated from **Mama**.
> Now let's turn both heaters off and solve. Instead of failing silently, our deterministic conflict explainer reports the exact math: **14 elders need non-draughty seats, zero are available** — and ranks four concrete fixes. One click on **Apply Fix: Turn Heaters On** restores a feasible plan."

---

### 1:40–2:20 (40s) — Late RSVP Ripple

**On-Screen / Camera Cue:**
- Click any seated guest (e.g., an elder or favorite family table) and click **`Freeze / Printed Card`** so the lock badge appears.
- Click **`+ Late RSVP`** in the top bar.
- In the modal, confirm **`Freeze current elders before repairing?`** is checked, load the **5-guest demo family (`F_LATE_DEMO` — Kulkarni family: 2 adults, 1 elder age 74, 2 minors)**, and submit repair.
- When repair completes, highlight the **Ripple Diff** panel showing `+5` added, **`moved_count <= 12`** (typically `0`–`4` depending on flavor!), and **`frozen_moved = 0`** in emerald.
- Click one moved guest (if on `Comfort-first`/`Family-together`) or toggle to **`Fewest-changes`** to show minimal reprint disruption, and mention **`Export CSV`**.

**Spoken Narration:**
> "Now for the moment every wedding planner dreads. We lock a printed card with **Freeze / Printed Card**, then hit **+ Late RSVP** to add a last-minute family of five — two adults, a 74-year-old elder, and two kids. We keep elders frozen and run repair mode.
> Seconds later, all 405 guests have a valid seat, **zero frozen cards moved**, and the ripple diff stays well under 12 moved guests — zero moves on **Fewest-changes**, or just four on **Comfort-first** to keep the new family together. Planners can export the final sheet with **Export CSV**."

---

### 2:20–2:50 (30s) — AWS Step Functions Graph & Serverless Stack

**On-Screen / Camera Cue:**
- Switch to Tab 2 (**AWS Step Functions Console** → `SeatingStateMachine` graph definition). Trace `CheckMode` → `ValidateSolve` / `ValidateRepair` → `SolveMap` (`MaxConcurrency: 5`) → `PickBest` → `IsFeasible` (`hv == 0`) → `SavePlan` / `ExplainConflict`.
- Switch briefly to Tab 3 (**CloudWatch Logs**: `/aws/vendedlogs/states/shaadi-seating-solver-seating-workflow`) showing structured workflow logs.
- Switch briefly to Tab 4 (**DynamoDB `SeatingTable`**): point out single-table keys (`event#meta`, `plan#0001#meta`, `plan#0001#comfort`, `plan#0001#family`, `plan#0001#fewest_changes`).
- Flash `backend/template.yaml` or mention `ap-south-1`, Amplify Hosting, throttled HTTP API, reserved concurrency `5`, and zero NAT gateways.

**Spoken Narration:**
> "Under the hood, the entire app is serverless in **`ap-south-1`** via AWS SAM. The React UI on **Amplify Hosting** calls a throttled **HTTP API Gateway** into an API Lambda that invokes this **Step Functions Express** workflow via `StartSyncExecution`. It branches on solve vs. repair, fans out **five parallel seeds** in a `Map` state using 1769 MB Python 3.12 Lambdas with reserved concurrency, drops heavy payloads at `PickBest`, and either saves split plans to a **DynamoDB single-table** or runs `ExplainConflict` — all logged to **CloudWatch**."

---

### 2:50–3:00 (10s) — Close & Impact

**On-Screen / Camera Cue:**
- Cut back to the solved pavilion floor plan (`0` hard violations, warm glow around heaters). End cleanly on the hero view or a simple title card with the repo name.

**Spoken Narration:**
> "Deterministic math, zero hallucinated seats, real winter physics, and free-tier-friendly AWS serverless scale. That's **Shaadi Seating Solver** — so the whole family stays warm, close, and happily seated."

---

## Quick Post-Record Verification

- [ ] Total runtime is **<= 3:00 (180s)** (trim dead loading pauses if needed).
- [ ] All spoken numbers match the screen (`400` guests, `420` seats, `14` elders, `0` available with heaters off, `5` late RSVPs, `0` frozen moved, `<=12` moved, `ap-south-1`).
- [ ] Upload link works in an incognito browser (Public or Unlisted as required by Winter Hacks).
- [ ] Paste the verified video link into the submission form checklist in [HUMAN_TODO.md](HUMAN_TODO.md).
