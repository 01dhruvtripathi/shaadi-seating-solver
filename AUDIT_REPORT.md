# Independent Hackathon Audit Report — Shaadi Seating Solver (`v4-audited`)

**Audit Date:** 2026-12-19 23:23–23:41 IST (branch `audit` from `v4-win` `d09d232` → merged to `master`, tag **`v4-audited`**)  
**Target Deadline:** Sunday Dec 20, 2026, midnight IST (recommended submit buffer: **10:00 PM IST**).

## 1. Verdict: **CONDITIONAL GO** *(NO-GO until human AWS deploy + video + Builder Center complete)*
- **Engineering & correctness:** **PASS** — an independent pure-stdlib oracle (`tools/independent_check.py`, zero imports from `solver/`/`backend/`) verified **37/37 solver & offline plans + naive baseline with 0 mismatches**; full regression gate passed (**91/91 pytest @ 91% cov**, **44/44 Vitest**, **11/11 Playwright E2E**, **22/22 axe-core screens @ 0 crit/ser/mod**).
- **Bugs found & fixed:** All **P1** bugs fixed and regression-tested (`NaN`/`Infinity` JSON → HTTP 400, `GuestManagerModal` edits auto-persist on `Solve` + accurate `seatedGuests` summary, duplicate `seed-demo` double-click guard, stale `v3-ux` doc counts synced, total sustained cost framing corrected to `~$0.94–$1.09/hr`). **0 P0 bugs** found.
- **Submission blocker:** Local machine has **no `~/.aws` credentials or `AWS*` env vars**, so live AWS deployment (Rule A2), live `make test-live`, voiceover recording/upload (Rule A4), and AWS Builder Center student verification (Rule A6) remain **BLOCKED on human action**.

---

## 2. Requirement Matrix (A, B, D)

| ID | Requirement | Evidence (Command / File & Real Output) | Status | Sev | Fix |
|---|---|---|---|---|---|
| A1 | Winter/festive theme | Winter wedding pavilion warmth model, patio heaters, draughty doors/windows | **PASS** | — | — |
| A2 | Built with AWS (mandatory) | 16 SAM/CFN resources in `backend/template.yaml` + `frontend/amplify.yml`; **0 phantom services**. Live deploy unverified (`~/.aws` absent). | **BLOCKED** | P0 (human) | Follow `HUMAN_TODO.md` Steps 1–4 |
| A3 | Working project | Local stack `91/91` pytest, `44/44` Vitest, `11/11` Playwright E2E, `#judge` `6/6 passed` | **PASS** | — | — |
| A4 | Deliverables (repo, writeup, `<3:00` video) | `WRITEUP.md` (`536` words `<600`, `103` bullets `<120`), `VOICEOVER.md` (`372` words = `2:39.4` @ 140 wpm), 8 × `1920×1080` `.webm` clips (`6.37 MiB`) + `captions.srt` (`2,682 B`, 0 overlaps). Audio voiceover & upload pending human. | **PARTIAL** | P1 (human) | Record voiceover + upload video |
| A5 | Deadline Sun Dec 20 midnight IST | Target buffer 10:00 PM IST in `HUMAN_TODO.md` / `SUBMISSION_CHECKLIST.md` | **PASS** | — | Human submits |
| A6 | Student verification + profile | Listed in `HUMAN_TODO.md` | **BLOCKED** | P0 (human) | Verify on AWS Builder Center |
| A7 | Visible AWS services in demo | Header & footer badges, `AwsPanel` inline SVG + timings + cost estimate, `07_aws_panel.webm` (inspected frame `clip_07.png`) | **PASS** | — | Add live SFN screenshot post-deploy |
| B1 | Seat 400 guests at winter wedding | `independent_check.py`: `400` guests (`405` repair), `42` tables / `420` seats (`T01–T40` + Reserve `T41–T42` for `406`/`411` seat-equivs) | **PASS** | — | — |
| B2 | Grandparents away from draught | `14/14` elders (`71–86`) in warm zone (`T15,T21,T22,T28`, warmth `3.1558–3.2698`) in `comfort`; `10` warm / `4` neutral in `family`/`fewest_changes`; `0` draughty | **PASS** | — | — |
| B3 | Wheelchair space (accessible, max 2, 2 seats) | `6/6` WC at `T09,T10,T21,T22,T33` (`accessible=True`, max `2`/table), `seat_accounting_ok=True` | **PASS** | — | — |
| B4 | Two uncles at separate tables | `G001` Ramesh Sharma / `G003` Suresh Verma: `comfort` **`T02`/`T01`**, `family` `T06`/`T27`, `fewest_changes` `T03`/`T08`; all `5/5` feud pairs apart | **PASS** | — | — |
| B5 | Hard part 1: scarce warm tables | `4` warm tables / `40` seats (`14/40 = 35%` elders, `39/40 = 97.5%` warm seat-equiv util) | **PASS** | — | — |
| B6 | Hard part 2: late family of 5 RSVP | `F_LATE_DEMO` (`G401–G405`, incl. elder `Pooja Kulkarni` 74 + 2 minors) all seated at warm `T28` (`3.1992`); **`4` moved, `0/40` frozen moved, `0` violations** | **PASS** | — | — |
| B7 | Stack: Amplify, Step Functions, Lambda | All 3 defined in `template.yaml` / `amplify.yml` / `seating_workflow.asl.json` | **PASS** (IaC) | — | Live deploy pending creds |
| D-Hard/Soft | All hard/soft rules & features | Warmth heatmap, Why here, 3 flavors, repair+lock+ripple, conflict explainer (`4` fixes), EN/HI (`269` keys), CSV import, manual move+parity (`1,000/1,000`), undo/redo, place cards, `#judge`, `AwsPanel`, offline banner, `/health` | **PASS** | — | Minor P2 Hindi sub-labels left |
| D-Budgets | Solve `<30s` E2E, entry `<450 kB` raw | Local `solve` `~2.2–2.9s` (`SA_V2 comfort` `0.151s`); entry **`index-BYvK8zYV.js` = `346.10 kB` raw / `102.93 kB` gzip** (`<= 450 / 110 kB`) | **PASS** | — | — |
| D-Sec/IaC | IAM, CORS, throttling, stdlib, audits | `sam validate --lint` 0, `cfn-lint` 0, `bandit -ll` 0 med/high (1 Low `B311` deterministic `random`), `pip-audit` 0, `npm audit` 0, secret scans CLEAN, `dist_src/requirements.txt` = `0 B` | **PASS** | — | — |
| S3-Cost | Worst-case cost framing | `SolveWorker` compute alone = `$0.518/hr`; total sustained `10 req/s` (`36k req/hr`) ≈ **`$0.94–$1.09/hr` outside free tier** (`$0.00` inside free tier) | **PASS** (fixed) | P1 | Relabeled in docs |
| S3-Live | Live AWS `/health`, EventBridge, `test-live` | `~/.aws` absent | **BLOCKED** | P0 (human) | Run `scripts/deploy.sh` + `make test-live` |
| S4-Docs | No stale metrics, 106 links valid | Synced `90/44/11/22/269`, `stale_hits=0`, `106/106` relative links valid, `0` junk/TODO | **PASS** (fixed) | P1 | Synced across 9 files |
| S5-Video | `VOICEOVER` `<2:55`, 8 clips inspected | `372` words = `2:39.4 @ 140 wpm`; 8 VP9 `1920×1080` clips (`124.64s` sum, `6.37 MiB`), middle frames clean (0 errors/offline banners) | **PASS** (editor note) | P2 | Raw clips `45s` shorter than VO; note freeze-frame/single-take |

---

## 3. Independent Oracle Results (`tools/independent_check.py`, 0 `solver/`/`backend/` Imports)

| Suite | Plans Checked | Oracle vs Solver `hv` | Warmth Mismatches | Result |
|---|---:|---|---|---|
| `demo_baseline.json` (seeds `101..505` × 3 flavors) | 15 | **15/15** (`0 == 0`) | 0 | **PASS** |
| Repair `F_LATE_DEMO` (5 guests, 40 frozen, 5 seeds × 3 flavors) | 15 | **15/15** (`0 == 0`, `mv=4/4`, `frz_mv=0/0`) | 0 | **PASS** |
| `demo_heater_off.json` (seed `101` × 3 flavors) | 3 | **3/3** (`14 == 14`, all `elder_draughty`) | 0 | **PASS** |
| `offline_sample.json` (3 baseline + 1 repair) | 4 | **4/4** (`0 == 0`, repair `mv=4/4`, `frz_mv=0/0`) | 0 | **PASS** |
| Naive sequential list-order baseline | 1 | **1/1** (`16 == 16`) | 0 | **PASS** |

Negative self-test on injected violations caught `capacity`, `elder_draughty`, `feud`, `frozen_moved`, `missing_assignment`, `unknown_table`, `wheelchair_inaccessible`, `wheelchair_over_limit`, and `minor_without_guardian` (exit 1).

---

## 4. Discrepancies Found: Prior Report Claim vs Reproduced Measurement

| Location | Prior Claim | Reproduced Reality | Resolution |
|---|---|---|---|
| `README.md`, `WRITEUP.md`, `JUDGES.md`, `IMPACT.md`, `VOICEOVER.md`, `captions.srt` | `86/86` pytest, `34/34` Vitest, `7/7` E2E, `14/14` axe, `256/256` EN/HI | **`90/90` → `91/91`** pytest, **`44/44`** Vitest, **`11/11`** E2E, **`22/22`** axe, **`269/269`** EN/HI | **Fixed (P1)** — synced all 9 files (note: final run added 1 regression test → **`91/91`** pytest!) |
| `README.md`, `JUDGES.md`, `WRITEUP.md`, `FINAL_REPORT.md` | Worst-case `~$0.52/hr` | `$0.518/hr` is *SolveWorker compute only*; total sustained `10 req/s` ≈ **`~$0.94–$1.09/hr`** outside free tier | **Fixed (P1)** — clarified everywhere |
| `FINAL_REPORT.md:20` | `20/10` throttling | `10 req/s` rate / `20` burst | **Fixed (P2)** — standardized |
| `FINAL_REPORT.md:39-41` | `comfort` `5.04 ms/1k` (`0.164s`) | Final run `4.63 ms/1k` (`0.151s`); `v4-win` standalone `4.58` | Normal run-to-run jitter (costs identical: `301.71 / 656.48 / 706.72`) |
| `FINAL_REPORT.md:21` | `bandit` OK | `-ll` has 0 med/high; unscoped has 1 Low (`B311` deterministic `random` at `solver/anneal.py:1947`) | Documented (intentional seeded PRNG) |
| `captions.srt` byte size | `2,625 B` | `2,682 B` (after `"Ninety"` edit + CRLF) | **Fixed** |

---

## 5. Adversarial Test Table (`tools/adversarial_check.py` + Browser Auditor)

- **API / Solver / XSS / CSV (`tools/adversarial_check.py`, 103 checks):** **`94 PASS | 1 FAIL (P2) | 8 WARN (P2) | 0 P0 | 0 P1`** (after fixing `NaN`/`Infinity` JSON constants!).
  - Verified clean 400/404/no-leak on: malformed/empty/`[]`/`null`/deep-nested JSON, **5 MB body** (`1.9ms`, server stays alive), `1,001` guests, duplicate IDs, negative/150/bool/float ages, unicode/SQLi/XSS payloads, unknown `Origin` CORS preflight (no `ACAO`), 15 rapid concurrent HTTP requests (`15×200`), 4 concurrent `moto` DynamoDB version saves (`[1,2,3,4]`), all-400-locked repair (`hv=0, moved=0`), 0-free-seats+1 (`deficit=1`), 15-person family/10-seat tables, K12/K25 feud cliques (`0.000s`), 0/1 guests, 0 tables, 0 dangerous DOM XSS sinks across 34 files, CSV `=+\\-@\\t\\r` neutralization.
- **Browser Adversarial (S2-UI & S6, 83 steps, `0` console errors, `0` HTTP `>=400`):**
  - Double-click `Solve Seating`: **PASS** (1 request). Double-click `Try the demo wedding`: **Fixed (P1)** via `seedInFlightRef`.
  - Mid-solve navigation (`#judge` + reload), Undo past empty, illegal elder move to `T40` + Undo (reverted table AND `Why here?`!), `200%` zoom sim (`640×400`), keyboard Tab navigation: **PASS**.
  - XSS (`<img src=x onerror="window.__xss=1">`, `=1+1`): **Security PASS** (`0` scripts/alerts, plain text everywhere, CSV `'=1+1`).
  - `GuestManagerModal` added guest unseated after `Solve Seating`: **Fixed (P1)** via `guestsDirtyRef` auto-persist + honest `seatedGuests` summary.
  - `320×700` clean load: **PASS** (`304.67px <= 320px`, 0 overflow; transient desktop→320px live-resize overflow logged P2).
  - `#judge` `6/6 passed`, `Compare` (`18` vs `0` on post-late-RSVP `410` guests), `AwsPanel` active SVG + timing bars + `"estimate"`, NO offline banner when live: **PASS**.

---

## 6. Judge Scorecard (Skeptical Winter Hacks Judge, 1–10)

| Criterion | Score | Evidence | Biggest Weakness | Skeptical Judge (2 sentences) |
|---|---:|---|---|---|
| **C1. Idea & Impact** | **9 / 10** | Real Indian winter-wedding pain, physical warmth model, Late RSVP minimal ripple (`mv=4, frz=0`), `IMPACT.md` 3 personas, zero fake stats | Demo venue uses 42 tables (2 Reserve) instead of strictly 40 | "This immediately clicks with anyone who has survived an Indian wedding seating chart. Adding 2 reserve tables is mathematically honest, though real planners might ask how you handle a hall hard-capped at 40 tables." |
| **C2. Built on AWS** | **6 / 10** *(local)* / **9 / 10** *(once deployed)* | 16 SAM resources (`template.yaml`), Express SFN `StartSyncExecution` ×5 Map, DynamoDB single-table, EventBridge warmer, CW dashboard/alarms, `ap-south-1` pricing | **Not yet live-deployed** (no `~/.aws` creds in audit env) | "The SAM architecture, Express fan-out, and least-privilege IAM are genuinely strong — zero fluff services. Until I see a live Amplify URL and an actual Step Functions execution screenshot from `ap-south-1`, this stays a promise on paper." |
| **C3. Design & Usability** | **8.5 / 10** | Warm maroon/marigold/ivory theme, heatmap + non-color glyphs, `Why here?`, `22/22` axe screens `0` crit/ser/mod, Place cards, EN/HI, `375px` clean | Incomplete Hindi translation inside `Seat Inspector` / `FloorPlan` & dense toolbar | "Gorgeous visual craft and great plain-language explanations, especially the conflict panel and ripple preview. Switching to Hindi still leaves half the inspector in English, and a first-timer sees a lot of buttons at once." |
| **C4. Execution** | **9 / 10** | Independent oracle **37/37 0 mismatches**, `91/91` pytest (`91%` cov), `1,000/1,000` rule parity, `44/44` Vitest, `11/11` E2E, `4.63 ms/1k`, fresh clone verified, security scans clean | Minor P2s (`null→"None"`, leading-space CSV formula edge, `ALLOW_HEADERS` parity) + no live URL yet | "Engineering rigor is unusually high for a hackathon — pure stdlib solver, independent parity tests, real adversarial handling, and fast runtimes. Just deploy it live and make sure `make test-live` passes before submitting." |
| **C5. Demo Video** | **7.5 / 10** | `VOICEOVER.md` `2:39.4` @ 140 wpm, 8 crisp `1920×1080` `.webm` clips (`6.37 MiB`), `captions.srt` 0 overlaps, `cover-1280x720.png` | Raw clips total `124.64s` (`45s` short of `170s` VO) & **voiceover not recorded/uploaded yet** | "The shot list, script, and crisp 1080p clips make recording easy, and the cover image pops. You still need to record your voiceover, pace the shorter clips cleanly, and show the live AWS Step Functions console graph." |

**Top 5 Fixes Ranked by Score Gain / Hour:**
1. **Deploy live on AWS `ap-south-1` + Amplify + capture Step Functions execution graph screenshot** (~45 min → **+3.0 on C2, +0.5 on C4/C5**).
2. **Record & upload 2:45–2:55 demo video with live URL & SFN graph clip** (~45 min → **+2.0 on C5**).
3. **Complete Hindi strings in `WhyHerePanel` & `FloorPlan` legend** (~30 min → **+0.5 on C3**).
4. **Tighten `csv.ts` leading-whitespace formula regex + `AwsPanel` `https://` URL check + `template.yaml` `X-Request-Id` CORS `AllowHeaders`/`ExposeHeaders`** (~20 min → **+0.3 on C4**).
5. **Reject `null`→`"None"` coercion & underscore ints (`1_0`) + self-feud check inside `solver/cost.py`** (~30 min → **+0.2 on C4**).

---

## 7. Fixes Applied vs Deferred

- **Applied & regression-tested on `audit` (final `scripts/test_all.sh --with-audit --with-e2e` EXIT 0, `6m31s`: `91/91` pytest @ `91%` cov, `44/44` Vitest, `11/11` Playwright E2E, `22/22` axe `0/0/0`, entry `346.10 kB` raw / `102.93 kB` gzip):**
  1. `backend/lambdas/api_handler.py` (`_reject_non_finite_json` passed to `json.loads`) + `tests/test_win_contract.py` (`test_non_finite_json_constants_rejected_400`) — eliminated all 4 **P1** `NaN`/`Infinity` HTTP 500 crashes.
  2. `frontend/src/App.tsx` (`guestsDirtyRef` auto-persist on `Solve`, accurate `seatedGuests` summary, `seedInFlightRef` double-click guard) — fixed **P1** unseated `GuestManagerModal` guest bug & duplicate `seed-demo`.
  3. 9 docs/media files (`README.md`, `WRITEUP.md`, `JUDGES.md`, `IMPACT.md`, `VOICEOVER.md`, `assets/video/captions.srt`, `DEMO.md`, `HUMAN_TODO.md`, `FINAL_REPORT.md`) — synced stale `v3-ux` metrics to `v4-win` (`stale_hits=0`), fixed `~$0.94–$1.09/hr` total sustained cost framing, standardized `10 req/s` rate / `20` burst.
  4. Added standalone audit tools `tools/independent_check.py` & `tools/adversarial_check.py`.
- **Not applied (P2 / out of scope / frozen contract):** `null` → `"None"` coercion in frozen `solver/models.py`, 500-char guest name cap, `1_0` underscore int parsing, `DELETE /health` 501 HTML in `local_api.py`, direct `solver/cost.py` self-feud ignore (API/explainer already catch), `AwsPanel.tsx` `console_url` scheme regex & unused `seeds`, `csv.ts` leading-space/newline formula prefix, `template.yaml` `AllowHeaders`/`ExposeHeaders` `X-Request-Id`, `VOICEOVER` Scene 2 CSV mention, partial Hindi in `WhyHerePanel`/`FloorPlan`, toast entity note, transient desktop→320px resize overflow.

---

## 8. Human-Only Checklist Remaining
Full copy-paste commands in [HUMAN_TODO.md](HUMAN_TODO.md):
1. Configure AWS CLI (`ap-south-1`, SSO/least-privilege IAM) + set AWS Budgets alert.
2. Deploy SAM stack (`bash scripts/deploy.sh`, set `AMPLIFY_ORIGIN`), verify `GET /health`, EventBridge warmer, CloudWatch dashboard/alarms, capture Step Functions graph screenshot.
3. Run `make test-live API_URL=... ORIGIN=... SFN_ARN=...` (`<= 30` reqs) and spot-check live Amplify URL (no offline banner).
4. Complete **AWS Builder Center student verification** + profile picture & bio.
5. Record calm voiceover using `VOICEOVER.md` + `assets/video/*.webm` (`< 3:00`), upload video, replace URL slots in `README.md` / `WRITEUP.md`.
6. Confirm GitHub repo is **public** & secret-free; add any teammates (team locks on submit!).
7. Submit Winter Hacks form before **Sunday Dec 20, 2026, 10:00 PM IST** (hard midnight deadline).
