# Shaadi Seating Solver — Final Report (`v3-ux`)

Generated: 2026-12-19 IST (branch `ux`, base `v2-hardened` -> `b5a5f04`, `v1-baseline` -> `6f8c0d4`; target submission buffer: **Sunday Dec 20, 2026, 10:00 PM IST**).

All metrics below match [`UX_LOG.md`](UX_LOG.md), [`HARDEN_LOG.md`](HARDEN_LOG.md), and the unified verification gate (`bash scripts/test_all.sh --with-audit --with-e2e`, **exit 0 in `5m0s`**). `solver/*.py` and `tests/golden/baseline_golden.json` are **100% untouched** vs `v2-hardened` (0 diff).

---

## Full Test Matrix (`v3-ux`)

| # | Test Category | Command / Tool | Status | Exact Result & Coverage |
| ---: | --- | --- | --- | --- |
| 1 | Python unified suite (unit, 10k fuzz, golden, edge, contract, moto, resilience, UX `POST /events` + lock-honor) | `COVERAGE_CORE=sysmon pytest -v tests/ --cov=solver --cov=lambdas` | **PASS** | **86/86 passed (`108.55s`)**, **91% TOTAL coverage** (`5,192` stmts, `485` miss) |
| 2 | Property-based (`hypothesis`) | `tests/test_matrix_solver.py` | **PASS** | **30/30** deterministic examples (`hv=0`, `frozen_moved=0`, seed determinism) |
| 3 | Golden regression snapshot | `tests/golden/baseline_golden.json` | **PASS** | Exact match across seeds `101..505` × 3 flavors (**+0.00 delta vs v1/v2**) |
| 4 | Scale matrix & T3/T4 | `scripts/benchmark_solver.py` + `tests/test_matrix_solver.py` | **PASS** | **12/12** (`100/250/400/500` × `8/10/12`, max `0.487s` ≤ `9.0s`); T3 **15/15** `hv=0, mv=4, frz=0, late=['T28']` (`0.007s`); T4 auto-apply **3/3** `hv=0` |
| 5 | Additive `POST /events` & `POST /solve` locking | `tests/test_ux_contract.py` | **PASS** | `8/8` passed: `event_io.schema.json`, `moto` DDB roundtrip, unguessable `shaadi-<16-hex>`, validation 400s, `0` locked moved on `POST /solve` across all 3 flavors |
| 6 | Staging, IaC lint & ASL checks | `stage_backend.py`, `sam validate --lint`, `cfn-lint` | **PASS** | `20` files (`754.9 KB`), 0-byte `requirements.txt`; `sam validate --lint` **exit 0**; `cfn-lint` **exit 0** |
| 7 | Live AWS smoke verification (`ap-south-1`) | `scripts/test_live.py` (`make test-live`) | **BLOCKED (scripted)** | `~/.aws` & `AWS*` env vars absent; `<= 30`-req script ready (see [HUMAN_TODO.md](HUMAN_TODO.md)) |
| 8 | Security & static scans | `bandit`, `pip-audit`, `npm audit`, secret scan | **PASS** | `bandit -ll -q` **OK**; `pip-audit` **0 vulns**; `npm audit` **0 vulns**; working-tree secret scan **CLEAN** *(final git-history scan runs before merge)* |
| 9 | Frontend build & Vitest (incl. parity & i18n) | `tsc --noEmit && vite build` + `vitest run` | **PASS** | Build `2.24s`; **5/5 files, 34/34 passed** (`3.43s`), incl. **`1,000/1,000` Python↔TS rule parity** (0 mismatches, `85ms`) & **256/256** EN/HI key parity |
| 10 | Bundle budget | `node frontend/scripts/check_bundle.mjs` | **PASS** | Entry `index-zEb5NJIw.js`: **`325.78 kB` raw / `97.48 kB` gzip** (`<= 400 kB / 110 kB`); largest lazy `19.35 kB` raw; 11 chunks total `427.92 kB` raw (`134.46 kB` gzip) |
| 11 | Playwright E2E (`1280×800` + `375×812`) | `CI=1 npx playwright test --retries=0` | **PASS** | **7/7 passed (`1.6m`)**: CSV `405` rows, `moved_count=4`, `frozen_moved_count=0`, offline Retry, mobile `375/375` |
| 12 | Accessibility (`@axe-core/playwright`) | 14 screens across `app.spec.ts` & `ux.spec.ts` | **PASS** | **14/14 screens: 0 critical / 0 serious / 0 moderate** |
| 13 | Mutation testing (`mutmut` on `solver/cost.py`) | Optional cap item | **SKIPPED** | `cost.py` has `98%` line coverage + 10k-move exact oracle fuzz |

**Exact Per-Module Python Coverage (`91%` TOTAL — `5,192` stmts, `485` miss):**

| `solver/` Module | Cov % | `lambdas/` Module | Cov % |
| --- | ---: | --- | ---: |
| `config.py` | **99%** | `explain_conflict.py` | **94%** |
| `cost.py` | **98%** | `save_plan.py` | **93%** |
| `models.py` | **97%** | `api_handler.py` | **91%** |
| `warmth.py` | **97%** | `common.py` | **91%** |
| `conflict.py` | **87%** | `solve_worker.py` | **91%** |
| `anneal.py` | **86%** | `pick_best.py` | **85%** |
| `explain.py` | **82%** | `local_api.py` | **82%** |
| | | `validate.py` | **78%** |

---

## Solver Benchmark: v1 vs v2/v3

`data/demo_baseline.json` (`400` guests, `42` tables / `420` seats), Python `3.12.10`, `20` seeds.

| Run / Flavor | Mean Cost | Feasible | Mean Wall Time | ms / 1000 Moves | Speedup vs v1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `SA_V1(20)` — `comfort` (v1 ref) | `301.71` | 20/20 | `0.666s` | `10.24` (`9.02–15.16`) | baseline |
| **`SA(20)` — `comfort` (`v3-ux` gate)** | **`301.71`** | **20/20** | **`0.149s`** | **`4.59`** | **`-55.2%` (`2.23×`)** |
| **`SA(20)` — `family` (`v3-ux` gate)** | **`656.48`** | **20/20** | **`0.131s`** | **`4.04`** | — |
| **`SA(20)` — `fewest_changes` (`v3-ux` gate)** | **`706.72`** | **20/20** | **`0.096s`** | **`2.95`** | — |

- Scale matrix (`100/250/400/500` × `8/10/12`): **12/12 PASS**, max `0.487s` (`<= 9.0s` budget).
- T3 Repair (`F_LATE_DEMO` 5 guests, 40 frozen): **15/15** `hv=0, mv=4, frz=0, late=['T28']` (`0.007s`).
- T4 Conflict auto-apply: **3/3** (`heater_off`, `wc_shortage`, `cap_shortage`) → `hv=0`.

---

## Usability Testing: Round 1 (Before) vs Round 2 (After)

Persona: first-time non-technical wedding planner, `1280×800`, zero instructions ([`UX_LOG.md`](UX_LOG.md)).

| Task | Round 1 (Before) | Round 2 (After Fixes) |
| --- | --- | --- |
| 1. Load demo & seat 400 guests | **PASS** (3 CTAs; jargon `seat-eq`/`iters`/`Move penalty`) | **PASS** (`seats used`, `steps`, `Disruption cost` verified) |
| 2. Find Nani's table & why | **PASS** (2 clicks; `Priyanka Agarwal` at `T28` warm) | **PASS** (unchanged) |
| 3. Import CSV with 3 bad rows | **HESITATION** (stale `"Solved…"` banner; toast overlapped `हिंदी`) | **PASS** (`"Saved 405 guests — click Solve Seating when ready."`, bottom-right toast) |
| 4. Late RSVP (family of 5) | **PASS** (`"One-Click Judge Demo"` / `"Move penalty"` jargon) | **PASS** (`"Quick Demo Family of 5"`, `Preview who moves` clean) |
| 5. Manual move + rule reason | **HESITATION** (stale `T22` reasons in `"Why here?"` after moving to `T40`) | **PASS** (live `"Moved manually from T22 to T40."` + cold/door rule reason; Undo restored) |
| 6. Lock guest & re-solve | **FAIL** (locked `Vikram Kapoor` moved — `POST /solve` ignored `frozen_ids`) | **PASS** (locked `Priyanka Agarwal` stayed at **`T28`** across all 3 flavors, `0 locked moved`) |
| 7. Switch to Hindi & back | **HESITATION** (partial Hinglish on KPIs, toolbar, tabs) | **PASS** (header, toolbar, summary, KPIs & flavor tabs Hindi; guest names untouched) |
| 8. Copy WhatsApp / Export / Print cards | **FAIL** (no WhatsApp label; `window.print()` blocked with no preview) | **PASS** (`"Copy summary (WhatsApp)"` + `Table Place Cards (42 tables)` preview modal) |
| 9. Destructive Reset confirmation | **PASS** (`alertdialog` Cancel kept all 410 guests) | **PASS** (unchanged) |

- **Top 5 fixes:** (1) Additive `frozen_ids`+`current_assignment` on `POST /solve` (`0` locked moved); (2) clear stale import banner + live manual-move `"Why here?"` reasons; (3) on-screen `PlaceCardsPreviewModal` + WhatsApp label; (4) bottom-right `ToastHost` + plain-language copy cleanup; (5) expanded `256/256` EN/HI dictionary.
- **Round 2 errors:** **`0` console errors, `0` HTTP errors (`>= 400`).**

### Nielsen's 10 Heuristics Summary

All 10 heuristics addressed (`UX_LOG.md`): visibility of status (3-step solve, fresh import/move text), real-world language (`seats used`, `Disruption cost`, Hindi), user control & freedom (20-step Undo/Redo, Reset cancel, Place Cards preview), consistency (bottom-right toasts, WhatsApp label, EN/HI parity), error prevention (lock-honoring re-solve, `alertdialog`, CSV skip-bad-rows), recognition (search dropdown, non-color glyphs, tooltips), efficiency (keyboard nav, `Ctrl+Z`, drag-drop), minimalist aesthetic (warm maroon/marigold/ivory), error recovery (CSV fix hints, ConflictPanel `Apply Fix`, API-down Retry), and documentation (`HelpTooltip`, 5-step `GuidedTour`, `DemoStoryBar`).

---

## Project Brief Alignment

| Exact Prompt Requirement | Verified Status |
| --- | --- |
| **Shaadi Seating Solver** | **YES** — exact title & hero branding |
| **Seat 400 guests at a winter wedding** | **YES** — `400` guests, `42` tables (`40` main + `2` Reserve = `420` seats), winter pavilion |
| **Give grandparents a spot away from the draught** | **YES** — `14/14` elders at warm tables; draughty blocked as hard rule |
| **Leave space for wheelchairs** | **YES** — `6/6` wheelchair users at accessible central-aisle tables (2 seats each, max 2/table) |
| **Keep those two uncles at separate tables** | **YES** — `Chacha`/`Mama` + `4` extra feud pairs with arc overlay |
| **Hard part: same warm tables + last-minute family RSVP** | **YES** — scarce `40`-seat warm zone + `Late RSVP` repair (`+5 / 4 moved / 0 frozen` at `T28`) + `Preview who moves` |
| **AWS services highlighted** | **YES** — **Amplify · Step Functions · Lambda** (+ DynamoDB, HTTP API, CloudWatch, SAM in `ap-south-1`) |

---

## Live Endpoints & ARNs

- **Live API URL / State Machine ARN / Amplify URL:** *Not yet deployed — pending human AWS credentials (`ap-south-1`).*
- **Verification command once deployed:** `make test-live API_URL="<ApiUrl>" ORIGIN="<AmplifyUrl>" SFN_ARN="<StateMachineArn>"` (uses [`scripts/test_live.py`](scripts/test_live.py), `<= 30` HTTP requests).
- **Local verified endpoints:** `http://127.0.0.1:4173/` (`vite preview`) + `http://127.0.0.1:8787` (`py -3.12 -m backend.lambdas.local_api --port 8787`).

---

## Cuts & Known Limitations

- **Live AWS Test #10 blocked on creds:** `~/.aws` and `AWS*` env vars absent locally; scripted in `scripts/test_live.py` (`<= 30` reqs).
- **Lighthouse CLI not installed:** Verified via `@axe-core/playwright` (`14/14` screens `0/0/0` crit/ser/mod) + bundle budget check.
- **Optional `mutmut` (Test #15) skipped:** `solver/cost.py` has `98%` line coverage + 10k-move exact oracle fuzz.
- **No auth on shareable `?event=<id>` links:** Uses unguessable `shaadi-<16-hex>` IDs (`secrets.token_hex(8)`); do not store sensitive PII beyond planning/demo data.
- **Minor untranslated Hindi sub-labels:** A few sub-elements inside `WhyHerePanel` and `FloorPlan` remain English while header, toolbar, summary, KPIs, flavor tabs, and modals translate cleanly.
- **Total lazy-split JS size:** All `11` JS chunks total `427.92 kB` raw (`134.46 kB` gzip); initial entry chunk is **`325.78 kB` raw / `97.48 kB` gzip** (`<= 400 kB / 110 kB`).
- **Explicit CORS origin required on deploy:** Pass `AMPLIFY_ORIGIN=<AmplifyUrl>` (no `*` default).

---

## Rollback & Teardown

```bash
# Rollback options
git checkout v2-hardened && bash scripts/deploy.sh
git checkout v1-baseline && bash scripts/deploy.sh

# Post-hackathon teardown (after judging ends)
sam delete --stack-name shaadi-seating-solver --region ap-south-1
```

*(Also delete the Amplify app from AWS Console after judging ends. Full human steps in [HUMAN_TODO.md](HUMAN_TODO.md), including the **Sunday Dec 20, 2026 10:00 PM IST** submission buffer.)*
