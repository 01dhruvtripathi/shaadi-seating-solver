"""Deterministic generator for Phase 4 winning-layer offline bundle & architecture SVG.

Reads real demo datasets (`data/demo_baseline.json` and `data/demo_heater_off.json`),
calls the REAL solver (`solver.anneal.solve_all_flavors`, `solver.explain.materialize_plan`,
`solver.conflict.explain_conflicts`, `solver.warmth.compute_warmth_grid`), and writes:

  1. frontend/src/data/offline_sample.json   (compact, target < 160 KB raw)
  2. assets/architecture.svg                 (1200x640 maroon/marigold/ivory diagram)

Run with:
    .\\.venv-dev\\Scripts\\python.exe scripts/gen_win_assets.py
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from solver.anneal import solve_all_flavors
from solver.config import DEFAULT_CONFIG, SolverConfig
from solver.conflict import explain_conflicts
from solver.cost import ProblemIndex, evaluate_full
from solver.explain import materialize_plan
from solver.models import (
    FLAVORS,
    Guest,
    PlanResult,
    Table,
    Venue,
    validate_guest_dict,
    validate_table_dict,
    validate_venue_dict,
)
from solver.warmth import compute_table_warmth, compute_warmth_grid

DATA_DIR = ROOT / "data"
OFFLINE_SAMPLE_PATH = ROOT / "frontend" / "src" / "data" / "offline_sample.json"
ARCHITECTURE_SVG_PATH = ROOT / "assets" / "architecture.svg"

MAX_OFFLINE_BYTES = 160 * 1024  # 163,840 bytes (160 KiB target)
SOLVE_SEED = 101
FROZEN_TARGET = 40


def _load_scenario(
    filename: str,
) -> tuple[dict[str, Any], list[Guest], list[Table], Venue, SolverConfig, list[Guest]]:
    raw = json.loads((DATA_DIR / filename).read_text(encoding="utf-8"))
    venue = validate_venue_dict(raw["venue"])
    cfg = SolverConfig.from_dict(raw.get("config", {})) if raw.get("config") else DEFAULT_CONFIG
    tables = compute_table_warmth([validate_table_dict(t) for t in raw["tables"]], venue, cfg)
    guests = [validate_guest_dict(g) for g in raw["guests"]]
    late = [validate_guest_dict(g) for g in raw.get("late_rsvp_demo", [])]
    return raw, guests, tables, venue, cfg, late


def _compact_guest(g: Guest) -> dict[str, Any]:
    """Serialize Guest omitting fields equal to frontend/model defaults."""
    d: dict[str, Any] = {
        "id": g.id,
        "name": g.name,
        "family_id": g.family_id,
        "age": g.age,
    }
    if g.is_elder:
        d["is_elder"] = True
    if g.elder_priority:
        d["elder_priority"] = g.elder_priority
    if g.wheelchair:
        d["wheelchair"] = True
    if g.is_minor:
        d["is_minor"] = True
    if not g.can_be_guardian and not g.is_minor and g.age >= 18:
        d["can_be_guardian"] = False
    if g.side != "both":
        d["side"] = g.side
    if g.diet != "veg":
        d["diet"] = g.diet
    if g.friend_group:
        d["friend_group"] = g.friend_group
    if g.feud_ids:
        d["feud_ids"] = list(g.feud_ids)
    if g.is_late_rsvp:
        d["is_late_rsvp"] = True
    if g.frozen:
        d["frozen"] = True
    if g.relation_note:
        d["relation_note"] = g.relation_note
    return d


def _round_warmth_grid(grid: dict[str, Any]) -> dict[str, Any]:
    return {
        "x_coords": [round(float(x), 2) for x in grid["x_coords"]],
        "y_coords": [round(float(y), 2) for y in grid["y_coords"]],
        "values": [[round(float(v), 2) for v in row] for row in grid["values"]],
        "min_val": round(float(grid["min_val"]), 3),
        "max_val": round(float(grid["max_val"]), 3),
    }


def _compact_table(t: Table) -> dict[str, Any]:
    d = t.to_dict()
    d["warmth"] = round(float(d["warmth"]), 3)
    return d


def build_naive_assignment(
    guests: list[Guest], tables: list[Table], config: SolverConfig = DEFAULT_CONFIG
) -> list[int]:
    """Sequential list-order baseline matching frontend/src/utils/naiveBaseline.ts exactly.

    Fills tables in guest-list order respecting only seat load (1 + wheelchair_extra_seats),
    ignoring feuds, warmth zones, wheelchair access, and minor guardians.
    """
    n_t = len(tables)
    loads = [0] * n_t
    assign = [0] * len(guests)
    cursor = 0
    extra = config.wheelchair_extra_seats
    for gi, g in enumerate(guests):
        need = 1 + extra if g.wheelchair else 1
        placed = -1
        for i in range(cursor, n_t):
            if loads[i] + need <= tables[i].capacity:
                placed = i
                break
        if placed == -1:
            for i in range(0, cursor):
                if loads[i] + need <= tables[i].capacity:
                    placed = i
                    break
        if placed == -1:
            placed = n_t - 1
        assign[gi] = placed
        loads[placed] += need
        cursor = placed
    return assign


def evaluate_naive_baseline(
    guests: list[Guest], tables: list[Table], venue: Venue, config: SolverConfig = DEFAULT_CONFIG
) -> dict[str, Any]:
    """Evaluate naive list-order baseline with exact solver.cost oracle."""
    assign_idx = build_naive_assignment(guests, tables, config)
    problem = ProblemIndex(guests, tables, venue, config)
    weights = config.effective_weights("comfort")
    cb, hv, viols = evaluate_full(problem, assign_idx, weights)

    by_kind: Counter[str] = Counter()
    for v in viols:
        by_kind[v.kind] += 1

    # Also compute exact split-family & warm-elder counts matching ComparePanel.
    fam_tables: dict[str, set[int]] = defaultdict(set)
    elders_warm = 0
    for gi, g in enumerate(guests):
        ti = assign_idx[gi]
        if (g.is_elder or g.age >= config.elder_age_threshold) and tables[ti].zone == "warm":
            elders_warm += 1
        fam_tables[g.family_id].add(ti)
    families_split = sum(1 for ts in fam_tables.values() if len(ts) > 1)

    return {
        "strategy": "sequential_list_order",
        "hard_violations": hv,
        "violation_records": len(viols),
        "by_kind": dict(sorted(by_kind.items())),
        "elders_warm": elders_warm,
        "families_split": families_split,
        "cost": cb.to_dict(),
    }


def _select_frozen_40(guests: list[Guest]) -> list[str]:
    """Match scripts/benchmark_solver.py T3 repair frozen set (40 guests incl. minor family)."""
    by_fam: dict[str, list[Guest]] = defaultdict(list)
    for g in guests:
        by_fam[g.family_id].append(g)
    frozen: list[str] = []
    minor_fam = next(m for m in by_fam.values() if any(g.is_minor for g in m))
    for g in minor_fam:
        frozen.append(g.id)
    for g in guests:
        if len(frozen) >= FROZEN_TARGET:
            break
        if g.id not in frozen:
            frozen.append(g.id)
    return frozen


def _slim_plan_dict(
    plan: PlanResult,
    *,
    include_reasons: bool,
    keep_all_reasons: bool = False,
) -> dict[str, Any]:
    """Serialize PlanResult compactly without altering any assignment, cost, or diff value."""
    d = plan.to_dict()
    if not include_reasons:
        # Omit redundant per-guest reasons only on secondary flavors if needed to meet <160 KB.
        d["reasons"] = {}
    elif not keep_all_reasons:
        # Keep only the lead reason per guest on secondary flavors? No — keep exact bullets or empty.
        d["reasons"] = {k: v[:1] for k, v in d["reasons"].items() if v}
    return d


def build_offline_sample() -> tuple[dict[str, Any], bytes]:
    t_total_0 = time.perf_counter()

    raw_base, guests, tables, venue, cfg, late = _load_scenario("demo_baseline.json")
    _, h_guests, h_tables, h_venue, h_cfg, _ = _load_scenario("demo_heater_off.json")

    warmth_grid = compute_warmth_grid(venue, nx=24, ny=18, config=cfg)

    # 1. Real naive list-order baseline metrics (exact match to frontend naiveBaseline.ts).
    naive_metrics = evaluate_naive_baseline(guests, tables, venue, cfg)

    # 2. Real baseline solve across all 3 flavors (seed=101).
    t_base_0 = time.perf_counter()
    compact_plans = solve_all_flavors(guests, tables, venue, config=cfg, seed=SOLVE_SEED)
    baseline_solve_ms = round((time.perf_counter() - t_base_0) * 1000.0, 2)

    baseline_plans: dict[str, PlanResult] = {}
    for fl in FLAVORS:
        c = compact_plans[fl]
        assert c.hard_violations == 0, f"Expected hv=0 for baseline flavor {fl}, got {c.hard_violations}"
        baseline_plans[fl] = materialize_plan(c, guests, tables, venue, config=cfg)

    baseline_best_flavor = min(
        FLAVORS,
        key=lambda fl: (baseline_plans[fl].hard_violations, baseline_plans[fl].cost.total_cost),
    )

    # 3. Real repair solve for F_LATE_DEMO (5 guests, 40 frozen) -> authentic mv=4, frz=0 at T28.
    base_comfort_assign = baseline_plans["comfort"].assignment
    frozen_ids = _select_frozen_40(guests)
    combined_guests = guests + late
    new_guest_ids = [g.id for g in late]

    t_rep_0 = time.perf_counter()
    repair_compact_all = solve_all_flavors(
        combined_guests,
        tables,
        venue,
        config=cfg,
        seed=SOLVE_SEED,
        current_assignment=base_comfort_assign,
        frozen_ids=frozen_ids,
        repair_mode=True,
    )
    repair_ms = round((time.perf_counter() - t_rep_0) * 1000.0, 2)

    rep_best_fl = min(
        FLAVORS,
        key=lambda fl: (repair_compact_all[fl].hard_violations, repair_compact_all[fl].cost.total_cost),
    )
    rep_compact = repair_compact_all[rep_best_fl]
    repair_plan = materialize_plan(
        rep_compact,
        combined_guests,
        tables,
        venue,
        config=cfg,
        current_assignment=base_comfort_assign,
        frozen_ids=frozen_ids,
        new_guest_ids=new_guest_ids,
    )
    assert repair_plan.hard_violations == 0, f"Repair hv={repair_plan.hard_violations}"
    assert repair_plan.diff is not None, "Repair diff missing"
    assert repair_plan.diff.moved_count == 4, f"Expected mv=4, got {repair_plan.diff.moved_count}"
    assert repair_plan.diff.frozen_moved_count == 0, (
        f"Expected frz=0, got {repair_plan.diff.frozen_moved_count}"
    )

    # 4. Real conflict explanation for data/demo_heater_off.json (14 vs 0 + 4 fixes).
    t_conf_0 = time.perf_counter()
    conflict_report = explain_conflicts(h_guests, h_tables, h_venue, config=h_cfg)
    conflict_ms = round((time.perf_counter() - t_conf_0) * 1000.0, 2)
    assert not conflict_report.feasible, "Expected heater_off infeasible"
    assert len(conflict_report.fixes) == 4, f"Expected 4 fixes, got {len(conflict_report.fixes)}"

    timings = {
        "baseline_solve_ms": baseline_solve_ms,
        "baseline_comfort_ms": round(baseline_plans["comfort"].elapsed_sec * 1000.0, 2),
        "baseline_family_ms": round(baseline_plans["family"].elapsed_sec * 1000.0, 2),
        "baseline_fewest_changes_ms": round(baseline_plans["fewest_changes"].elapsed_sec * 1000.0, 2),
        "repair_ms": repair_ms,
        "repair_best_flavor_ms": round(repair_plan.elapsed_sec * 1000.0, 2),
        "conflict_explain_ms": conflict_ms,
        "total_gen_ms": round((time.perf_counter() - t_total_0) * 1000.0, 2),
    }

    # Build progressively slimmer reason serialization ONLY if needed to stay < 160 KB raw.
    # Full assignments, costs, violations, diff, conflict, tables, venue, guests, warmth_grid
    # are ALWAYS kept 100% intact and unmodified.
    strategies = [
        ("all_full_reasons", True, True, True, True),
        ("best_full_secondary_empty", True, True, False, True),
        ("best_lead_secondary_empty", True, False, False, False),
        ("assignments_only_no_reasons", False, False, False, False),
    ]

    chosen_payload: dict[str, Any] | None = None
    chosen_bytes = b""
    chosen_strategy = ""

    # Deterministic timestamp derived from latest run? Use UTC ISO date without churning sub-seconds
    # (Wait: allow reproducible CI check with real UTC timestamp).
    generated_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    for strat_name, inc_best_r, keep_all_best_r, inc_sec_r, keep_all_rep_r in strategies:
        plans_out: dict[str, Any] = {}
        for fl in FLAVORS:
            if fl == baseline_best_flavor:
                plans_out[fl] = _slim_plan_dict(
                    baseline_plans[fl],
                    include_reasons=inc_best_r,
                    keep_all_reasons=keep_all_best_r,
                )
            else:
                plans_out[fl] = _slim_plan_dict(
                    baseline_plans[fl],
                    include_reasons=inc_sec_r,
                    keep_all_reasons=False,
                )

        payload: dict[str, Any] = {
            "source": "offline_sample",
            "generated_at": generated_at,
            "event_id": raw_base.get("event_id", "demo-baseline"),
            "name": raw_base.get("name", "Winter Wedding Demo (400 Guests)"),
            "scenario": "baseline",
            "venue": venue.to_dict(),
            "tables": [_compact_table(t) for t in tables],
            "guests": [_compact_guest(g) for g in guests],
            "warmth_grid": _round_warmth_grid(warmth_grid),
            "late_rsvp_demo": [_compact_guest(g) for g in late],
            "baseline_best_flavor": baseline_best_flavor,
            "baseline_plans": plans_out,
            "repair_plan": _slim_plan_dict(
                repair_plan,
                include_reasons=inc_best_r,
                keep_all_reasons=keep_all_rep_r,
            ),
            "repair_frozen_ids": frozen_ids,
            "heater_off_conflict": conflict_report.to_dict(),
            "naive_baseline": naive_metrics,
            "timings": timings,
            "serialization_note": strat_name,
        }
        encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        chosen_payload = payload
        chosen_bytes = encoded
        chosen_strategy = strat_name
        if len(encoded) < MAX_OFFLINE_BYTES:
            break

    assert chosen_payload is not None
    print(
        f"offline_sample.json strategy={chosen_strategy} raw_bytes={len(chosen_bytes)} "
        f"({len(chosen_bytes) / 1024:.2f} KiB, limit={MAX_OFFLINE_BYTES / 1024:.0f} KiB)"
    )
    if len(chosen_bytes) >= MAX_OFFLINE_BYTES:
        raise RuntimeError(
            f"offline_sample.json ({len(chosen_bytes)} B) exceeds {MAX_OFFLINE_BYTES} B limit!"
        )
    return chosen_payload, chosen_bytes


def build_architecture_svg() -> str:
    """Return crisp 1200x640 maroon/marigold/ivory SVG architecture diagram."""
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 640" width="1200" height="640" role="img" aria-labelledby="arch-title arch-desc">
  <title id="arch-title">Shaadi Seating Solver AWS Serverless Architecture (ap-south-1)</title>
  <desc id="arch-desc">Architecture diagram showing User to Amplify Hosting to HTTP API Gateway (throttled 10/20 and /health) to API Lambda to Step Functions Express (Validate, Map x5 parallel 1769 MB Solve Lambdas, PickBest, Choice hv==0, SavePlan to DynamoDB or ExplainConflict), plus EventBridge Scheduler 5-minute warmer and CloudWatch Dashboard, Alarms, and 7-day Logs.</desc>
  <defs>
    <style>
      .title { font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; font-size: 21px; font-weight: 700; fill: #FDF7EE; }
      .subtitle { font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; font-size: 12.5px; font-weight: 400; fill: #F4DEC0; }
      .h-box { font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; font-size: 13.5px; font-weight: 700; fill: #4E131D; }
      .h-sm { font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; font-size: 12px; font-weight: 700; fill: #4E131D; }
      .sub { font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; font-size: 10.5px; fill: #5E4039; }
      .sub-b { font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; font-size: 10.5px; font-weight: 600; fill: #6B1D2A; }
      .edge { font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; font-size: 10px; font-weight: 600; fill: #6B1D2A; }
      .badge-txt { font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; font-size: 9.5px; font-weight: 700; fill: #FFFFFF; }
      .foot { font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; font-size: 10.5px; fill: #6C4D42; }
    </style>
    <marker id="arr" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#6B1D2A"/>
    </marker>
    <marker id="arr-gold" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#B86B0F"/>
    </marker>
    <marker id="arr-green" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="#2B6B4F"/>
    </marker>
    <filter id="shadow" x="-4%" y="-6%" width="108%" height="118%">
      <feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-color="#4E131D" flood-opacity="0.10"/>
    </filter>
  </defs>

  <!-- Canvas background -->
  <rect width="1200" height="640" fill="#FDF7EE"/>
  <rect x="0.5" y="0.5" width="1199" height="639" fill="none" stroke="#E2CCA8" stroke-width="1"/>

  <!-- Header banner -->
  <rect x="0" y="0" width="1200" height="68" fill="#6B1D2A"/>
  <rect x="0" y="68" width="1200" height="4" fill="#D98A1C"/>
  <text x="28" y="31" class="title">Shaadi Seating Solver — Serverless AWS Architecture (ap-south-1)</text>
  <text x="28" y="52" class="subtitle">Amplify Hosting · HTTP API Gateway · Lambda (Python 3.12, pure stdlib) · Step Functions Express · DynamoDB · EventBridge · CloudWatch</text>
  <!-- Region pill -->
  <rect x="1032" y="19" width="140" height="28" rx="14" fill="#8B2B3B" stroke="#D98A1C" stroke-width="1.2"/>
  <text x="1102" y="37" text-anchor="middle" class="badge-txt" style="font-size:10.5px;">REGION: ap-south-1</text>

  <!-- ==================== ROW 1: ENTRY & ORCHESTRATION ==================== -->
  <!-- 1. User / Planner -->
  <g filter="url(#shadow)">
    <rect x="28" y="106" width="128" height="84" rx="10" fill="#FFFFFF" stroke="#6B1D2A" stroke-width="1.6"/>
  </g>
  <circle cx="92" cy="127" r="9" fill="#6B1D2A"/>
  <path d="M 79 144 C 79 137 105 137 105 144" fill="#6B1D2A"/>
  <text x="92" y="162" text-anchor="middle" class="h-box">User / Planner</text>
  <text x="92" y="177" text-anchor="middle" class="sub">EN / हिंदी · Mobile &amp; Web</text>

  <!-- 2. Amplify Hosting -->
  <g filter="url(#shadow)">
    <rect x="196" y="106" width="174" height="84" rx="10" fill="#FFFFFF" stroke="#D98A1C" stroke-width="1.8"/>
  </g>
  <rect x="208" y="114" width="60" height="16" rx="4" fill="#D98A1C"/>
  <text x="238" y="125" text-anchor="middle" class="badge-txt">HOSTING</text>
  <text x="283" y="147" text-anchor="middle" class="h-box">Amplify Hosting</text>
  <text x="283" y="163" text-anchor="middle" class="sub">React + Vite 7 static SPA</text>
  <text x="283" y="178" text-anchor="middle" class="sub">Lazy offline sample fallback</text>

  <!-- 3. HTTP API Gateway -->
  <g filter="url(#shadow)">
    <rect x="414" y="106" width="198" height="84" rx="10" fill="#FFFFFF" stroke="#6B1D2A" stroke-width="1.8"/>
  </g>
  <rect x="426" y="114" width="68" height="16" rx="4" fill="#6B1D2A"/>
  <text x="460" y="125" text-anchor="middle" class="badge-txt">HTTP API</text>
  <text x="513" y="147" text-anchor="middle" class="h-box">HTTP API Gateway v2</text>
  <text x="513" y="163" text-anchor="middle" class="sub">Throttled: 10 req/s · burst 20</text>
  <text x="513" y="178" text-anchor="middle" class="sub">Strict CORS · GET /health</text>

  <!-- 4. API Lambda -->
  <g filter="url(#shadow)">
    <rect x="656" y="106" width="192" height="84" rx="10" fill="#FFFFFF" stroke="#B86B0F" stroke-width="1.8"/>
  </g>
  <rect x="668" y="114" width="58" height="16" rx="4" fill="#B86B0F"/>
  <text x="697" y="125" text-anchor="middle" class="badge-txt">LAMBDA</text>
  <text x="752" y="147" text-anchor="middle" class="h-box">API Lambda</text>
  <text x="752" y="163" text-anchor="middle" class="sub">Python 3.12 · 512 MB · 29s</text>
  <text x="752" y="178" text-anchor="middle" class="sub">/events · /solve · /repair · /health</text>

  <!-- 5. EventBridge Scheduler -->
  <g filter="url(#shadow)">
    <rect x="910" y="106" width="262" height="84" rx="10" fill="#FFF8EC" stroke="#B86B0F" stroke-width="1.6" stroke-dasharray="5,3"/>
  </g>
  <rect x="922" y="114" width="66" height="16" rx="4" fill="#9E5611"/>
  <text x="955" y="125" text-anchor="middle" class="badge-txt">WARMER</text>
  <text x="1041" y="147" text-anchor="middle" class="h-box">EventBridge Scheduler</text>
  <text x="1041" y="163" text-anchor="middle" class="sub">rate(5 min) warmer · EnableWarmer</text>
  <text x="1041" y="178" text-anchor="middle" class="sub">Keeps API Lambda responsive</text>

  <!-- Row 1 Arrows -->
  <line x1="156" y1="148" x2="194" y2="148" stroke="#6B1D2A" stroke-width="1.8" marker-end="url(#arr)"/>
  <text x="175" y="140" text-anchor="middle" class="edge">HTTPS</text>

  <line x1="370" y1="148" x2="412" y2="148" stroke="#6B1D2A" stroke-width="1.8" marker-end="url(#arr)"/>
  <text x="391" y="140" text-anchor="middle" class="edge">REST</text>

  <line x1="612" y1="148" x2="654" y2="148" stroke="#6B1D2A" stroke-width="1.8" marker-end="url(#arr)"/>
  <text x="633" y="140" text-anchor="middle" class="edge">Invoke</text>

  <line x1="910" y1="148" x2="850" y2="148" stroke="#B86B0F" stroke-width="1.6" stroke-dasharray="5,3" marker-end="url(#arr-gold)"/>
  <text x="880" y="140" text-anchor="middle" class="edge" style="fill:#9E5611;">ping</text>

  <!-- Clean routing corridor (y=220) from API Lambda to SFN Validate (left) and DynamoDB (right) -->
  <path d="M 730 190 L 730 220 L 116 220 L 116 310" fill="none" stroke="#6B1D2A" stroke-width="1.8" marker-end="url(#arr)"/>
  <rect x="330" y="210" width="210" height="19" rx="9" fill="#6B1D2A"/>
  <text x="435" y="223" text-anchor="middle" class="badge-txt">StartSyncExecution (solve / repair)</text>

  <path d="M 790 190 L 790 220 L 1078 220 L 1078 272" fill="none" stroke="#B86B0F" stroke-width="1.6" stroke-dasharray="5,3" marker-end="url(#arr-gold)"/>
  <rect x="853" y="210" width="164" height="19" rx="9" fill="#FFF3DC" stroke="#B86B0F" stroke-width="1"/>
  <text x="935" y="223" text-anchor="middle" class="edge" style="fill:#9E5611;">POST /events · GET /plan</text>

  <!-- ==================== ROW 2: STEP FUNCTIONS EXPRESS CONTAINER ==================== -->
  <rect x="28" y="246" width="918" height="242" rx="14" fill="#FAF0E4" stroke="#8B2635" stroke-width="1.8" stroke-dasharray="7,4"/>
  <rect x="44" y="256" width="510" height="22" rx="6" fill="#6B1D2A"/>
  <text x="56" y="271" class="badge-txt" style="font-size:10.5px;">STEP FUNCTIONS (EXPRESS) — SeatingStateMachine · CloudWatch Logs (7d retention)</text>
  <rect x="756" y="256" width="174" height="22" rx="6" fill="#EFE0CE" stroke="#B86B0F" stroke-width="1"/>
  <text x="843" y="271" text-anchor="middle" class="edge" style="fill:#6B1D2A;">Retry + Catch → FormatError</text>

  <!-- 6. Validate -->
  <g filter="url(#shadow)">
    <rect x="50" y="312" width="132" height="90" rx="9" fill="#FFFFFF" stroke="#6B1D2A" stroke-width="1.6"/>
  </g>
  <text x="116" y="338" text-anchor="middle" class="h-box">Validate</text>
  <text x="116" y="355" text-anchor="middle" class="sub">Solve / Repair mode</text>
  <text x="116" y="370" text-anchor="middle" class="sub">512 MB · 20s timeout</text>
  <text x="116" y="385" text-anchor="middle" class="sub-b">Warmth &amp; rules check</text>

  <!-- 7. Map x5 Parallel SolveWorker Lambdas (stacked visual) -->
  <rect x="228" y="294" width="198" height="114" rx="9" fill="#F2DEC6" stroke="#B86B0F" stroke-width="1.1"/>
  <rect x="222" y="300" width="198" height="114" rx="9" fill="#F8EBDA" stroke="#B86B0F" stroke-width="1.2"/>
  <g filter="url(#shadow)">
    <rect x="216" y="306" width="198" height="114" rx="9" fill="#FFFFFF" stroke="#B86B0F" stroke-width="2"/>
  </g>
  <rect x="228" y="315" width="116" height="16" rx="4" fill="#B86B0F"/>
  <text x="286" y="326" text-anchor="middle" class="badge-txt">MAP × 5 PARALLEL</text>
  <text x="315" y="350" text-anchor="middle" class="h-box">SolveWorker Lambda</text>
  <text x="315" y="366" text-anchor="middle" class="sub">1769 MB · 9s solve budget</text>
  <text x="315" y="381" text-anchor="middle" class="sub">Reserved concurrency: 5</text>
  <text x="315" y="397" text-anchor="middle" class="sub-b">Seeds 101..505 · 3 flavors</text>

  <!-- 8. PickBest -->
  <g filter="url(#shadow)">
    <rect x="448" y="312" width="128" height="90" rx="9" fill="#FFFFFF" stroke="#6B1D2A" stroke-width="1.6"/>
  </g>
  <text x="512" y="338" text-anchor="middle" class="h-box">PickBest</text>
  <text x="512" y="355" text-anchor="middle" class="sub">Best (hv, cost) / flavor</text>
  <text x="512" y="370" text-anchor="middle" class="sub">512 MB · 20s timeout</text>
  <text x="512" y="385" text-anchor="middle" class="sub-b">Drops large payload</text>

  <!-- 9. Choice Diamond: hv == 0 -->
  <g filter="url(#shadow)">
    <polygon points="658,312 710,357 658,402 606,357" fill="#FFF8EC" stroke="#6B1D2A" stroke-width="1.8"/>
  </g>
  <text x="658" y="352" text-anchor="middle" class="h-sm">Choice</text>
  <text x="658" y="368" text-anchor="middle" class="sub-b">hv == 0?</text>

  <!-- 10. SavePlan (Yes branch) -->
  <g filter="url(#shadow)">
    <rect x="752" y="294" width="170" height="62" rx="9" fill="#F2FBF6" stroke="#2B6B4F" stroke-width="1.8"/>
  </g>
  <text x="837" y="318" text-anchor="middle" class="h-sm" style="fill:#1D4F39;">SavePlan Lambda</text>
  <text x="837" y="333" text-anchor="middle" class="sub">512 MB · Reasons + diff</text>
  <text x="837" y="347" text-anchor="middle" class="sub">Conditional DDB write</text>

  <!-- 11. ExplainConflict (No branch) -->
  <g filter="url(#shadow)">
    <rect x="752" y="382" width="170" height="62" rx="9" fill="#FDF0EE" stroke="#A62B2B" stroke-width="1.8"/>
  </g>
  <text x="837" y="406" text-anchor="middle" class="h-sm" style="fill:#7F1D1D;">ExplainConflict</text>
  <text x="837" y="421" text-anchor="middle" class="sub">512 MB · Exact shortage</text>
  <text x="837" y="435" text-anchor="middle" class="sub">4 ranked concrete fixes</text>

  <!-- SFN Internal Arrows -->
  <line x1="182" y1="357" x2="214" y2="357" stroke="#6B1D2A" stroke-width="1.8" marker-end="url(#arr)"/>
  <line x1="426" y1="357" x2="446" y2="357" stroke="#6B1D2A" stroke-width="1.8" marker-end="url(#arr)"/>
  <line x1="576" y1="357" x2="604" y2="357" stroke="#6B1D2A" stroke-width="1.8" marker-end="url(#arr)"/>
  <path d="M 658 312 L 658 302 L 734 302 L 734 325 L 750 325" fill="none" stroke="#2B6B4F" stroke-width="1.7" marker-end="url(#arr-green)"/>
  <text x="706" y="297" text-anchor="middle" class="edge" style="fill:#1D4F39;">Yes (0 broken)</text>
  <path d="M 658 402 L 658 413 L 750 413" fill="none" stroke="#A62B2B" stroke-width="1.7" marker-end="url(#arr)"/>
  <text x="706" y="427" text-anchor="middle" class="edge" style="fill:#7F1D1D;">No (hv &gt; 0)</text>

  <!-- Sanitized error note -->
  <rect x="50" y="454" width="664" height="22" rx="5" fill="#F4E4D2" stroke="#D9BA98" stroke-width="0.9"/>
  <text x="382" y="469" text-anchor="middle" class="sub">All task states: exponential Retry · Catch (States.ALL) → sanitized FormatError → HandleError (zero raw stack traces)</text>

  <!-- ==================== RIGHT COLUMN: DYNAMODB SINGLE-TABLE ==================== -->
  <g filter="url(#shadow)">
    <rect x="988" y="274" width="184" height="190" rx="12" fill="#FFFFFF" stroke="#B86B0F" stroke-width="2"/>
  </g>
  <!-- Cylinder cap -->
  <ellipse cx="1080" cy="288" rx="74" ry="12" fill="#F6E1BF" stroke="#B86B0F" stroke-width="1.6"/>
  <path d="M 1006 288 L 1006 304 A 74 12 0 0 0 1154 304 L 1154 288" fill="#F6E1BF" stroke="#B86B0F" stroke-width="1.6"/>
  <ellipse cx="1080" cy="288" rx="74" ry="12" fill="#FFF3DC" stroke="#B86B0F" stroke-width="1.4"/>
  <text x="1080" y="292" text-anchor="middle" class="edge" style="fill:#7A4409;">SINGLE-TABLE · SSE</text>

  <text x="1080" y="334" text-anchor="middle" class="h-box">DynamoDB</text>
  <text x="1080" y="350" text-anchor="middle" class="sub-b">PAY_PER_REQUEST (on-demand)</text>
  <line x1="1010" y1="360" x2="1150" y2="360" stroke="#EAD5B8" stroke-width="1"/>
  <text x="1080" y="378" text-anchor="middle" class="sub">event#meta · table#&lt;id&gt;</text>
  <text x="1080" y="395" text-anchor="middle" class="sub">guest#&lt;id&gt; (PK / SK)</text>
  <text x="1080" y="412" text-anchor="middle" class="sub">plan#&lt;v&gt;#meta (cond. write)</text>
  <text x="1080" y="429" text-anchor="middle" class="sub">plan#&lt;v&gt;#&lt;flavor&gt;</text>
  <text x="1080" y="446" text-anchor="middle" class="sub">conflict_latest</text>

  <!-- SavePlan & ExplainConflict -> DynamoDB -->
  <line x1="922" y1="325" x2="986" y2="325" stroke="#2B6B4F" stroke-width="1.8" marker-end="url(#arr-green)"/>
  <text x="954" y="317" text-anchor="middle" class="edge" style="fill:#1D4F39;">PutItem</text>
  <line x1="922" y1="413" x2="986" y2="413" stroke="#A62B2B" stroke-width="1.6" stroke-dasharray="4,3" marker-end="url(#arr)"/>
  <text x="954" y="405" text-anchor="middle" class="edge" style="fill:#7F1D1D;">save</text>

  <!-- ==================== ROW 3: OBSERVABILITY, IAC & LEGEND ==================== -->
  <!-- Arrows down from SFN -->
  <line x1="184" y1="488" x2="184" y2="518" stroke="#6B1D2A" stroke-width="1.5" stroke-dasharray="4,3" marker-end="url(#arr)"/>
  <text x="228" y="507" class="edge">Execution logs</text>

  <line x1="518" y1="488" x2="518" y2="518" stroke="#B86B0F" stroke-width="1.5" stroke-dasharray="4,3" marker-end="url(#arr-gold)"/>
  <text x="568" y="507" class="edge" style="fill:#9E5611;">Metrics &amp; alarms</text>

  <!-- CloudWatch Logs -->
  <g filter="url(#shadow)">
    <rect x="28" y="520" width="310" height="76" rx="10" fill="#FFFFFF" stroke="#6B1D2A" stroke-width="1.4"/>
  </g>
  <text x="44" y="544" class="h-sm">CloudWatch Logs (7-day retention)</text>
  <text x="44" y="562" class="sub">/aws/vendedlogs/states/* · Level: ALL</text>
  <text x="44" y="578" class="sub">IncludeExecutionData: false · request_id JSON</text>

  <!-- CloudWatch Dashboard & Alarms -->
  <g filter="url(#shadow)">
    <rect x="358" y="520" width="330" height="76" rx="10" fill="#FFFFFF" stroke="#B86B0F" stroke-width="1.4"/>
  </g>
  <text x="374" y="544" class="h-sm">CloudWatch Dashboard &amp; Alarms</text>
  <text x="374" y="562" class="sub">API 4XX/5XX &amp; 429 throttles · Lambda errors / p95</text>
  <text x="374" y="578" class="sub">SFN ExecutionsFailed · DynamoDB throttles</text>

  <!-- AWS SAM IaC -->
  <g filter="url(#shadow)">
    <rect x="708" y="520" width="238" height="76" rx="10" fill="#FFF8EC" stroke="#D98A1C" stroke-width="1.4"/>
  </g>
  <text x="724" y="544" class="h-sm">AWS SAM IaC (One-Cmd Deploy)</text>
  <text x="724" y="562" class="sub">backend/template.yaml · ap-south-1</text>
  <text x="724" y="578" class="sub">0-byte requirements.txt · sam delete</text>

  <!-- Legend -->
  <rect x="988" y="520" width="184" height="76" rx="10" fill="#F4E9D8" stroke="#D9BA98" stroke-width="1.2"/>
  <text x="1004" y="540" class="h-sm">Legend</text>
  <line x1="1004" y1="556" x2="1036" y2="556" stroke="#6B1D2A" stroke-width="1.8" marker-end="url(#arr)"/>
  <text x="1044" y="560" class="sub">Sync request path</text>
  <line x1="1004" y1="576" x2="1036" y2="576" stroke="#B86B0F" stroke-width="1.6" stroke-dasharray="4,3" marker-end="url(#arr-gold)"/>
  <text x="1044" y="580" class="sub">Async / CRUD / telemetry</text>

  <!-- Footer -->
  <rect x="0" y="612" width="1200" height="28" fill="#EFE2CE"/>
  <text x="28" y="630" class="foot">Shaadi Seating Solver · Free-tier-friendly serverless design (zero NAT Gateway, zero always-on compute, SolveWorker reserved concurrency = 5)</text>
  <text x="1172" y="630" text-anchor="end" class="foot">Generated by scripts/gen_win_assets.py</text>
</svg>
"""


def main() -> None:
    payload, raw_bytes = build_offline_sample()

    OFFLINE_SAMPLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    OFFLINE_SAMPLE_PATH.write_bytes(raw_bytes)

    ARCHITECTURE_SVG_PATH.parent.mkdir(parents=True, exist_ok=True)
    svg = build_architecture_svg()
    ARCHITECTURE_SVG_PATH.write_text(svg, encoding="utf-8")

    # Summary readout for logs & docs.
    naive = payload["naive_baseline"]
    rep_diff = payload["repair_plan"]["diff"]
    rep_assign = payload["repair_plan"]["assignment"]
    late_tables = sorted({rep_assign[g["id"]] for g in payload["late_rsvp_demo"]})
    conf = payload["heater_off_conflict"]
    print("=== gen_win_assets.py summary ===")
    print(f"  offline_sample.json: {OFFLINE_SAMPLE_PATH} ({len(raw_bytes):,} bytes / {len(raw_bytes)/1024:.2f} KiB)")
    print(f"  architecture.svg:    {ARCHITECTURE_SVG_PATH} ({len(svg.encode('utf-8')):,} bytes)")
    print(f"  baseline_best:       {payload['baseline_best_flavor']}")
    for fl in FLAVORS:
        p = payload["baseline_plans"][fl]
        print(f"    {fl:15s}: hv={p['hard_violations']} total={p['cost']['total_cost']:.2f} t={p['elapsed_sec']*1000:.1f}ms")
    print(
        f"  repair_plan:         flavor={payload['repair_plan']['flavor']} hv={payload['repair_plan']['hard_violations']} "
        f"added={len(rep_diff['added_guests'])} mv={rep_diff['moved_count']} frz={rep_diff['frozen_moved_count']} "
        f"frozen={rep_diff['frozen_count']} late_tables={late_tables}"
    )
    print(
        f"  heater_off_conflict: feasible={conf['feasible']} hv={conf['hard_violations']} "
        f"conflicts={[(c['kind'], c['required'], c['available'], c['deficit']) for c in conf['conflicts']]} "
        f"fixes={len(conf['fixes'])}"
    )
    print(
        f"  naive_baseline:      hv={naive['hard_violations']} records={naive['violation_records']} "
        f"by_kind={naive['by_kind']} elders_warm={naive['elders_warm']} families_split={naive['families_split']} "
        f"cost={naive['cost']['total_cost']:,.2f}"
    )
    print(f"  timings_ms:          {payload['timings']}")


if __name__ == "__main__":
    main()
