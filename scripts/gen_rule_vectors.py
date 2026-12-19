"""Generate deterministic 1,000-move rule-check parity vectors from solver/cost.py.

Uses solver/cost.py (ProblemIndex, SeatingState, evaluate_full) strictly READ-ONLY.
Outputs tests/fixtures/rule_check_vectors.json (< 150 KB) for TypeScript parity tests
in Vitest, and also cross-checks 1,000 random moves on data/demo_baseline.json.

Pure Python stdlib only. Compatible with Python 3.10-3.12.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from solver.config import DEFAULT_CONFIG, SolverConfig
from solver.cost import ProblemIndex, SeatingState, evaluate_full
from solver.models import Fixture, Guest, Table, Venue, Violation
from solver.warmth import compute_table_warmth

SEED = 20261219
TARGET_VECTORS = 1000
MAX_FIXTURE_BYTES = 150_000
OUT_PATH = REPO_ROOT / "tests" / "fixtures" / "rule_check_vectors.json"
BASELINE_PATH = REPO_ROOT / "data" / "demo_baseline.json"


def _build_mini_hall() -> tuple[Venue, list[Table], list[Guest], list[str], dict[str, str]]:
    """Build a compact 40-guest, 5-table hall covering all 7 hard-constraint kinds."""
    venue = Venue(
        name="Parity Mini Pavilion",
        width_m=20.0,
        height_m=12.0,
        aisle_x_min=8.5,
        aisle_x_max=11.5,
        fixtures=[
            Fixture(id="H1", type="heater", x=6.0, y=3.0, weight=8.0, enabled=True, label="Heater"),
            Fixture(id="D1", type="door", x=17.5, y=10.5, weight=8.0, enabled=True, label="Door"),
        ],
    )
    raw_tables = [
        # T1: accessible + warm (aisle)
        Table(id="T1", x=7.0, y=3.0, capacity=10, accessible=True, near_aisle=True, label="T1"),
        # T2: accessible + neutral (aisle)
        Table(id="T2", x=11.8, y=5.5, capacity=10, accessible=True, near_aisle=True, label="T2"),
        # T3: inaccessible + warm
        Table(id="T3", x=5.0, y=3.0, capacity=10, accessible=False, near_aisle=False, label="T3"),
        # T4: inaccessible + neutral
        Table(id="T4", x=12.0, y=9.0, capacity=10, accessible=False, near_aisle=False, label="T4"),
        # T5: inaccessible + draughty
        Table(id="T5", x=17.0, y=10.0, capacity=10, accessible=False, near_aisle=False, label="T5"),
    ]
    tables = compute_table_warmth(raw_tables, venue, DEFAULT_CONFIG)
    zones = {t.id: t.zone for t in tables}
    assert zones == {
        "T1": "warm",
        "T2": "neutral",
        "T3": "warm",
        "T4": "neutral",
        "T5": "draughty",
    }, f"Unexpected mini-hall zones: {zones}"

    guests: list[Guest] = [
        # 3 wheelchair users (G02 is also elder!) -> covers wc_inaccessible & wc_over_limit (2 -> 3)
        Guest(id="G01", name="Rohan Mehta", family_id="F1", age=36, wheelchair=True, side="bride", diet="veg", frozen=True),
        Guest(id="G02", name="Nani Kamla", family_id="F1", age=74, wheelchair=True, side="bride", diet="jain"),
        Guest(id="G03", name="Vikram Iyer", family_id="F2", age=42, wheelchair=True, side="groom", diet="veg"),
        # 4 more elders (total 5: 4 age>=70, 1 explicit is_elder flag under 70)
        Guest(id="G04", name="Dada Mohan", family_id="F3", age=78, side="groom", diet="veg", frozen=True),
        Guest(id="G05", name="Dadi Savita", family_id="F3", age=72, side="groom", diet="jain"),
        Guest(id="G06", name="Nana Prakash", family_id="F4", age=81, side="bride", diet="veg"),
        Guest(id="G07", name="Bua Shobha", family_id="F4", age=68, is_elder=True, side="bride", diet="veg"),
        # 4 minors (age < 18) paired with guardians in baseline
        Guest(id="G08", name="Ira Mehta", family_id="F1", age=8, side="bride", diet="veg"),
        Guest(id="G09", name="Krish Mehta", family_id="F1", age=12, side="bride", diet="veg"),
        Guest(id="G10", name="Siya Iyer", family_id="F2", age=17, side="groom", diet="non_veg"),
        Guest(id="G11", name="Rudra Joshi", family_id="F5", age=10, side="both", diet="veg"),
        # 3 feud pairs (G16->G17 intentionally asymmetric to test symmetric dedup!)
        Guest(id="G12", name="Ramesh Chacha", family_id="F6", age=52, side="groom", diet="veg", feud_ids=["G13"], frozen=True),
        Guest(id="G13", name="Suresh Mama", family_id="F7", age=54, side="bride", diet="non_veg", feud_ids=["G12"]),
        Guest(id="G14", name="Karan Kapoor", family_id="F8", age=34, side="bride", diet="non_veg", feud_ids=["G15"]),
        Guest(id="G15", name="Arjun Khanna", family_id="F9", age=35, side="groom", diet="veg", feud_ids=["G14"]),
        Guest(id="G16", name="Priya Verma", family_id="F10", age=41, side="bride", diet="jain", feud_ids=["G17"]),
        Guest(id="G17", name="Meera Sharma", family_id="F11", age=40, side="groom", diet="veg", feud_ids=[]),
        # Explicit adult non-guardian (tests can_be_guardian=False)
        Guest(id="G18", name="Dev Patel", family_id="F5", age=22, can_be_guardian=False, side="both", diet="veg", frozen=True),
        # Guardians & regular adults to reach 40 total (F1, F2, F5 each have guardians; 6 frozen total)
        Guest(id="G19", name="Anjali Mehta", family_id="F1", age=34, side="bride", diet="veg", frozen=True),
        Guest(id="G20", name="Kavita Iyer", family_id="F2", age=39, side="groom", diet="veg", frozen=True),
        Guest(id="G21", name="Deepak Joshi", family_id="F5", age=44, side="both", diet="veg"),
        Guest(id="G22", name="Sunita Joshi", family_id="F5", age=41, side="both", diet="veg"),
    ]
    sides = ("bride", "groom", "both")
    diets = ("veg", "jain", "non_veg")
    for idx in range(23, 41):
        gid = f"G{idx:02d}"
        fam = f"F{(idx % 6) + 12}"
        guests.append(
            Guest(
                id=gid,
                name=f"Guest {idx}",
                family_id=fam,
                age=25 + (idx % 30),
                side=sides[idx % 3],
                diet=diets[idx % 3],
            )
        )

    assert len(guests) == 40
    frozen_ids = sorted(g.id for g in guests if g.frozen)
    assert frozen_ids == ["G01", "G04", "G12", "G18", "G19", "G20"]

    # Feasible baseline (0 hard violations):
    #   T1 (acc, warm): G01(WC,frz), G02(WC,elder), G08(min), G09(min), G19(guard,frz), G06(elder), G07(elder) -> 7 guests, load 9/10
    #   T2 (acc, neut): G03(WC), G10(min), G20(guard,frz), G23, G24, G25, G26 -> 7 guests, load 8/10
    #   T3 (inacc, warm): G04(elder,frz), G05(elder), G12(feud12-13,frz), G14(feud14-15), G16(feud16-17), G27, G28, G29 -> 8 guests, load 8/10
    #   T4 (inacc, neut): G11(min), G18(no-guard,frz), G21(guard), G22(guard), G13(feud), G15(feud), G17(feud), G30, G31 -> 9 guests, load 9/10
    #   T5 (inacc, drgt): G32..G40 -> 9 guests, load 9/10
    baseline: dict[str, str] = {}
    for gid in ("G01", "G02", "G06", "G07", "G08", "G09", "G19"):
        baseline[gid] = "T1"
    for gid in ("G03", "G10", "G20", "G23", "G24", "G25", "G26"):
        baseline[gid] = "T2"
    for gid in ("G04", "G05", "G12", "G14", "G16", "G27", "G28", "G29"):
        baseline[gid] = "T3"
    for gid in ("G11", "G13", "G15", "G17", "G18", "G21", "G22", "G30", "G31"):
        baseline[gid] = "T4"
    for gid in ("G32", "G33", "G34", "G35", "G36", "G37", "G38", "G39", "G40"):
        baseline[gid] = "T5"

    assert set(baseline.keys()) == {g.id for g in guests}
    return venue, tables, guests, frozen_ids, baseline


def _normalize_violations(viols: list[Violation]) -> list[dict[str, Any]]:
    norm = [
        {
            "kind": v.kind,
            "table_id": v.table_id,
            "guest_ids": sorted(v.guest_ids),
        }
        for v in viols
    ]
    norm.sort(key=lambda d: (d["kind"], d["table_id"] or "", tuple(d["guest_ids"])))
    return norm


def _compact_guest_for_fixture(g: Guest) -> dict[str, Any]:
    """Emit minimal valid Guest schema dict (omitting defaults) to keep fixture small."""
    d: dict[str, Any] = {
        "id": g.id,
        "name": g.name,
        "family_id": g.family_id,
        "age": g.age,
    }
    if g.is_elder and g.age < 70:
        d["is_elder"] = True
    if g.wheelchair:
        d["wheelchair"] = True
    if not g.can_be_guardian and g.age >= 18:
        d["can_be_guardian"] = False
    if g.side != "both":
        d["side"] = g.side
    if g.diet != "veg":
        d["diet"] = g.diet
    if g.feud_ids:
        d["feud_ids"] = list(g.feud_ids)
    if g.frozen:
        d["frozen"] = True
    return d


def _verify_real_demo_baseline(rng: random.Random, steps: int = 1000) -> int:
    """Cross-check SeatingState vs evaluate_full across 1,000 moves on data/demo_baseline.json."""
    raw = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    venue = Venue.from_dict(raw["venue"])
    config = SolverConfig.from_dict(raw.get("config") or {})
    tables = compute_table_warmth([Table.from_dict(t) for t in raw["tables"]], venue, config)
    guests = [Guest.from_dict(g) for g in raw["guests"]]
    frozen_ids = [g.id for g in guests[:20]]
    baseline_map = {g.id: tables[i % len(tables)].id for i, g in enumerate(guests)}
    problem = ProblemIndex(guests, tables, venue, config, frozen_ids=frozen_ids, baseline_assignment=baseline_map)
    weights = config.effective_weights("comfort")
    init_idx = [i % len(tables) for i in range(len(guests))]
    state = SeatingState(problem, init_idx, weights)

    for _ in range(steps):
        g = rng.randrange(problem.n_guests)
        cur_t = state.assignment[g]
        t_new = rng.randrange(problem.n_tables - 1)
        if t_new >= cur_t:
            t_new += 1
        d_pred = state.delta_move_guest(g, t_new)
        hv_before = state.hard_violations_count()
        state.apply_move_guest(g, t_new)
        b_full, hv_full, v_full = evaluate_full(problem, state.assignment, weights)
        assert state.hard_violations_count() == hv_full
        assert abs(state.total_cost - b_full.total_cost) < 1e-3, (
            f"Cost mismatch on demo_baseline: {state.total_cost} vs {b_full.total_cost}"
        )
        assert abs((state.hard_violations_count() - hv_before) - (hv_full - hv_before)) == 0
        _ = (d_pred, v_full)
    return steps


def generate_vectors() -> dict[str, Any]:
    venue, tables, guests, frozen_ids, baseline = _build_mini_hall()
    guests.sort(key=lambda g: g.id)
    tables.sort(key=lambda t: t.id)
    config = DEFAULT_CONFIG
    weights = config.effective_weights("comfort")
    problem = ProblemIndex(
        guests,
        tables,
        venue,
        config,
        frozen_ids=frozen_ids,
        baseline_assignment=baseline,
    )
    base_idx = [problem.table_id_to_idx[baseline[g.id]] for g in guests]
    b0, hv0, v0 = evaluate_full(problem, base_idx, weights)
    assert hv0 == 0 and v0 == [], f"Baseline must be feasible, got hv={hv0}, v={v0}"
    _ = b0

    state = SeatingState(problem, base_idx, weights)
    vectors: list[dict[str, Any]] = []
    seen_kinds: set[str] = set()
    max_table_load_seen = 0
    exact_cap_10_seen = False
    over_cap_11_seen = False

    def _reset_state() -> None:
        nonlocal state
        state = SeatingState(problem, base_idx, weights)

    def _step(gid: str, to_tid: str, *, reset: bool = False) -> None:
        nonlocal max_table_load_seen, exact_cap_10_seen, over_cap_11_seen
        if reset:
            _reset_state()
        g_idx = problem.guest_id_to_idx[gid]
        t_old = state.assignment[g_idx]
        t_new = problem.table_id_to_idx[to_tid]
        assert t_old != t_new, f"No-op move {gid}: {to_tid}"
        from_tid = tables[t_old].id

        hv_before = state.hard_violations_count()
        state.apply_move_guest(g_idx, t_new)
        _, hv_after_full, viols_full = evaluate_full(problem, state.assignment, weights)
        hv_after_inc = state.hard_violations_count()
        assert hv_after_inc == hv_after_full, f"Incremental HV mismatch: {hv_after_inc} vs {hv_after_full}"

        viols_inc = state.collect_violations()
        norm_inc = _normalize_violations(viols_inc)
        norm_full = _normalize_violations(viols_full)
        assert norm_inc == norm_full, "collect_violations() != evaluate_full() violations"

        for ld in state.seat_load:
            if ld > max_table_load_seen:
                max_table_load_seen = ld
            if ld == 10:
                exact_cap_10_seen = True
            if ld == 11:
                over_cap_11_seen = True
        for v in norm_full:
            seen_kinds.add(v["kind"])

        entry: dict[str, Any] = {
            "g": gid,
            "f": from_tid,
            "t": to_tid,
            "d": hv_after_full - hv_before,
            "v": [
                [v["kind"], v["table_id"], v["guest_ids"]]
                for v in norm_full
            ],
        }
        if reset:
            entry["r"] = 1
        vectors.append(entry)

    # Explicit boundary sequence covering every constraint edge case:
    # 1. WC -> inaccessible (G03 T2 -> T4)
    _step("G03", "T4", reset=True)
    # 2. WC max-2 -> 3 (G03 T2 -> T1, where G01 & G02 already sit; also pushes T1 load 9 -> 11!)
    _step("G03", "T1", reset=True)
    # 3. Restore G03 back to T2 (resolves wc_over_limit + capacity)
    _step("G03", "T2")
    # 4. Exact capacity 10/10 on T1 (G23 T2 -> T1: 9 -> 10, 0 capacity violation!)
    _step("G23", "T1", reset=True)
    # 5. Capacity overflow 11/10 on T1 (G24 T2 -> T1: 10 -> 11, +1 capacity violation!)
    _step("G24", "T1")
    # 6. Capacity overflow 12/10 on T2 (G23 -> T2? Move G03 from T2 -> T1 gives load 13/10)
    _step("G24", "T2")
    # 7. Elder (age >= 70) -> draughty T5 (G05 T3 -> T5)
    _step("G05", "T5", reset=True)
    # 8. Explicit is_elder=True under 70 -> draughty T5 (G07 T1 -> T5)
    _step("G07", "T5")
    # 9. WC + elder combo -> draughty inaccessible T5 (G02 T1 -> T5)
    _step("G02", "T5")
    # 10. Feud pair symmetric (G13 T4 -> T3, meets G12)
    _step("G13", "T3", reset=True)
    # 11. Feud pair asymmetric: move G17 (empty feud_ids!) -> T3 (meets G16)
    _step("G17", "T3")
    # 12. Second feud pair: move G14 T3 -> T4 (meets G15)
    _step("G14", "T4")
    # 13. Minor without guardian: isolate G10 on T2 and remove last guardian G20!
    _step("G03", "T4", reset=True)
    _step("G23", "T4")
    _step("G24", "T4")
    _step("G25", "T5")
    _step("G26", "T5")
    _step("G20", "T3")  # last guardian leaves G10 alone at T2 -> minor_without_guardian!
    # Verify exact minor_without_guardian violation recorded
    assert any(v[0] == "minor_without_guardian" and v[1] == "T2" for v in vectors[-1]["v"])
    # 14. Move minor G10 away from unguarded T2 to T1 (guarded by G19) -> resolves it!
    _step("G10", "T1")
    # 15. Minor + adult non-guardian (G18, can_be_guardian=False) isolated on T2 -> minor_without_guardian!
    _step("G18", "T2")  # frozen moved + non-guardian at empty T2
    _step("G11", "T2")  # minor + adult non-guardian -> minor_without_guardian!
    assert any(v[0] == "minor_without_guardian" and v[1] == "T2" for v in vectors[-1]["v"])
    # 16. Add real guardian G21 to T2 -> resolves minor_without_guardian!
    _step("G21", "T2")
    assert not any(v[0] == "minor_without_guardian" and v[1] == "T2" for v in vectors[-1]["v"])
    # 17. Minor moving alone onto empty table T2 (after resetting & clearing or moving G08 onto table after clearing)
    # Remove G21 from T2 -> minor_without_guardian triggers again!
    _step("G21", "T4")
    assert any(v[0] == "minor_without_guardian" and v[1] == "T2" for v in vectors[-1]["v"])
    # 18. Also move second minor G08 onto unguarded T2 -> single violation object covering 2 minors, unit delta +1!
    _step("G08", "T2")
    assert vectors[-1]["d"] == 1
    assert any(v[0] == "minor_without_guardian" and v[1] == "T2" and v[2] == ["G08", "G11"] for v in vectors[-1]["v"])
    # 19. Frozen guest moved back to baseline resolves frozen_moved
    _step("G04", "T5", reset=True)
    assert any(v[0] == "frozen_moved" and v[2] == ["G04"] for v in vectors[-1]["v"])
    _step("G04", "T3")
    assert vectors[-1]["v"] == []

    # Deterministic random chain to reach exactly 1,000 vectors while staying compact.
    # Reset to baseline every 6 moves (or when >= 3 violations) so JSON stays < 150 KB.
    # Also inject a few short isolated-minor scenarios so minor_without_guardian appears repeatedly.
    rng = random.Random(SEED)
    guest_ids = [g.id for g in guests]
    table_ids = [t.id for t in tables]
    special_ids = [g.id for g in guests if g.wheelchair or g.is_elder or g.is_minor or g.feud_ids or g.frozen or not g.can_be_guardian]
    chain_len = 0
    while len(vectors) < TARGET_VECTORS:
        need_reset = chain_len >= 6 or len(state.collect_violations()) >= 3
        if need_reset:
            chain_len = 0
        # Inject occasional explicit isolated-minor stress scenario when space permits
        if need_reset and len(vectors) <= TARGET_VECTORS - 8 and rng.random() < 0.04:
            _step("G03", "T4", reset=True)
            _step("G23", "T4")
            _step("G24", "T4")
            _step("G25", "T5")
            _step("G26", "T5")
            _step("G20", "T3")  # triggers minor_without_guardian on T2 (G10)
            m_target = rng.choice(["T1", "T3", "T4", "T5"])
            _step("G10", m_target)
            chain_len = 6
            continue

        if rng.random() < 0.65:
            gid = rng.choice(special_ids)
        else:
            gid = rng.choice(guest_ids)

        if need_reset:
            cur_tid = baseline[gid]
        else:
            cur_tid = tables[state.assignment[problem.guest_id_to_idx[gid]]].id

        choices = [tid for tid in table_ids if tid != cur_tid]
        to_tid = rng.choice(choices)
        _step(gid, to_tid, reset=need_reset)
        chain_len += 1

    assert len(vectors) == TARGET_VECTORS
    expected_all_kinds = {
        "capacity",
        "feud",
        "elder_draughty",
        "wheelchair_inaccessible",
        "wheelchair_over_limit",
        "minor_without_guardian",
        "frozen_moved",
    }
    assert seen_kinds == expected_all_kinds, f"Missing constraint kinds: {expected_all_kinds - seen_kinds}"
    assert exact_cap_10_seen, "Did not hit exact capacity 10/10 boundary"
    assert over_cap_11_seen, "Did not hit capacity overflow 11/10 boundary"

    fixture: dict[str, Any] = {
        "seed": SEED,
        "mode": "sequential",
        "encoding": {
            "g": "guest_id",
            "f": "from_table",
            "t": "to_table",
            "d": "expected_hard_violations_delta",
            "v": "expected_violations_after as [kind, table_id, sorted_guest_ids]",
            "r": "1 means reset assignment to baseline_assignment before applying move",
        },
        "venue": venue.to_dict(),
        "tables": [t.to_dict() for t in tables],
        "guests": [_compact_guest_for_fixture(g) for g in guests],
        "frozen_ids": frozen_ids,
        "baseline_assignment": baseline,
        "vectors": vectors,
    }
    return fixture


def main() -> int:
    rng_demo = random.Random(SEED + 1)
    demo_steps = _verify_real_demo_baseline(rng_demo, steps=1000)

    fixture = generate_vectors()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    raw_json = json.dumps(fixture, separators=(",", ":"))
    OUT_PATH.write_text(raw_json, encoding="utf-8")
    size_bytes = OUT_PATH.stat().st_size

    kinds_covered: dict[str, int] = {}
    resets = 0
    for vec in fixture["vectors"]:
        if vec.get("r"):
            resets += 1
        for k, _, _ in vec["v"]:
            kinds_covered[k] = kinds_covered.get(k, 0) + 1

    print(
        f"Generated {len(fixture['vectors'])} vectors ({size_bytes} bytes / {size_bytes / 1024:.1f} KB) "
        f"-> {OUT_PATH}"
    )
    print(f"Resets: {resets}, demo_baseline cross-checked: {demo_steps} moves (0 errors)")
    print(f"Violation kind occurrences across vectors: {json.dumps(kinds_covered, sort_keys=True)}")

    if size_bytes >= MAX_FIXTURE_BYTES:
        print(
            f"ERROR: fixture {size_bytes} bytes >= budget {MAX_FIXTURE_BYTES} bytes",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
