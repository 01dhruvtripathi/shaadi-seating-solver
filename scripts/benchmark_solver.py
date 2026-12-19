"""Benchmark suite, scale matrix, repair audit, T4 verification, and golden snapshot writer.

Run with:
    .\\.venv-dev\\Scripts\\python.exe scripts/benchmark_solver.py
    .\\.venv-dev\\Scripts\\python.exe scripts/benchmark_solver.py --write-golden
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from solver.anneal import _greedy_initial_solve, solve_all_flavors, solve_single
from solver.config import DEFAULT_CONFIG, SolverConfig
from solver.conflict import explain_conflicts
from solver.cost import ProblemIndex, SeatingState, evaluate_full
from solver.models import (
    FLAVORS,
    Fixture,
    Guest,
    Table,
    Venue,
    validate_guest_dict,
    validate_table_dict,
    validate_venue_dict,
)
from solver.warmth import compute_table_warmth

DATA_DIR = ROOT / "data"
GOLDEN_PATH = ROOT / "tests" / "golden" / "baseline_golden.json"
GOLDEN_SEEDS = (101, 202, 303, 404, 505)
BENCH_SEEDS = [101 + i * 101 for i in range(20)]
V1_BASELINE = {
    "comfort": 301.71,
    "family": 656.48,
    "fewest_changes": 706.72,
    "ms_per_1k": 10.24,
}


def _sha256_indices(indices: list[int]) -> str:
    payload = ",".join(str(x) for x in indices).encode("ascii")
    return hashlib.sha256(payload).hexdigest()


def _load_scenario(filename: str) -> tuple[list[Guest], list[Table], Venue, SolverConfig, list[Guest]]:
    data = json.loads((DATA_DIR / filename).read_text(encoding="utf-8"))
    venue = validate_venue_dict(data["venue"])
    tables = compute_table_warmth(
        [validate_table_dict(t) for t in data["tables"]], venue, DEFAULT_CONFIG
    )
    guests = [validate_guest_dict(g) for g in data["guests"]]
    cfg = SolverConfig.from_dict(data.get("config", {})) if data.get("config") else DEFAULT_CONFIG
    late = [validate_guest_dict(g) for g in data.get("late_rsvp_demo", [])]
    return guests, tables, venue, cfg, late


def compute_lower_bound(problem: ProblemIndex, flavor: str, config: SolverConfig) -> float:
    """Strictly valid relaxation lower bound on soft cost (ignoring coupling constraints)."""
    w = config.effective_weights(flavor)
    max_cap = max(problem.table_cap, default=1)
    n_t = problem.n_tables

    # 1. Family split lower bound (if a family's seat load exceeds largest table).
    lb_fam = 0.0
    for members in problem.family_members:
        load = sum(problem.guest_load[g] for g in members)
        if load > max_cap:
            lb_fam += w.family_split * (math.ceil(load / max_cap) - 1)

    # 2. Friend group split lower bound.
    lb_fr = 0.0
    for members in problem.friend_members:
        load = sum(problem.guest_load[g] for g in members)
        if load > max_cap:
            lb_fr += w.friend_split * (math.ceil(load / max_cap) - 1)

    # 3. Elder warmth miss lower bound.
    warm_seats = sum(problem.table_cap[t] for t in problem.warm_tables)
    n_elders = len(problem.elder_indices)
    lb_miss = w.elder_warmth_miss * max(0, n_elders - warm_seats)

    # 4. Elder cold-gap assignment relaxation (sort elders desc prio, non-draughty seats asc gap).
    elder_prios = sorted((problem.elder_norm_prio[g] for g in problem.elder_indices), reverse=True)
    nd_slots: list[float] = []
    for t in problem.tables_by_warmth_desc:
        if not problem.table_is_draughty[t]:
            nd_slots.extend([problem.table_cold_gap[t]] * problem.table_cap[t])
    lb_cold = 0.0
    for prio, gap in zip(elder_prios, nd_slots):
        lb_cold += w.elder_cold_rank * prio * gap

    # 5. Diet split lower bound (pigeonhole across tables by diet seat load).
    diet_loads = [0, 0, 0]
    for g in range(problem.n_guests):
        diet_loads[problem.diet[g]] += problem.guest_load[g]
    min_pure_diet_tables = sum(math.ceil(ld / max_cap) for ld in diet_loads if ld > 0)
    lb_diet = w.diet_split * max(0, min_pure_diet_tables - n_t)

    # 6. Side imbalance lower bound (bride/groom pure-table pigeonhole).
    bride_load = sum(problem.guest_load[g] for g in range(problem.n_guests) if problem.side[g] == 0)
    groom_load = sum(problem.guest_load[g] for g in range(problem.n_guests) if problem.side[g] == 1)
    total_cap = sum(problem.table_cap)
    # Every overlapping seat forces at least 1 imbalance when tables have uniform cap max_cap.
    # Conservative valid bound: excess over reserving all pure tables of size max_cap.
    needed_pure = math.ceil(bride_load / max_cap) + math.ceil(groom_load / max_cap)
    lb_side = 0.0
    if needed_pure > n_t and bride_load > 0 and groom_load > 0 and total_cap >= bride_load + groom_load:
        # At least (needed_pure - n_t) tables must mix both sides -> >= 1 imbalance each.
        lb_side = w.side_imbalance * (needed_pure - n_t)

    return lb_fam + lb_fr + lb_miss + lb_cold + lb_diet + lb_side


def generate_scale_instance(
    n_guests: int,
    table_size: int,
    seed: int = 777,
) -> tuple[list[Guest], list[Table], Venue, SolverConfig]:
    """Generate a realistic, guaranteed-feasible wedding instance of arbitrary scale."""
    rng = random.Random(seed + n_guests * 31 + table_size)
    extra = DEFAULT_CONFIG.wheelchair_extra_seats
    n_elders = max(2, round(n_guests * 0.035))
    n_wc = max(2, round(n_guests * 0.015))

    # Build families of size 2..6 with minors always accompanied by guardians.
    guests: list[Guest] = []
    gid = 1
    fam_idx = 1
    elders_left = n_elders
    wc_left = n_wc
    while len(guests) < n_guests:
        rem = n_guests - len(guests)
        fsize = min(rem, rng.choice([2, 3, 4, 4, 5, 6]))
        fid = f"F{fam_idx:03d}"
        side = rng.choice(["bride", "groom"])
        diet = rng.choices(["veg", "jain", "non_veg"], weights=[0.55, 0.20, 0.25])[0]
        friend_grp = f"FR{(fam_idx // 3) + 1:02d}" if fam_idx % 2 == 0 else None
        for m in range(fsize):
            g_id = f"G{gid:04d}"
            gid += 1
            if m == 0:
                # Primary adult guardian
                age = rng.randint(32, 55)
                wc = False
                if wc_left > 0 and rng.random() < 0.25:
                    wc = True
                    wc_left -= 1
                guests.append(
                    Guest(
                        id=g_id,
                        name=f"Guest {g_id}",
                        family_id=fid,
                        age=age,
                        wheelchair=wc,
                        side=side,
                        diet=diet,
                        friend_group=friend_grp,
                    )
                )
            elif elders_left > 0 and m == 1 and rng.random() < 0.45:
                elders_left -= 1
                wc = False
                if wc_left > 0 and rng.random() < 0.3:
                    wc = True
                    wc_left -= 1
                guests.append(
                    Guest(
                        id=g_id,
                        name=f"Elder {g_id}",
                        family_id=fid,
                        age=rng.randint(70, 88),
                        is_elder=True,
                        wheelchair=wc,
                        side=side,
                        diet=diet,
                        friend_group=friend_grp,
                    )
                )
            elif m >= 2 and rng.random() < 0.30:
                guests.append(
                    Guest(
                        id=g_id,
                        name=f"Child {g_id}",
                        family_id=fid,
                        age=rng.randint(5, 16),
                        is_minor=True,
                        can_be_guardian=False,
                        side=side,
                        diet=diet,
                        friend_group=friend_grp,
                    )
                )
            else:
                wc = False
                if wc_left > 0 and rng.random() < 0.15:
                    wc = True
                    wc_left -= 1
                guests.append(
                    Guest(
                        id=g_id,
                        name=f"Guest {g_id}",
                        family_id=fid,
                        age=rng.randint(20, 62),
                        wheelchair=wc,
                        side=side,
                        diet=diet,
                        friend_group=friend_grp,
                    )
                )
        fam_idx += 1

    # Ensure exact requested elders/wheelchair counts remain deterministic & feasible.
    if elders_left > 0:
        for g in guests:
            if not g.is_elder and not g.is_minor and elders_left > 0:
                g.age = 74
                g.is_elder = True
                g.elder_priority = 74 + (15 if g.wheelchair else 0)
                elders_left -= 1
    if wc_left > 0:
        for g in guests:
            if not g.wheelchair and not g.is_minor and wc_left > 0:
                g.wheelchair = True
                if g.is_elder:
                    g.elder_priority = max(1, g.age) + 15
                wc_left -= 1

    # Add ~max(5, n_guests // 60) symmetric cross-family feud pairs.
    n_feuds = max(4, n_guests // 60)
    added = 0
    attempts = 0
    while added < n_feuds and attempts < n_feuds * 20:
        attempts += 1
        a = rng.randrange(n_guests)
        b = rng.randrange(n_guests)
        if a == b or guests[a].family_id == guests[b].family_id:
            continue
        if guests[b].id in guests[a].feud_ids:
            continue
        guests[a].feud_ids.append(guests[b].id)
        guests[b].feud_ids.append(guests[a].id)
        added += 1

    actual_wc = sum(1 for g in guests if g.wheelchair)
    actual_elders = sum(1 for g in guests if g.is_elder)
    needed_seats = n_guests + actual_wc * extra
    # Add ~6% slack + 2 extra tables so packing is always realistically feasible.
    n_tables = math.ceil((needed_seats * 1.06) / table_size) + 2

    # Venue scales proportionally with table count so warm/neutral/draughty stay balanced.
    cols = max(4, math.ceil(math.sqrt(n_tables * 1.35)))
    rows = math.ceil(n_tables / cols)
    width_m = cols * 3.8 + 4.0
    height_m = rows * 3.4 + 4.0
    aisle_mid = width_m / 2.0
    venue = Venue(
        name=f"Scale Hall {n_guests}x{table_size}",
        width_m=round(width_m, 2),
        height_m=round(height_m, 2),
        aisle_x_min=round(aisle_mid - 1.5, 2),
        aisle_x_max=round(aisle_mid + 1.5, 2),
        fixtures=[
            Fixture(id="H1", type="heater", x=round(width_m * 0.30, 2), y=round(height_m * 0.35, 2), weight=18.0, enabled=True),
            Fixture(id="H2", type="heater", x=round(width_m * 0.70, 2), y=round(height_m * 0.35, 2), weight=18.0, enabled=True),
            Fixture(id="H3", type="heater", x=round(width_m * 0.50, 2), y=round(height_m * 0.60, 2), weight=14.0, enabled=True),
            Fixture(id="D1", type="door", x=round(width_m * 0.10, 2), y=round(height_m * 0.95, 2), weight=6.0, enabled=True),
            Fixture(id="W1", type="window", x=round(width_m * 0.92, 2), y=round(height_m * 0.92, 2), weight=4.0, enabled=True),
        ],
    )

    min_acc_tables = math.ceil(actual_wc / DEFAULT_CONFIG.max_wheelchairs_per_table) + 3
    tables: list[Table] = []
    for t in range(n_tables):
        r = t // cols
        c = t % cols
        x = round(2.5 + c * 3.8, 2)
        y = round(2.5 + r * 3.4, 2)
        near_aisle = abs(x - aisle_mid) <= 4.0
        accessible = near_aisle or t < min_acc_tables
        tables.append(
            Table(
                id=f"T{t + 1:02d}",
                x=x,
                y=y,
                capacity=table_size,
                accessible=accessible,
                near_aisle=near_aisle,
            )
        )
    warmed = compute_table_warmth(tables, venue, DEFAULT_CONFIG)
    # Guarantee enough non-draughty seats for elders by placing an extra heater if needed.
    nd_seats = sum(t.capacity for t in warmed if t.zone != "draughty")
    if nd_seats < actual_elders + table_size:
        venue.fixtures.append(
            Fixture(id="H4", type="heater", x=round(width_m * 0.5, 2), y=round(height_m * 0.2, 2), weight=20.0, enabled=True)
        )
        warmed = compute_table_warmth(tables, venue, DEFAULT_CONFIG)

    return guests, warmed, venue, DEFAULT_CONFIG


def _run_20_seed_benchmark() -> None:
    guests, tables, venue, cfg, _ = _load_scenario("demo_baseline.json")
    print("=== 20-Seed Benchmark on data/demo_baseline.json (400 guests, 42 tables) ===")
    print(f"V1 Reference (comfort): SA mean=301.71, feasible=20/20, ms/1000 moves={V1_BASELINE['ms_per_1k']:.2f}")
    print(f"V1 Seed 101 flavor costs: comfort={V1_BASELINE['comfort']}, family={V1_BASELINE['family']}, fewest_changes={V1_BASELINE['fewest_changes']}")
    print()

    for flavor in FLAVORS:
        weights = cfg.effective_weights(flavor)
        rand_costs: list[float] = []
        rand_feas = 0
        greedy_costs: list[float] = []
        greedy_feas = 0
        sa_costs: list[float] = []
        sa_times: list[float] = []
        sa_ms_per_1k: list[float] = []
        sa_iters: list[int] = []
        sa_feas = 0

        lb = 0.0
        for seed in BENCH_SEEDS:
            rng_r = random.Random(seed * 7919 + 13)
            problem = ProblemIndex(guests, tables, venue, cfg)
            if seed == BENCH_SEEDS[0]:
                lb = compute_lower_bound(problem, flavor, cfg)

            # (a) Random
            r_assign = [rng_r.randrange(len(tables)) for _ in range(len(guests))]
            if flavor == "fewest_changes":
                draft_map = {g.id: tables[i].id for g, i in zip(guests, r_assign)}
                p_eval = ProblemIndex(guests, tables, venue, cfg, baseline_assignment=draft_map)
            else:
                p_eval = problem
            r_cb, r_hv, _ = evaluate_full(p_eval, r_assign, weights)
            rand_costs.append(r_cb.total_cost)
            if r_hv == 0:
                rand_feas += 1

            # (b) Greedy-only
            offset = {"comfort": 17, "family": 31, "fewest_changes": 53}[flavor]
            rng_g = random.Random(seed * 1009 + offset)
            g_assign = _greedy_initial_solve(problem, flavor, weights, rng_g)
            if flavor == "fewest_changes":
                draft_map = {g.id: tables[i].id for g, i in zip(guests, g_assign)}
                p_eval = ProblemIndex(guests, tables, venue, cfg, baseline_assignment=draft_map)
            else:
                p_eval = problem
            g_cb, g_hv, _ = evaluate_full(p_eval, g_assign, weights)
            greedy_costs.append(g_cb.total_cost)
            if g_hv == 0:
                greedy_feas += 1

            # (c) SA
            res = solve_single(guests, tables, venue, config=cfg, seed=seed, flavor=flavor)
            sa_costs.append(res.cost.total_cost)
            sa_times.append(res.elapsed_sec)
            sa_iters.append(res.iterations)
            if res.iterations > 0:
                sa_ms_per_1k.append(1e6 * res.elapsed_sec / res.iterations)
            if res.hard_violations == 0:
                sa_feas += 1

        r_mean = statistics.mean(rand_costs)
        g_mean = statistics.mean(greedy_costs)
        s_mean = statistics.mean(sa_costs)
        imp_vs_rand = (r_mean - s_mean) / r_mean * 100.0 if r_mean else 0.0
        imp_vs_greedy = (g_mean - s_mean) / g_mean * 100.0 if g_mean else 0.0
        gap_pct = (s_mean - lb) / s_mean * 100.0 if s_mean > 0 else 0.0
        print(f"Flavor: {flavor}")
        print(
            f"  RANDOM(20): mean={r_mean:,.2f}, min={min(rand_costs):,.2f}, "
            f"max={max(rand_costs):,.2f}, feas={rand_feas}/20"
        )
        print(
            f"  GREEDY(20): mean={g_mean:,.2f}, min={min(greedy_costs):,.2f}, "
            f"max={max(greedy_costs):,.2f}, feas={greedy_feas}/20"
        )
        print(
            f"  SA_V2 (20): mean={s_mean:,.2f}, min={min(sa_costs):,.2f}, "
            f"max={max(sa_costs):,.2f}, feas={sa_feas}/20, "
            f"mean_t={statistics.mean(sa_times):.3f}s, mean_it={statistics.mean(sa_iters):,.0f}, "
            f"ms/1000={statistics.mean(sa_ms_per_1k):.2f} "
            f"(min {min(sa_ms_per_1k):.2f}, max {max(sa_ms_per_1k):.2f})"
        )
        print(
            f"  IMP: vs_random={imp_vs_rand:.4f}%, vs_greedy={imp_vs_greedy:.2f}% | "
            f"LB={lb:.2f}, gap={gap_pct:.2f}% (relaxation LB)"
        )
        print()


def _run_scale_matrix() -> None:
    print("=== Scale Matrix (100/250/400/500 guests x table sizes 8/10/12, solve_budget=9.0s) ===")
    print(f"{'Guests':>6} {'Cap':>4} {'Tables':>6} {'Wall(s)':>8} {'BudgetOK':>8} {'HV':>6} {'MaxPf(s)':>8} {'ms/1k(c)':>9} {'Comfort':>9}")
    for n_g in (100, 250, 400, 500):
        for cap in (8, 10, 12):
            guests, tables, venue, cfg = generate_scale_instance(n_g, cap)
            t0 = time.perf_counter()
            res = solve_all_flavors(guests, tables, venue, config=cfg, seed=101)
            wall = time.perf_counter() - t0
            max_hv = max(r.hard_violations for r in res.values())
            max_pf = max(r.elapsed_sec for r in res.values())
            rc = res["comfort"]
            ms1k = (1e6 * rc.elapsed_sec / rc.iterations) if rc.iterations else 0.0
            ok = "PASS" if (wall <= cfg.solve_budget_sec and max_hv == 0) else "FAIL"
            print(
                f"{n_g:6d} {cap:4d} {len(tables):6d} {wall:8.3f} {ok:>8} "
                f"{max_hv:6d} {max_pf:8.3f} {ms1k:9.2f} {rc.cost.soft_cost:9.2f}"
            )
    print()


def _run_repair_audit() -> None:
    guests, tables, venue, cfg, late = _load_scenario("demo_baseline.json")
    print("=== T3 Repair Audit (demo_baseline + late_rsvp_demo 5 guests, 40 frozen) ===")
    for seed in GOLDEN_SEEDS:
        base = solve_single(guests, tables, venue, config=cfg, seed=seed, flavor="comfort")
        base_assign = {g.id: tables[i].id for g, i in zip(guests, base.table_indices)}
        by_fam: dict[str, list[Guest]] = defaultdict(list)
        for g in guests:
            by_fam[g.family_id].append(g)
        frozen: list[str] = []
        minor_fam = next(m for m in by_fam.values() if any(g.is_minor for g in m))
        for g in minor_fam:
            frozen.append(g.id)
        for g in guests:
            if len(frozen) >= 40:
                break
            if g.id not in frozen:
                frozen.append(g.id)
        comb = guests + late
        rep = solve_all_flavors(
            comb,
            tables,
            venue,
            config=cfg,
            seed=seed,
            current_assignment=base_assign,
            frozen_ids=frozen,
            repair_mode=True,
        )
        parts = []
        for fl in FLAVORS:
            r = rep[fl]
            late_tables = sorted({tables[r.table_indices[i]].id for i in range(len(guests), len(comb))})
            pooja_idx = len(guests) + 2
            pooja_t = tables[r.table_indices[pooja_idx]]
            f_moved = sum(
                1 for gid in frozen
                if tables[r.table_indices[next(i for i, g in enumerate(guests) if g.id == gid)]].id != base_assign[gid]
            )
            parts.append(
                f"{fl}: hv={r.hard_violations} mv={r.moved_count} frz={f_moved} "
                f"late={late_tables} pooja={pooja_t.id}({pooja_t.zone}) t={r.elapsed_sec:.3f}s"
            )
        print(f"  seed={seed} | " + " | ".join(parts))
    print()


def _run_t4_fix_verification() -> None:
    print("=== T4 Conflict Explainer Top-Fix Auto-Apply Verification ===")
    # 1. demo_heater_off.json
    guests, tables, venue, cfg, _ = _load_scenario("demo_heater_off.json")
    rep = explain_conflicts(guests, tables, venue, config=cfg)
    top = rep.fixes[0]
    fixed_fixtures = [
        Fixture(
            id=f.id, type=f.type, x=f.x, y=f.y, weight=f.weight,
            enabled=True if f.id in top.params.get("fixture_ids", []) else f.enabled,
            label=f.label,
        )
        for f in venue.fixtures
    ]
    fixed_venue = Venue(
        name=venue.name, width_m=venue.width_m, height_m=venue.height_m,
        aisle_x_min=venue.aisle_x_min, aisle_x_max=venue.aisle_x_max, fixtures=fixed_fixtures,
    )
    res_h = solve_single(guests, tables, fixed_venue, config=cfg, seed=101, flavor="comfort")
    print(f"  heater_off: feasible={rep.feasible}, fixes={len(rep.fixes)}, top={top.id} -> re-solve hv={res_h.hard_violations}")

    # 2. WC shortage (4 WC, 2 accessible slots)
    wc_venue = Venue(
        width_m=24.0, height_m=18.0, aisle_x_min=10.5, aisle_x_max=13.5,
        fixtures=[Fixture(id="H1", type="heater", x=6.0, y=6.0, weight=15.0, enabled=True)],
    )
    wc_tables = compute_table_warmth(
        [
            Table(id="T01", x=6.0, y=6.0, capacity=10, accessible=True, near_aisle=True),
            Table(id="T02", x=10.0, y=6.0, capacity=10, accessible=False, near_aisle=True),
        ],
        wc_venue,
        DEFAULT_CONFIG,
    )
    wc_guests = [Guest(id=f"W{i}", name=f"WC {i}", family_id=f"FW{i}", age=40, wheelchair=True) for i in range(4)]
    rep_wc = explain_conflicts(wc_guests, wc_tables, wc_venue, config=DEFAULT_CONFIG)
    top_wc = rep_wc.fixes[0]
    conv_ids = set(top_wc.params.get("table_ids") or [top_wc.params["table_id"]])
    fixed_wc_tables = [
        Table(
            id=t.id, x=t.x, y=t.y, capacity=t.capacity,
            accessible=(True if t.id in conv_ids else t.accessible),
            near_aisle=t.near_aisle, label=t.label,
        )
        for t in wc_tables
    ]
    res_wc = solve_single(wc_guests, fixed_wc_tables, wc_venue, config=DEFAULT_CONFIG, seed=101, flavor="comfort")
    print(f"  wc_shortage: feasible={rep_wc.feasible}, fixes={len(rep_wc.fixes)}, top={top_wc.id} -> re-solve hv={res_wc.hard_violations}")

    # 3. Capacity shortage (15 guests, 10 seats)
    cap_venue = wc_venue
    cap_tables = compute_table_warmth(
        [Table(id="T01", x=6.0, y=6.0, capacity=10, accessible=True, near_aisle=True)],
        cap_venue,
        DEFAULT_CONFIG,
    )
    cap_guests = [Guest(id=f"C{i}", name=f"Guest {i}", family_id=f"FC{i}", age=35) for i in range(15)]
    rep_cap = explain_conflicts(cap_guests, cap_tables, cap_venue, config=DEFAULT_CONFIG)
    top_cap = rep_cap.fixes[0]
    extra_tables = [
        Table(
            id=f"T_ADD_{k + 1}", x=8.0 + k * 2.0, y=6.0,
            capacity=int(top_cap.params.get("capacity", 10)),
            accessible=bool(top_cap.params.get("accessible", False)),
            near_aisle=True,
        )
        for k in range(int(top_cap.params.get("count", 1)))
    ]
    res_cap = solve_single(cap_guests, cap_tables + extra_tables, cap_venue, config=DEFAULT_CONFIG, seed=101, flavor="comfort")
    print(f"  cap_shortage: feasible={rep_cap.feasible}, fixes={len(rep_cap.fixes)}, top={top_cap.id} -> re-solve hv={res_cap.hard_violations}")
    print()


def _write_golden() -> None:
    guests, tables, venue, cfg, _ = _load_scenario("demo_baseline.json")
    snapshot: dict[str, dict[str, dict[str, object]]] = {}
    print("=== Golden Snapshot (seeds 101..505) & Delta vs V1 ===")
    for seed in GOLDEN_SEEDS:
        results = solve_all_flavors(guests, tables, venue, config=cfg, seed=seed)
        seed_map: dict[str, dict[str, object]] = {}
        for fl in FLAVORS:
            r = results[fl]
            seed_map[fl] = {
                "hard_violations": r.hard_violations,
                "total_cost": round(r.cost.total_cost, 6),
                "soft_cost": round(r.cost.soft_cost, 6),
                "table_indices_sha256": _sha256_indices(r.table_indices),
            }
        snapshot[str(seed)] = seed_map
        c_delta = results["comfort"].cost.total_cost - V1_BASELINE["comfort"]
        f_delta = results["family"].cost.total_cost - V1_BASELINE["family"]
        fc_delta = results["fewest_changes"].cost.total_cost - V1_BASELINE["fewest_changes"]
        print(
            f"  seed={seed}: comfort={results['comfort'].cost.total_cost:.2f} (d={c_delta:+.2f}), "
            f"family={results['family'].cost.total_cost:.2f} (d={f_delta:+.2f}), "
            f"fewest_changes={results['fewest_changes'].cost.total_cost:.2f} (d={fc_delta:+.2f})"
        )
    GOLDEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    GOLDEN_PATH.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote golden snapshot to {GOLDEN_PATH}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark and verify Shaadi Seating Solver.")
    parser.add_argument("--write-golden", action="store_true", help="Write tests/golden/baseline_golden.json")
    args = parser.parse_args()

    _run_20_seed_benchmark()
    _run_scale_matrix()
    _run_repair_audit()
    _run_t4_fix_verification()
    if args.write_golden:
        _write_golden()


if __name__ == "__main__":
    main()
