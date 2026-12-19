# Solver Benchmarks — Shaadi Seating Solver

Every figure in this document is measured directly by [`scripts/benchmark_solver.py`](scripts/benchmark_solver.py), [`scripts/gen_win_assets.py`](scripts/gen_win_assets.py), and [`HARDEN_LOG.md`](HARDEN_LOG.md) on **Python 3.12.10** against **`data/demo_baseline.json`** (`400` guests, `42` tables / `420` seats incl. `T41–T42` Reserve, `4` warm tables / `40` warm seats, `14` elders, `6` wheelchair users, `25` minors, `110` families, `5` feud pairs). No numbers are extrapolated or fabricated.

---

## 1. 20-Seed Comparison Across All 3 Flavors (`demo_baseline.json`)

Seeds: `101, 202, …, 2020` (`20` runs per flavor).
- **`naive` (list-order baseline):** deterministic sequential seating (`scripts/gen_win_assets.py` matching [`frontend/src/utils/naiveBaseline.ts`](frontend/src/utils/naiveBaseline.ts)); checks seat load only (`1 + wheelchair_extra_seats`), ignoring warmth, wheelchair access, feuds, and minor guardians. Evaluated once across all 3 flavor weightings: **`16` hard violations** (`elder_draughty: 7`, `feud: 3`, `wheelchair_inaccessible: 6`), **`2/14` elders warm**, **`27/110` families split**.
- **`SA_V1` reference:** recorded on branch `master` tag `v1-baseline` (`HARDEN_LOG.md`, `FINAL_REPORT.md`, `comfort` flavor).
- **`LB` (relaxation lower bound):** strictly valid mathematical relaxation computed by `compute_lower_bound()` in `scripts/benchmark_solver.py`, ignoring coupling constraints (feuds, exact capacities, guardians). Gap = `(SA_V2 mean − LB) / SA_V2 mean`.

| Flavor | Method | Mean Cost | Min Cost | Max Cost | Hard Violations / Feasible | Mean Wall Time | ms / 1000 Moves (min–max) | Relaxation LB / Gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `comfort` | `naive` (list-order) | `2,853,607.27` | `2,853,607.27` | `2,853,607.27` | `16` (`0/1`) | — | — | — |
| `comfort` | `random` (20 seeds) | `6,534,133.52` | `5,109,377.95` | `8,559,089.60` | `> 0` (`0/20`) | — | — | — |
| `comfort` | `greedy` (20 seeds) | `632.37` | `632.37` | `632.37` | `0` (`20/20`) | — | — | — |
| `comfort` | `SA_V1` (v1 ref, 20) | `301.71` | `301.71` | `301.71` | `0` (`20/20`) | `0.666s` | `10.24` (`9.02–15.16`) | — |
| **`comfort`** | **`SA_V2` (current, 20)** | **`301.71`** | **`301.71`** | **`301.71`** | **`0` (`20/20`)** | **`0.149s`** | **`4.58` (`4.32–4.87`)** | **`43.79` / `85.48%`** |
| `family` | `naive` (list-order) | `2,854,199.01` | `2,854,199.01` | `2,854,199.01` | `16` (`0/1`) | — | — | — |
| `family` | `random` (20 seeds) | `6,551,382.41` | `5,126,537.73` | `8,576,186.07` | `> 0` (`0/20`) | — | — | — |
| `family` | `greedy` (20 seeds) | `656.48` | `656.48` | `656.48` | `0` (`20/20`) | — | — | — |
| **`family`** | **`SA_V2` (current, 20)** | **`656.48`** | **`656.48`** | **`656.48`** | **`0` (`20/20`)** | **`0.137s`** | **`4.23` (`4.12–4.50`)** | **`132.62` / `79.80%`** |
| `fewest_changes` | `naive` (list-order) | `2,852,464.42` | `2,852,464.42` | `2,852,464.42` | `16` (`0/1`) | — | — | — |
| `fewest_changes` | `random` (20 seeds) | `6,535,822.12` | `5,110,947.00` | `8,560,757.05` | `> 0` (`0/20`) | — | — | — |
| `fewest_changes` | `greedy` (20 seeds) | `706.72` | `706.72` | `706.72` | `0` (`20/20`) | — | — | — |
| **`fewest_changes`** | **`SA_V2` (current, 20)** | **`706.72`** | **`706.72`** | **`706.72`** | **`0` (`20/20`)** | **`0.104s`** | **`3.20` (`3.05–3.47`)** | **`56.96` / `91.94%`** |

### Key Measured Improvements & Trade-offs
- **Speed (`SA_V1` → `SA_V2`, `comfort`):** `10.24 → 4.58 ms / 1000 moves` (**`-55.3%`, `2.24×` faster per 1k moves**); mean wall time **`0.666s → 0.149s` (`4.47×` faster)** with zero cost regression (`+0.00` delta vs golden snapshot). *(Earlier `v3-ux` gate in `FINAL_REPORT.md` measured `4.59 ms/1k` / `-55.2%` / `2.23×`.)*
- **Iterations:** `mean_it = 32,500` across all 3 flavors.
- **Cost reduction (`SA_V2`):**
  - `comfort`: **`99.9954%`** lower than `random`, **`52.29%`** lower than `greedy`, **`0` vs `16`** hard violations vs `naive` (hard cost `0` vs `2,850,000.00`; soft cost `301.71` vs `3,607.27`).
  - `family`: **`99.9900%`** lower than `random`, **`0.00%`** delta vs `greedy` (greedy already finds `0` split families with `10/14` warm elders).
  - `fewest_changes`: **`99.9892%`** lower than `random`, **`0.00%`** delta vs `greedy` (greedy matches SA at seed baseline with no prior draft moves).
- **Seed-101 flavor trade-off (`offline_sample.json`):** `comfort` seats **`14/14` elders warm** (`5` split families, cost `301.71`); `family` seats **`0` split families** (`10/14` elders warm, cost `656.48`); `fewest_changes` splits **`2` families** (`10/14` elders warm, cost `706.72`).
- **Solver oracle accuracy (`HARDEN_LOG.md`):** 10,000-move incremental delta fuzz recorded `max_cost_err = 3.725e-09`, `max_delta_err = 3.480e-09`, and **`max_hv_err = 0`**.
- **Python↔TS rule parity (`FINAL_REPORT.md`):** **`1,000/1,000`** random move vectors match exactly (`0` mismatches in `85 ms`).

*(V1 `random` baseline in `HARDEN_LOG.md` had mean `6,636,485.6`, min `5,508,873.9`, max `7,759,372.6`, `0/20` feasible. Per-flavor `random` figures in the table above are from the current `scripts/benchmark_solver.py` run.)*

---

## 2. 12-Case Scale Matrix (`100–500` Guests × Table Sizes `8/10/12`)

Run via `scripts/benchmark_solver.py`, `seed=101`, solving all 3 flavors sequentially inside `solve_budget = 9.0s` (on AWS Step Functions, 5 seeds fan out in parallel across `SolveWorkerFunction`).

| Guests | Table Cap | Tables | Wall Time (s) | Budget OK (`≤ 9.0s`) | Max HV | Max Flavor Time (s) | ms / 1k (`comfort`) | Comfort Soft Cost |
| ---: | ---: | ---: | ---: | :---: | ---: | ---: | ---: | ---: |
| 100 | 8 | 16 | `0.408` | PASS | `0` | `0.162` | `4.98` | `483.47` |
| 100 | 10 | 13 | `0.439` | PASS | `0` | `0.170` | `5.24` | `184.95` |
| 100 | 12 | 12 | `0.508` | PASS | `0` | `0.187` | `5.76` | `152.33` |
| 250 | 8 | 36 | `0.417` | PASS | `0` | `0.164` | `5.04` | `1220.83` |
| 250 | 10 | 29 | `0.425` | PASS | `0` | `0.165` | `5.09` | `359.68` |
| 250 | 12 | 25 | `0.459` | PASS | `0` | `0.177` | `5.44` | `1342.06` |
| 400 | 8 | 56 | `0.463` | PASS | `0` | `0.174` | `5.35` | `859.09` |
| 400 | 10 | 46 | `0.496` | PASS | `0` | `0.190` | `5.83` | `2562.44` |
| 400 | 12 | 38 | `0.488` | PASS | `0` | `0.189` | `5.81` | `2328.26` |
| 500 | 8 | 70 | `0.504` | PASS | `0` | `0.191` | `5.89` | `4774.32` |
| 500 | 10 | 56 | `0.468` | PASS | `0` | `0.178` | `5.47` | `1342.06` |
| 500 | 12 | 47 | `0.490` | PASS | `0` | `0.186` | `5.73` | `3190.67` |

**Result: `12/12 PASS`**, all **`HV = 0`**, worst wall time **`0.508s`** (`5.6%` of the `9.0s` budget).

---

## 3. T3 Late RSVP Repair Ripple (`F_LATE_DEMO` + `40` Frozen Guests)

Scenario: `demo_baseline.json` + 5-guest late family (`Mohit Kulkarni`, `Supriya Kulkarni`, `Pooja Kulkarni` age 74 elder, `Reet Kulkarni` age 11 minor, `Reyansh Kulkarni` age 7 minor) with **`40` frozen guests** (including a full minor family).

| Seed | `comfort` | `family` | `fewest_changes` |
| ---: | --- | --- | --- |
| `101` | `hv=0, mv=4, frz=0, late=['T28'] (warm), 0.008s` | `hv=0, mv=4, frz=0, late=['T28'] (warm), 0.008s` | `hv=0, mv=4, frz=0, late=['T28'] (warm), 0.007s` |
| `202` | `hv=0, mv=4, frz=0, late=['T28'] (warm), 0.008s` | `hv=0, mv=4, frz=0, late=['T28'] (warm), 0.008s` | `hv=0, mv=4, frz=0, late=['T28'] (warm), 0.008s` |
| `303` | `hv=0, mv=4, frz=0, late=['T28'] (warm), 0.008s` | `hv=0, mv=4, frz=0, late=['T28'] (warm), 0.008s` | `hv=0, mv=4, frz=0, late=['T28'] (warm), 0.008s` |
| `404` | `hv=0, mv=4, frz=0, late=['T28'] (warm), 0.007s` | `hv=0, mv=4, frz=0, late=['T28'] (warm), 0.007s` | `hv=0, mv=4, frz=0, late=['T28'] (warm), 0.007s` |
| `505` | `hv=0, mv=4, frz=0, late=['T28'] (warm), 0.007s` | `hv=0, mv=4, frz=0, late=['T28'] (warm), 0.007s` | `hv=0, mv=4, frz=0, late=['T28'] (warm), 0.007s` |

**Result: `15/15 PASS`** — entire Kulkarni family seated together at warm table **`T28`** with **`mv=4`**, **`frz=0`**, **`hv=0`**, in `7–8 ms`. Exact 4 moved guests in `offline_sample.json` (`seed=101`, `comfort`, `total_cost=951.65`):
- `G148` Neeraj Agarwal: `T28 → T41`
- `G168` Tarun Nanda: `T28 → T36`
- `G169` Sarla Nanda: `T28 → T36`
- `G360` Raghav Mehta: `T28 → T04`

---

## 4. T4 Conflict Explainer Top-Fix Auto-Apply Verification

Measured directly via `scripts/benchmark_solver.py`:

| Scenario | Feasible | Diagnosed Deficit | Ranked Fixes | Top Auto-Applied Fix | Re-Solve HV |
| --- | :---: | --- | ---: | --- | ---: |
| `heater_off` (`demo_heater_off.json`) | `False` | `14` elders need non-draughty seats vs `0` available (deficit `14`; `0` warm seats) | `4` | `fix_reenable_all_heaters` (`+230` non-draughty, `+40` warm) | **`0`** |
| `wc_shortage` (4 WC, 2 accessible slots) | `False` | Wheelchair accessible seat shortage | `2` | `fix_convert_accessible_T02` | **`0`** |
| `cap_shortage` (15 guests, 10 seats) | `False` | Total capacity shortage | `2` | `fix_add_reserve_table` | **`0`** |

**Result: `3/3 PASS → hv=0`.**

---

## 5. Offline Sample Asset Verification

[`frontend/src/data/offline_sample.json`](frontend/src/data/offline_sample.json) (`143,554` bytes / `140.19 KiB`, lazy-loaded only when the API is unreachable) is generated directly by `scripts/gen_win_assets.py` from real solver runs (`baseline_solve_ms = 443.76`, `repair_ms = 23.49`, `repair_best_flavor_ms = 7.83`, `conflict_explain_ms = 6.58`, `total_gen_ms = 498.08`).
