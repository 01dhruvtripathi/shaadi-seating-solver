# Real-World Impact — Shaadi Seating Solver

This document focuses on concrete wedding-day problems from the project brief and how each workflow solves them. It intentionally contains **no fabricated user counts, invented time-savings percentages, or fake testimonials**.

---

## Persona 1: Family Hosting a Winter Wedding

**Pains from the brief:**
- **Draught protection for grandparents:** Outdoor or semi-enclosed winter pavilions put patio heaters in the center and cold draughts near entrance doors and windows. In the demo baseline (`400` guests, `42` tables), only **`4` tables (`40` seats)** sit in the warm zone for **`14` elders**.
- **Wheelchair space near the aisle:** Each wheelchair guest needs **2 seat-equivalents** (max 2 wheelchairs per table) at accessible central-aisle tables — easy to miss when counting heads on paper.
- **Two feuding uncles:** `Ramesh Sharma (Chacha)` and `Suresh Verma (Mama)` (plus 4 other rival pairs in the demo) cannot share a table.
- **Last-minute RSVPs after cards are printed:** A late family of five (`Mohit`, `Supriya`, elder `Pooja Kulkarni` age 74, and two minors) shows up after place cards are already printed and locked.

**How Shaadi Seating Solver helps:**
- Models physical heaters, doors, and windows as a **2D warmth heatmap** with non-color glyphs (flames for warm, snowflakes/hatching for draughty) so grandparents are never stuck by a door (`14/14` elders warm in `Comfort-first`).
- Treats wheelchair aisle access, minor guardians, feud separation, and frozen printed cards as **hard rules** (`0` violations on feasible layouts).
- Lets families click **`Why here?`** on any guest to read plain-language reasons and view dashed feud arcs separating rival uncles.
- Repairs late RSVPs around locked cards: adding the 5-guest Kulkarni family moves only **`4` guests** (`0` frozen moved), keeping the entire family together at warm table **`T28`**.
- Supports **English and हिंदी** (`269/269` translated keys) while leaving guest names untouched so grandparents and relatives can read the chart directly.

---

## Persona 2: Small-Town Wedding Planner

**Pains:**
- Guest lists arrive as messy spreadsheets with missing ages, typos, or conflicting family notes.
- Re-assigning tables manually creates hidden rule breaks — in the 400-guest demo, simple sequential list-order seating produces **`16` broken hard rules** (`7` draughty elders, `6` misplaced wheelchair guests, `3` feud clashes) and splits **`27` families**.
- Families coordinate over WhatsApp and expect printable table cards, not JSON exports.

**How Shaadi Seating Solver helps:**
- **Forgiving CSV import** detects headers, skips bad rows instead of blocking the entire import, and prints plain-language fix hints per row.
- **Drag-and-drop / click-to-move** gives **0 ms instant feedback** in the browser via a pure TypeScript rule checker mathematically verified at **`1,000/1,000`** parity with the Python solver — backed by **20-step Undo/Redo** and lock-honoring re-solve (`0` locked guests moved across all 3 flavors).
- **`Compare with simple seating`** shows families concretely why manual list order breaks down vs the optimized plan.
- **`Copy summary (WhatsApp)`**, **`Export CSV`**, optional **ceremony table names** (`T01 · Haldi`, `T02 · Mehendi`, etc.), and the on-screen **`Table Place Cards (42 tables)`** preview modal fit directly into existing planner workflows.
- **Shareable `?event=<id>` links** (`POST /events` with unguessable `shaadi-<16-hex>` IDs) let planners share read-and-review plans across devices without requiring accounts.

---

## Persona 3: Banquet Hall & Venue Manager

**Pains:**
- A patio heater trips offline or an aisle table gets lost right before the event, turning the seating chart mathematically impossible.
- Explaining *why* a chart cannot work — without guessing or blaming the host — is slow and tense.

**How Shaadi Seating Solver helps:**
- Instead of failing silently or returning a broken table map, **Step Functions** branches (`hv > 0`) straight into **`ExplainConflict`**.
- Reports exact numeric shortfalls — e.g. when both heaters are off: **`14` elders need non-draughty seats, `0` available (deficit `14`); `0` warm seats available**.
- Ranks **4 concrete fixes** (`Re-enable heater(s) H1 and H2` restores `+230` non-draughty and `+40` warm seats; single-heater option; portable heater near `T22`; shawl/blanket rule relaxation), and one click on **`Apply Fix`** re-solves cleanly to **`0` broken rules**.
- Runs on **zero-always-on serverless AWS** (`ap-south-1`, `PAY_PER_REQUEST` DynamoDB, template default reserved concurrency `5`; deployed live unreserved inside account quota `10`) so small venues pay nothing while idle.
