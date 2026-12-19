"""Deterministic Simulated Annealing seating solver for Shaadi Seating.

Pure Python stdlib only. Compatible with Python 3.10-3.12.
"""

from __future__ import annotations

import math
import random
import time
from collections.abc import Iterable
from types import MappingProxyType
from typing import Any

from solver.config import DEFAULT_CONFIG, FLAVOR_LABELS, SoftWeights, SolverConfig
from solver.cost import (
    ZONE_WARM,
    ProblemIndex,
    SeatingState,
    evaluate_full,
)
from solver.models import FLAVORS, CompactPlanResult, Guest, Table, Venue
from solver.warmth import compute_table_warmth

_FLAVOR_SEED_OFFSET = MappingProxyType({
    "comfort": 17,
    "family": 31,
    "fewest_changes": 53,
})

# Deterministic fixed iteration cap calibrated for ~0.2-0.6s/flavor on 400-500 guests
# in Python 3.10/3.12 (well under the 3.0s/flavor Amendment #1 ceiling).
_DEFAULT_MAX_ITERS = 65_000
_DEFAULT_REPAIR_ITERS = 40_000
_WALL_CHECK_MASK = 2047  # Check emergency wall-clock stop every 2048 iterations.
_ADAPT_EPOCH = 2500  # Deterministic epoch length for adaptive SA tuning.


def _has_feud_at_table(
    problem: ProblemIndex,
    assignment: list[int],
    g: int,
    t: int,
) -> bool:
    for opp in problem.feud_adj[g]:
        if assignment[opp] == t:
            return True
    return False


def _score_candidate_table(
    problem: ProblemIndex,
    assignment: list[int],
    seat_load: list[int],
    wc_count: list[int],
    minor_count: list[int],
    guardian_count: list[int],
    fam_counts: list[int],
    friend_counts: list[int],
    bride_count: list[int],
    groom_count: list[int],
    diet_counts: list[int],
    g: int,
    t: int,
    flavor: str,
    weights: SoftWeights,
    has_guardian_coming: bool = False,
) -> tuple[float, float]:
    """Return (hard_pen, soft_pen) for placing single guest g at table t."""
    h = problem.hard
    hard_pen = 0.0

    is_wc = problem.is_wheelchair[g]
    load_add = 1 + problem.wc_extra_seats if is_wc else 1
    new_load = seat_load[t] + load_add
    cap = problem.table_cap[t]
    if new_load > cap:
        ov_before = max(0, seat_load[t] - cap)
        hard_pen += h.capacity * ((new_load - cap) - ov_before)

    if is_wc:
        if not problem.table_accessible[t]:
            hard_pen += h.wheelchair_inaccessible
        if wc_count[t] >= problem.max_wc_per_table:
            hard_pen += h.wheelchair_over_limit

    if problem.is_elder[g] and problem.table_is_draughty[t]:
        hard_pen += h.elder_draughty

    f_adj = problem.feud_adj[g]
    if f_adj:
        feuds = 0
        for opp in f_adj:
            if assignment[opp] == t:
                feuds += 1
        if feuds:
            hard_pen += h.feud * feuds

    if problem.is_minor[g] and guardian_count[t] == 0 and not has_guardian_coming:
        hard_pen += h.minor_without_guardian

    n_t = problem.n_tables
    soft_pen = 0.0

    if problem.is_elder[g]:
        if problem.table_is_not_warm[t]:
            soft_pen += weights.elder_warmth_miss
        soft_pen += weights.elder_cold_rank * (
            problem.elder_norm_prio[g] * problem.table_cold_gap[t]
        )

    f_idx = problem.guest_family[g]
    if fam_counts[f_idx * n_t + t] == 0:
        soft_pen += weights.family_split

    r_idx = problem.guest_friend[g]
    if r_idx >= 0 and friend_counts[r_idx * n_t + t] == 0:
        soft_pen += weights.friend_split

    # Side balance
    s = problem.side[g]
    b = bride_count[t]
    gr = groom_count[t]
    if s == 0:
        soft_pen += weights.side_imbalance * (min(b + 1, gr) - min(b, gr))
    elif s == 1:
        soft_pen += weights.side_imbalance * (min(b, gr + 1) - min(b, gr))

    # Diet cohesion
    d = problem.diet[g]
    base = t * 3
    if diet_counts[base + d] == 0 and (
        diet_counts[base] + diet_counts[base + 1] + diet_counts[base + 2] > 0
    ):
        soft_pen += weights.diet_split

    # Slight flavor-specific tie-breaking preference for distinct initial drafts.
    if flavor == "comfort":
        soft_pen -= 0.05 * problem.table_warmth[t]
    elif flavor == "family":
        # Prefer emptier tables slightly for full families, or fuller matching family tables.
        if fam_counts[f_idx * n_t + t] > 0:
            soft_pen -= 1.0
    else:  # fewest_changes draft
        soft_pen += 0.01 * t

    return hard_pen, soft_pen


def _place_guest_counters(
    problem: ProblemIndex,
    assignment: list[int],
    seat_load: list[int],
    wc_count: list[int],
    minor_count: list[int],
    guardian_count: list[int],
    fam_counts: list[int],
    friend_counts: list[int],
    bride_count: list[int],
    groom_count: list[int],
    diet_counts: list[int],
    g: int,
    t: int,
) -> None:
    n_t = problem.n_tables
    assignment[g] = t
    if problem.is_wheelchair[g]:
        wc_count[t] += 1
        seat_load[t] += 1 + problem.wc_extra_seats
    else:
        seat_load[t] += 1
    if problem.is_minor[g]:
        minor_count[t] += 1
    if problem.is_guardian[g]:
        guardian_count[t] += 1
    fam_counts[problem.guest_family[g] * n_t + t] += 1
    r_idx = problem.guest_friend[g]
    if r_idx >= 0:
        friend_counts[r_idx * n_t + t] += 1
    s = problem.side[g]
    if s == 0:
        bride_count[t] += 1
    elif s == 1:
        groom_count[t] += 1
    diet_counts[t * 3 + problem.diet[g]] += 1


def _unplace_guest_counters(
    problem: ProblemIndex,
    assignment: list[int],
    seat_load: list[int],
    wc_count: list[int],
    minor_count: list[int],
    guardian_count: list[int],
    fam_counts: list[int],
    friend_counts: list[int],
    bride_count: list[int],
    groom_count: list[int],
    diet_counts: list[int],
    g: int,
) -> int:
    n_t = problem.n_tables
    t = assignment[g]
    assignment[g] = -1
    if problem.is_wheelchair[g]:
        wc_count[t] -= 1
        seat_load[t] -= 1 + problem.wc_extra_seats
    else:
        seat_load[t] -= 1
    if problem.is_minor[g]:
        minor_count[t] -= 1
    if problem.is_guardian[g]:
        guardian_count[t] -= 1
    fam_counts[problem.guest_family[g] * n_t + t] -= 1
    r_idx = problem.guest_friend[g]
    if r_idx >= 0:
        friend_counts[r_idx * n_t + t] -= 1
    s = problem.side[g]
    if s == 0:
        bride_count[t] -= 1
    elif s == 1:
        groom_count[t] -= 1
    diet_counts[t * 3 + problem.diet[g]] -= 1
    return t


def _make_counters(
    problem: ProblemIndex,
) -> tuple[
    list[int],
    list[int],
    list[int],
    list[int],
    list[int],
    list[int],
    list[int],
    list[int],
    list[int],
    list[int],
]:
    n_g = problem.n_guests
    n_t = problem.n_tables
    n_f = problem.n_families
    n_r = problem.n_friends
    return (
        [-1] * n_g,
        [0] * n_t,
        [0] * n_t,
        [0] * n_t,
        [0] * n_t,
        [0] * (n_f * n_t),
        [0] * (n_r * n_t),
        [0] * n_t,
        [0] * n_t,
        [0] * (n_t * 3),
    )


def _group_can_fit_cleanly(
    problem: ProblemIndex,
    assignment: list[int],
    seat_load: list[int],
    wc_count: list[int],
    guardian_count: list[int],
    members: list[int],
    t: int,
) -> bool:
    if not members:
        return True
    need_load = 0
    need_wc = 0
    has_elder = False
    has_minor = False
    has_guardian = False
    for g in members:
        if problem.is_wheelchair[g]:
            need_wc += 1
            need_load += 1 + problem.wc_extra_seats
        else:
            need_load += 1
        if problem.is_elder[g]:
            has_elder = True
        if problem.is_minor[g]:
            has_minor = True
        if problem.is_guardian[g]:
            has_guardian = True
        if _has_feud_at_table(problem, assignment, g, t):
            return False

    if seat_load[t] + need_load > problem.table_cap[t]:
        return False
    if need_wc > 0:
        if not problem.table_accessible[t]:
            return False
        if wc_count[t] + need_wc > problem.max_wc_per_table:
            return False
    if has_elder and problem.table_is_draughty[t]:
        return False
    if has_minor and not has_guardian and guardian_count[t] == 0:
        return False
    return True


def _greedy_initial_solve(
    problem: ProblemIndex,
    flavor: str,
    weights: SoftWeights,
    rng: random.Random,
) -> list[int]:
    """Deterministic greedy feasible initializer with flavor-distinct ordering."""
    n_t = problem.n_tables
    n_f = problem.n_families
    (
        assignment,
        seat_load,
        wc_count,
        minor_count,
        guardian_count,
        fam_counts,
        friend_counts,
        bride_count,
        groom_count,
        diet_counts,
    ) = _make_counters(problem)

    if problem.n_guests == 0 or n_t == 0:
        return assignment

    # Anchor any locked guests first if current_assignment + frozen_ids were passed.
    for g in range(problem.n_guests):
        if problem.is_locked[g]:
            _place_guest_counters(
                problem,
                assignment,
                seat_load,
                wc_count,
                minor_count,
                guardian_count,
                fam_counts,
                friend_counts,
                bride_count,
                groom_count,
                diet_counts,
                g,
                problem.baseline_table[g],
            )

    def _fam_sort_key(f_idx: int) -> tuple[Any, ...]:
        members = problem.family_members[f_idx]
        has_wc = any(problem.is_wheelchair[g] for g in members)
        max_ep = max((problem.elder_priority[g] for g in members), default=0)
        has_eld = max_ep > 0
        has_min = any(problem.is_minor[g] for g in members)
        has_feud = any(problem.feud_adj[g] for g in members)
        size = len(members)
        fid = problem.family_ids[f_idx]
        if flavor == "comfort":
            # WC first, then highest-priority elders, then feuds, minors, larger families.
            return (
                0 if has_wc else 1,
                0 if has_eld else 1,
                -max_ep,
                0 if has_feud else 1,
                0 if has_min else 1,
                -size,
                problem.diet[members[0]],
                fid,
            )
        if flavor == "family":
            # WC first, then largest families with elders/minors, grouped by friend/side.
            fg = min(
                (problem.guest_friend[g] for g in members if problem.guest_friend[g] >= 0),
                default=999999,
            )
            return (
                0 if has_wc else 1,
                0 if has_eld else 1,
                0 if has_feud else 1,
                -size,
                fg,
                0 if has_min else 1,
                problem.side[members[0]],
                fid,
            )
        # fewest_changes baseline draft: stable ID-ordered feasible draft.
        return (
            0 if has_wc else 1,
            0 if has_eld else 1,
            0 if has_min else 1,
            0 if has_feud else 1,
            fid,
        )

    fam_order = sorted(range(n_f), key=_fam_sort_key)

    # Small deterministic jitter only for tie-breaking among identical table scores.
    table_order = list(range(n_t))
    if flavor == "comfort":
        table_order.sort(key=lambda t: (-problem.table_warmth[t], t))
    elif flavor == "family":
        # Prefer neutral/warm tables while keeping warmest tables somewhat open unless needed.
        table_order.sort(key=lambda t: (problem.table_is_draughty[t], t))
    else:
        # Neutral order for draft baseline.
        table_order = list(range(n_t))
        rng.shuffle(table_order)
        table_order.sort(key=lambda t: (0 if not problem.table_is_draughty[t] else 1))

    for f_idx in fam_order:
        unplaced = [g for g in problem.family_members[f_idx] if assignment[g] == -1]
        if not unplaced:
            continue

        # Comfort mode may seat an elder directly in a warm table if family doesn't fit cleanly
        # in the warmest zone; otherwise try placing the entire family together first.
        has_elder = any(problem.is_elder[g] for g in unplaced)
        best_fam_t = -1
        best_fam_key: tuple[float, float, int] | None = None

        for t in table_order:
            if not _group_can_fit_cleanly(
                problem,
                assignment,
                seat_load,
                wc_count,
                guardian_count,
                unplaced,
                t,
            ):
                continue
            # Score whole-family placement
            soft_sum = 0.0
            for g in unplaced:
                if problem.is_elder[g]:
                    if problem.table_is_not_warm[t]:
                        soft_sum += weights.elder_warmth_miss
                    soft_sum += weights.elder_cold_rank * (
                        problem.elder_norm_prio[g] * problem.table_cold_gap[t]
                    )
                r_idx = problem.guest_friend[g]
                if r_idx >= 0 and friend_counts[r_idx * n_t + t] == 0:
                    soft_sum += weights.friend_split
                s = problem.side[g]
                b = bride_count[t]
                gr = groom_count[t]
                if s == 0:
                    soft_sum += weights.side_imbalance * (min(b + 1, gr) - min(b, gr))
                elif s == 1:
                    soft_sum += weights.side_imbalance * (min(b, gr + 1) - min(b, gr))
                d = problem.diet[g]
                base = t * 3
                if diet_counts[base + d] == 0 and (
                    diet_counts[base] + diet_counts[base + 1] + diet_counts[base + 2] > 0
                ):
                    soft_sum += weights.diet_split

            # In comfort mode, slightly penalize placing non-elder families in warm tables
            # so warm seats stay reserved for elders.
            if flavor == "comfort" and not has_elder and problem.table_zone[t] == ZONE_WARM:
                soft_sum += 120.0
            elif flavor == "family" and not has_elder and problem.table_zone[t] == ZONE_WARM:
                soft_sum += 25.0
            elif not has_elder and problem.table_zone[t] == ZONE_WARM:
                soft_sum += 40.0

            # Avoid leaving tiny unusable gaps when tables are mostly full in fewest_changes.
            tie = t if flavor != "family" else -seat_load[t]
            key = (0.0, soft_sum, tie)
            if best_fam_key is None or key < best_fam_key:
                best_fam_key = key
                best_fam_t = t

        if best_fam_t >= 0:
            for g in unplaced:
                _place_guest_counters(
                    problem,
                    assignment,
                    seat_load,
                    wc_count,
                    minor_count,
                    guardian_count,
                    fam_counts,
                    friend_counts,
                    bride_count,
                    groom_count,
                    diet_counts,
                    g,
                    best_fam_t,
                )
            continue

        # Fallback: place members individually in safe order (WC, elder, guardian, minor, other).
        unplaced_sorted = sorted(
            unplaced,
            key=lambda g: (
                0 if problem.is_wheelchair[g] else 1,
                0 if problem.is_elder[g] else 1,
                -problem.elder_priority[g],
                0 if problem.is_guardian[g] else (1 if not problem.is_minor[g] else 2),
                g,
            ),
        )
        # Track if we already assigned a guardian inside this family for any minor.
        family_has_pending_guardian = any(problem.is_guardian[g] for g in unplaced_sorted)
        for idx_in_fam, g in enumerate(unplaced_sorted):
            remaining_guardians = any(
                problem.is_guardian[m] for m in unplaced_sorted[idx_in_fam + 1 :]
            )
            best_t = 0
            best_score: tuple[float, float, int] | None = None
            for t in table_order:
                hp, sp = _score_candidate_table(
                    problem,
                    assignment,
                    seat_load,
                    wc_count,
                    minor_count,
                    guardian_count,
                    fam_counts,
                    friend_counts,
                    bride_count,
                    groom_count,
                    diet_counts,
                    g,
                    t,
                    flavor,
                    weights,
                    has_guardian_coming=False,
                )
                # Keep at least one guardian paired with minors in the same family when possible.
                if (
                    problem.is_guardian[g]
                    and not remaining_guardians
                    and any(problem.is_minor[m] and assignment[m] == t for m in unplaced_sorted)
                ):
                    sp -= 50.0
                if (
                    not problem.is_elder[g]
                    and not problem.is_wheelchair[g]
                    and problem.table_zone[t] == ZONE_WARM
                    and flavor == "comfort"
                ):
                    sp += 80.0
                # Suppress unused warning
                _ = family_has_pending_guardian
                score = (hp, sp, t)
                if best_score is None or score < best_score:
                    best_score = score
                    best_t = t
            _place_guest_counters(
                problem,
                assignment,
                seat_load,
                wc_count,
                minor_count,
                guardian_count,
                fam_counts,
                friend_counts,
                bride_count,
                groom_count,
                diet_counts,
                g,
                best_t,
            )

    return assignment


def _repair_stage1_zero_move(
    problem: ProblemIndex,
    assignment: list[int],
    seat_load: list[int],
    wc_count: list[int],
    minor_count: list[int],
    guardian_count: list[int],
    fam_counts: list[int],
    friend_counts: list[int],
    bride_count: list[int],
    groom_count: list[int],
    diet_counts: list[int],
    members: list[int],
    weights: SoftWeights,
) -> int:
    """Stage 1: try seating the entire arriving family together with 0 existing moves.

    Prefers warm tables when the arriving family includes an elder (when warm capacity allows).
    Returns the chosen target table index, or -1 if no zero-move cohesive fit exists.
    """
    n_t = problem.n_tables
    has_elder = any(problem.is_elder[g] for g in members)
    need_wc = any(problem.is_wheelchair[g] for g in members)

    best_direct = -1
    best_direct_key: tuple[int, float, int, int] | None = None
    for t in range(n_t):
        if not _group_can_fit_cleanly(
            problem, assignment, seat_load, wc_count, guardian_count, members, t
        ):
            continue
        is_warm = problem.table_zone[t] == ZONE_WARM
        warm_tier = 0 if (has_elder and is_warm) else (1 if has_elder else 0)
        warm_pen = 0.0
        if has_elder:
            warm_pen = sum(
                (weights.elder_warmth_miss if problem.table_is_not_warm[t] else 0.0)
                + weights.elder_cold_rank
                * problem.elder_norm_prio[g]
                * problem.table_cold_gap[t]
                for g in members
                if problem.is_elder[g]
            )
        elif is_warm:
            warm_pen = 50.0
        # Preserve accessible tables for future wheelchair users when not needed.
        if not need_wc and problem.table_accessible[t]:
            warm_pen += 0.5
        key = (warm_tier, warm_pen, seat_load[t], t)
        if best_direct_key is None or key < best_direct_key:
            best_direct_key = key
            best_direct = t

    if best_direct >= 0:
        for g in members:
            _place_guest_counters(
                problem,
                assignment,
                seat_load,
                wc_count,
                minor_count,
                guardian_count,
                fam_counts,
                friend_counts,
                bride_count,
                groom_count,
                diet_counts,
                g,
                best_direct,
            )
    return best_direct


def _find_two_hop_shift(
    problem: ProblemIndex,
    assignment: list[int],
    seat_load: list[int],
    wc_count: list[int],
    minor_count: list[int],
    guardian_count: list[int],
    fam_counts: list[int],
    friend_counts: list[int],
    bride_count: list[int],
    groom_count: list[int],
    diet_counts: list[int],
    g: int,
    origin_t: int,
    weights: SoftWeights,
) -> tuple[int, int, int, float] | None:
    """Find a 2-hop non-frozen chain: move g -> mid_t while shifting non-frozen h: mid_t -> end_t.

    Returns (mid_t, h, end_t, soft_score) or None if no valid 2-hop shift exists.
    """
    n_t = problem.n_tables
    if n_t < 3:
        return None
    g_is_wc = problem.is_wheelchair[g]
    g_is_elder = problem.is_elder[g]
    g_is_minor = problem.is_minor[g]
    g_is_guard = problem.is_guardian[g]
    g_load = (1 + problem.wc_extra_seats) if g_is_wc else 1
    g_feuds = problem.feud_adj[g]

    best: tuple[float, int, int, int] | None = None

    for mid_t in range(n_t):
        if mid_t == origin_t:
            continue
        if g_is_wc and not problem.table_accessible[mid_t]:
            continue
        if g_is_elder and problem.table_is_draughty[mid_t]:
            continue

        mid_seated = [x for x in range(problem.n_guests) if assignment[x] == mid_t]
        # Locked guests at mid_t must not feud with g.
        if g_feuds and any(problem.is_locked[x] and x in g_feuds for x in mid_seated):
            continue
        # Only try 2-hop through tables where removing 1 guest can make g fit.
        mid_non_locked = [x for x in mid_seated if not problem.is_locked[x]]
        if not mid_non_locked:
            continue

        # Sort candidates to minimize disruption: feud-conflicting first, then WC if needed,
        # then non-elder non-WC non-minor guests from smallest table family presence.
        mid_non_locked.sort(
            key=lambda x: (
                0 if (g_feuds and x in g_feuds) else 1,
                0 if (g_is_wc and wc_count[mid_t] >= problem.max_wc_per_table and problem.is_wheelchair[x]) else 1,
                1 if problem.is_elder[x] else 0,
                1 if problem.is_wheelchair[x] else 0,
                1 if problem.is_minor[x] else 0,
                fam_counts[problem.guest_family[x] * n_t + mid_t],
                x,
            )
        )

        # Bound inner scan per intermediate table for deterministic fast execution.
        for h in mid_non_locked[:6]:
            h_is_wc = problem.is_wheelchair[h]
            h_load = (1 + problem.wc_extra_seats) if h_is_wc else 1
            if seat_load[mid_t] - h_load + g_load > problem.table_cap[mid_t]:
                continue
            new_wc_mid = wc_count[mid_t] - (1 if h_is_wc else 0) + (1 if g_is_wc else 0)
            if new_wc_mid > problem.max_wc_per_table:
                continue
            if g_feuds and any(x != h and x in g_feuds for x in mid_seated):
                continue
            new_min_mid = minor_count[mid_t] - (1 if problem.is_minor[h] else 0) + (1 if g_is_minor else 0)
            new_grd_mid = guardian_count[mid_t] - (1 if problem.is_guardian[h] else 0) + (1 if g_is_guard else 0)
            if new_min_mid > 0 and new_grd_mid == 0:
                continue

            # Temporarily move h out and g into mid_t to evaluate clean landing end_t for h.
            _unplace_guest_counters(
                problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                fam_counts, friend_counts, bride_count, groom_count, diet_counts, h,
            )
            _place_guest_counters(
                problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                fam_counts, friend_counts, bride_count, groom_count, diet_counts, g, mid_t,
            )

            best_end = -1
            best_end_sp = 0.0
            for end_t in range(n_t):
                if end_t == origin_t or end_t == mid_t:
                    continue
                hp, sp = _score_candidate_table(
                    problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                    fam_counts, friend_counts, bride_count, groom_count, diet_counts,
                    h, end_t, "fewest_changes", weights,
                )
                if hp == 0.0 and (best_end < 0 or sp < best_end_sp):
                    best_end = end_t
                    best_end_sp = sp

            # Roll back temp state.
            _unplace_guest_counters(
                problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                fam_counts, friend_counts, bride_count, groom_count, diet_counts, g,
            )
            _place_guest_counters(
                problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                fam_counts, friend_counts, bride_count, groom_count, diet_counts, h, mid_t,
            )

            if best_end >= 0:
                _, g_sp = _score_candidate_table(
                    problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                    fam_counts, friend_counts, bride_count, groom_count, diet_counts,
                    g, mid_t, "fewest_changes", weights,
                )
                cand_score = g_sp + best_end_sp
                cand = (cand_score, mid_t, h, best_end)
                if best is None or cand < best:
                    best = cand
                break  # First valid minimal candidate for this mid_t is already best-ordered.

    if best is None:
        return None
    return best[1], best[2], best[3], best[0]


def _repair_stage2_ejection_chain(
    problem: ProblemIndex,
    assignment: list[int],
    seat_load: list[int],
    wc_count: list[int],
    minor_count: list[int],
    guardian_count: list[int],
    fam_counts: list[int],
    friend_counts: list[int],
    bride_count: list[int],
    groom_count: list[int],
    diet_counts: list[int],
    members: list[int],
    weights: SoftWeights,
    max_warm_ripple: int,
) -> tuple[int, list[int]] | None:
    """Stage 2: minimal 1-hop & 2-hop non-frozen ejection chain to seat members together.

    Returns (target_table_idx, displaced_guest_indices) on success, or None if infeasible.
    """
    n_t = problem.n_tables
    need_load = sum(
        (1 + problem.wc_extra_seats) if problem.is_wheelchair[g] else 1 for g in members
    )
    need_wc = sum(1 for g in members if problem.is_wheelchair[g])
    has_elder = any(problem.is_elder[g] for g in members)
    has_minor = any(problem.is_minor[g] for g in members)
    has_guardian = any(problem.is_guardian[g] for g in members)

    # Plan format: (warm_tier, n_moves, soft_pen, target_t, move_ops)
    # where move_ops is ordered list of (guest_idx, dest_table_idx).
    best_plan: tuple[int, int, float, int, list[tuple[int, int]]] | None = None

    for t in range(n_t):
        if need_wc > 0 and (not problem.table_accessible[t] or need_wc > problem.max_wc_per_table):
            continue
        if has_elder and problem.table_is_draughty[t]:
            continue
        if need_load > problem.table_cap[t]:
            continue

        seated = [g for g in range(problem.n_guests) if assignment[g] == t]
        blocked = False
        locked_load = 0
        locked_wc = 0
        for s in seated:
            if problem.is_locked[s]:
                locked_load += (1 + problem.wc_extra_seats) if problem.is_wheelchair[s] else 1
                if problem.is_wheelchair[s]:
                    locked_wc += 1
                for m in members:
                    if s in problem.feud_adj[m]:
                        blocked = True
                        break
            if blocked:
                break
        if blocked:
            continue
        if locked_load + need_load > problem.table_cap[t]:
            continue
        if locked_wc + need_wc > problem.max_wc_per_table:
            continue

        candidates = [g for g in seated if not problem.is_locked[g]]
        forced_bump: list[int] = []
        optional_bump: list[int] = []
        for g in candidates:
            if any(g in problem.feud_adj[m] for m in members):
                forced_bump.append(g)
            else:
                optional_bump.append(g)

        optional_bump.sort(
            key=lambda g: (
                1 if problem.is_elder[g] else 0,
                1 if problem.is_wheelchair[g] else 0,
                1 if problem.is_minor[g] else 0,
                fam_counts[problem.guest_family[g] * n_t + t],
                g,
            )
        )

        to_bump = list(forced_bump)
        bump_set: set[int] = set(to_bump)
        cur_load = seat_load[t] - sum(
            (1 + problem.wc_extra_seats) if problem.is_wheelchair[g] else 1 for g in to_bump
        )
        cur_wc = wc_count[t] - sum(1 for g in to_bump if problem.is_wheelchair[g])

        if cur_wc + need_wc > problem.max_wc_per_table:
            for g in optional_bump:
                if cur_wc + need_wc <= problem.max_wc_per_table:
                    break
                if problem.is_wheelchair[g]:
                    to_bump.append(g)
                    bump_set.add(g)
                    cur_load -= 1 + problem.wc_extra_seats
                    cur_wc -= 1

        if cur_load + need_load > problem.table_cap[t]:
            for g in optional_bump:
                if cur_load + need_load <= problem.table_cap[t]:
                    break
                if g in bump_set:
                    continue
                to_bump.append(g)
                bump_set.add(g)
                cur_load -= (1 + problem.wc_extra_seats) if problem.is_wheelchair[g] else 1
                if problem.is_wheelchair[g]:
                    cur_wc -= 1

        if cur_load + need_load > problem.table_cap[t]:
            continue
        if cur_wc + need_wc > problem.max_wc_per_table:
            continue

        # Ensure minors remaining at t still have a guardian; if needed, also bump remaining minors.
        rem_minors_list = [
            g for g in seated if g not in bump_set and problem.is_minor[g]
        ]
        rem_guards = (1 if has_guardian else 0) + sum(
            1 for g in seated if g not in bump_set and problem.is_guardian[g]
        )
        if (has_minor or rem_minors_list) and rem_guards == 0:
            # Cannot leave arriving minors unguarded; if only existing minors are unguarded,
            # bump non-locked remaining minors too when feasible.
            if has_minor:
                continue
            if any(problem.is_locked[m] for m in rem_minors_list):
                continue
            for m in rem_minors_list:
                to_bump.append(m)
                bump_set.add(m)

        # Temporarily unplace bumped guests and place arriving family at target table t.
        saved_tables = [
            (
                g,
                _unplace_guest_counters(
                    problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                    fam_counts, friend_counts, bride_count, groom_count, diet_counts, g,
                ),
            )
            for g in to_bump
        ]
        for m in members:
            _place_guest_counters(
                problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                fam_counts, friend_counts, bride_count, groom_count, diet_counts, m, t,
            )

        rehome_ops: list[tuple[int, int]] = []
        moved_second_hop: list[tuple[int, int]] = []  # (guest, original_table) for rollback
        total_rehome_soft = 0.0
        ok = True

        for g in to_bump:
            # 1-hop direct landing first.
            best_dest = -1
            best_dest_key: tuple[float, int] | None = None
            for dest in range(n_t):
                if dest == t:
                    continue
                hp, sp = _score_candidate_table(
                    problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                    fam_counts, friend_counts, bride_count, groom_count, diet_counts,
                    g, dest, "fewest_changes", weights,
                )
                if hp == 0.0:
                    k = (sp, dest)
                    if best_dest_key is None or k < best_dest_key:
                        best_dest_key = k
                        best_dest = dest
            if best_dest >= 0:
                _place_guest_counters(
                    problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                    fam_counts, friend_counts, bride_count, groom_count, diet_counts, g, best_dest,
                )
                rehome_ops.append((g, best_dest))
                total_rehome_soft += best_dest_key[0] if best_dest_key is not None else 0.0
                continue

            # 2-hop ejection chain fallback: move g -> mid_t, shifting non-frozen h: mid_t -> end_t.
            two_hop = _find_two_hop_shift(
                problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                fam_counts, friend_counts, bride_count, groom_count, diet_counts,
                g, t, weights,
            )
            if two_hop is None:
                ok = False
                break
            mid_t, h, end_t, chain_soft = two_hop
            h_old = _unplace_guest_counters(
                problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                fam_counts, friend_counts, bride_count, groom_count, diet_counts, h,
            )
            moved_second_hop.append((h, h_old))
            _place_guest_counters(
                problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                fam_counts, friend_counts, bride_count, groom_count, diet_counts, g, mid_t,
            )
            _place_guest_counters(
                problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                fam_counts, friend_counts, bride_count, groom_count, diet_counts, h, end_t,
            )
            rehome_ops.append((g, mid_t))
            rehome_ops.append((h, end_t))
            total_rehome_soft += chain_soft

        # Roll back temporary simulation completely.
        for g_op, _ in reversed(rehome_ops):
            _unplace_guest_counters(
                problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                fam_counts, friend_counts, bride_count, groom_count, diet_counts, g_op,
            )
        for h, h_old in reversed(moved_second_hop):
            _place_guest_counters(
                problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                fam_counts, friend_counts, bride_count, groom_count, diet_counts, h, h_old,
            )
        for m in reversed(members):
            _unplace_guest_counters(
                problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                fam_counts, friend_counts, bride_count, groom_count, diet_counts, m,
            )
        for g, old_t in saved_tables:
            _place_guest_counters(
                problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                fam_counts, friend_counts, bride_count, groom_count, diet_counts, g, old_t,
            )

        if ok:
            distinct_moved = len({g_op for g_op, _ in rehome_ops})
            is_warm = problem.table_zone[t] == ZONE_WARM
            warm_tier = 0 if (has_elder and is_warm and distinct_moved <= max_warm_ripple) else (
                1 if has_elder else 0
            )
            soft_pen = total_rehome_soft
            if has_elder:
                soft_pen += sum(
                    (weights.elder_warmth_miss if problem.table_is_not_warm[t] else 0.0)
                    + weights.elder_cold_rank
                    * problem.elder_norm_prio[m]
                    * problem.table_cold_gap[t]
                    for m in members
                    if problem.is_elder[m]
                )
            elif is_warm:
                soft_pen += 50.0
            if need_wc == 0 and problem.table_accessible[t]:
                soft_pen += 0.5
            cand = (warm_tier, distinct_moved, soft_pen, t, rehome_ops)
            if best_plan is None or cand[:4] < best_plan[:4]:
                best_plan = cand

    if best_plan is None:
        return None

    _, _, _, target_t, rehome_ops = best_plan
    displaced_ids: list[int] = []
    seen_disp: set[int] = set()
    for g_op, _ in rehome_ops:
        if g_op not in seen_disp:
            seen_disp.add(g_op)
            displaced_ids.append(g_op)

    for g_op in displaced_ids:
        _unplace_guest_counters(
            problem, assignment, seat_load, wc_count, minor_count, guardian_count,
            fam_counts, friend_counts, bride_count, groom_count, diet_counts, g_op,
        )
    for m in members:
        _place_guest_counters(
            problem, assignment, seat_load, wc_count, minor_count, guardian_count,
            fam_counts, friend_counts, bride_count, groom_count, diet_counts, m, target_t,
        )
    for g_op, dest in rehome_ops:
        _place_guest_counters(
            problem, assignment, seat_load, wc_count, minor_count, guardian_count,
            fam_counts, friend_counts, bride_count, groom_count, diet_counts, g_op, dest,
        )
    return target_t, displaced_ids


def _greedy_initial_repair(
    problem: ProblemIndex,
    weights: SoftWeights,
    max_warm_ripple: int,
) -> tuple[list[int], bool, list[int]]:
    """Run Stages 1 & 2 of repair: zero-move insertion, then 1/2-hop ejection chains.

    Returns (assignment, all_cohesive_ok, displaced_guest_indices).
    """
    (
        assignment,
        seat_load,
        wc_count,
        minor_count,
        guardian_count,
        fam_counts,
        friend_counts,
        bride_count,
        groom_count,
        diet_counts,
    ) = _make_counters(problem)

    if problem.n_guests == 0 or problem.n_tables == 0:
        return assignment, True, []

    # Seat all guests that already exist in baseline_assignment.
    unseated_by_fam: dict[int, list[int]] = {}
    for g in range(problem.n_guests):
        bt = problem.baseline_table[g]
        if bt >= 0:
            _place_guest_counters(
                problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                fam_counts, friend_counts, bride_count, groom_count, diet_counts, g, bt,
            )
        else:
            unseated_by_fam.setdefault(problem.guest_family[g], []).append(g)

    # Order new families: WC first, elders next, largest first.
    fam_keys = sorted(
        unseated_by_fam.keys(),
        key=lambda f: (
            0 if any(problem.is_wheelchair[g] for g in unseated_by_fam[f]) else 1,
            0 if any(problem.is_elder[g] for g in unseated_by_fam[f]) else 1,
            -len(unseated_by_fam[f]),
            problem.family_ids[f],
        ),
    )

    all_cohesive_ok = True
    displaced_all: list[int] = []
    displaced_seen: set[int] = set()

    for f_idx in fam_keys:
        members = unseated_by_fam[f_idx]
        # Stage 1: zero-move cohesive insertion (elder -> warm table when available).
        if _repair_stage1_zero_move(
            problem, assignment, seat_load, wc_count, minor_count, guardian_count,
            fam_counts, friend_counts, bride_count, groom_count, diet_counts,
            members, weights,
        ) >= 0:
            continue

        # Stage 2: minimal 1-hop & 2-hop non-frozen ejection chain.
        chain_res = _repair_stage2_ejection_chain(
            problem, assignment, seat_load, wc_count, minor_count, guardian_count,
            fam_counts, friend_counts, bride_count, groom_count, diet_counts,
            members, weights, max_warm_ripple,
        )
        if chain_res is not None:
            _, disp = chain_res
            for g_d in disp:
                if g_d not in displaced_seen:
                    displaced_seen.add(g_d)
                    displaced_all.append(g_d)
            continue

        # Fallback: insert members individually (WC, elder, guardian, minor, other).
        all_cohesive_ok = False
        members_sorted = sorted(
            members,
            key=lambda g: (
                0 if problem.is_wheelchair[g] else 1,
                0 if problem.is_elder[g] else 1,
                -problem.elder_priority[g],
                0 if problem.is_guardian[g] else (1 if not problem.is_minor[g] else 2),
                g,
            ),
        )
        for g in members_sorted:
            best_t = 0
            best_score: tuple[float, float, int] | None = None
            for t in range(problem.n_tables):
                hp, sp = _score_candidate_table(
                    problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                    fam_counts, friend_counts, bride_count, groom_count, diet_counts,
                    g, t, "fewest_changes", weights,
                )
                k = (hp, sp, t)
                if best_score is None or k < best_score:
                    best_score = k
                    best_t = t
            _place_guest_counters(
                problem, assignment, seat_load, wc_count, minor_count, guardian_count,
                fam_counts, friend_counts, bride_count, groom_count, diet_counts, g, best_t,
            )

    return assignment, all_cohesive_ok, displaced_all


def _repair_stage3_polish_displaced(
    problem: ProblemIndex,
    best_assignment: list[int],
    weights: SoftWeights,
    displaced_guests: list[int],
    safety_deadline: float,
    t0: float,
) -> list[int]:
    """Stage 3 (when Stages 1-2 achieved hv==0 cohesively): optimize displaced landings.

    Strictly preserves hv==0, frozen_moved==0, arriving family cohesion, and moved_count.
    """
    n_t = problem.n_tables
    if not displaced_guests or n_t < 2:
        return best_assignment

    state = SeatingState(problem, best_assignment, weights)
    if state.hard_cost > 0.0:
        return best_assignment

    base_moved = state.moved_count
    is_locked = problem.is_locked
    candidates = [g for g in displaced_guests if not is_locked[g]]
    if not candidates:
        return best_assignment

    delta_move = state.delta_move_guest
    apply_move = state.apply_move_guest
    baseline_table = problem.baseline_table

    # Pass 1: try relocating each displaced guest to a strictly lower-cost feasible table
    # (never increasing moved_count; returning to baseline reduces moved_count!).
    for g in candidates:
        if (time.perf_counter() - t0) >= safety_deadline:
            break
        t_old = state.assignment[g]
        bt = baseline_table[g]
        best_t = t_old
        best_d = -1e-9
        for t_new in range(n_t):
            if t_new == t_old:
                continue
            d = delta_move(g, t_new)
            if d < best_d:
                # Never risk introducing a hard violation or exceeding current moved_count.
                apply_move(g, t_new)
                ok = state.hard_cost == 0.0 and state.moved_count <= base_moved
                if ok:
                    best_d = d
                    best_t = t_new
                apply_move(g, t_old)
        if best_t != t_old:
            apply_move(g, best_t)
            base_moved = state.moved_count
            if bt >= 0 and best_t == bt:
                continue

    # Pass 2: try pairwise swaps among displaced guests to improve flavor soft cost without
    # adding moves or breaking feasibility.
    if len(candidates) >= 2 and (time.perf_counter() - t0) < safety_deadline:
        delta_swap = state.delta_swap_guests
        n_c = len(candidates)
        for i in range(n_c):
            if (time.perf_counter() - t0) >= safety_deadline:
                break
            g1 = candidates[i]
            t1 = state.assignment[g1]
            for j in range(i + 1, n_c):
                g2 = candidates[j]
                t2 = state.assignment[g2]
                if t1 == t2:
                    continue
                d = delta_swap(g1, g2)
                if d < -1e-9:
                    apply_move(g1, t2)
                    apply_move(g2, t1)
                    if state.hard_cost == 0.0 and state.moved_count <= base_moved:
                        t1 = t2
                    else:
                        apply_move(g1, t1)
                        apply_move(g2, t2)

    return list(state.assignment)


def _pick_violation_target(
    state: SeatingState,
    rng: random.Random,
    is_locked: list[bool],
) -> tuple[int, int] | None:
    """Suggest a targeted (guest_idx, target_table_idx) move to fix a hard violation."""
    p = state.problem
    n_t = p.n_tables
    if n_t < 2:
        return None
    assignment = state.assignment

    # Collect movable guests currently involved in violations.
    if state.total_elder_draughty > 0 and p.non_draughty_tables:
        bad = [
            g
            for g in p.elder_indices
            if not is_locked[g] and p.table_is_draughty[assignment[g]]
        ]
        if bad:
            g = rng.choice(bad)
            nd = p.non_draughty_tables
            return g, rng.choice(nd)

    if (state.total_wc_inacc > 0 or state.total_wc_over > 0) and p.accessible_tables:
        bad = [
            g
            for g in p.wheelchair_indices
            if not is_locked[g]
            and (
                not p.table_accessible[assignment[g]]
                or state.wc_count[assignment[g]] > p.max_wc_per_table
            )
        ]
        if bad:
            g = rng.choice(bad)
            acc = [t for t in p.accessible_tables if t != assignment[g]]
            if acc:
                return g, rng.choice(acc)

    if state.total_feud_pairs > 0:
        bad = []
        for u, v in p.feud_pairs:
            if assignment[u] == assignment[v]:
                if not is_locked[u]:
                    bad.append(u)
                if not is_locked[v]:
                    bad.append(v)
        if bad:
            g = rng.choice(bad)
            t_old = assignment[g]
            t_new = rng.randrange(n_t - 1)
            if t_new >= t_old:
                t_new += 1
            return g, t_new

    if state.total_minor_no_guard > 0:
        bad = [
            g
            for g in p.minor_indices
            if not is_locked[g] and state.guardian_count[assignment[g]] == 0
        ]
        if bad:
            g = rng.choice(bad)
            guard_tables = [
                t for t in range(n_t) if t != assignment[g] and state.guardian_count[t] > 0
            ]
            if guard_tables:
                return g, rng.choice(guard_tables)

    if state.total_cap_excess > 0:
        overloaded = [t for t in range(n_t) if state.seat_load[t] > p.table_cap[t]]
        underfull = [t for t in range(n_t) if state.seat_load[t] < p.table_cap[t]]
        if overloaded and underfull:
            bad_t_set = set(overloaded)
            bad = [
                g
                for g in range(p.n_guests)
                if not is_locked[g] and assignment[g] in bad_t_set
            ]
            if bad:
                return rng.choice(bad), rng.choice(underfull)

    return None


def _run_sa(
    state: SeatingState,
    rng: random.Random,
    config: SolverConfig,
    max_iters: int,
    safety_deadline: float,
    t0: float,
    repair_mode: bool,
) -> tuple[list[int], int]:
    """Run deterministic adaptive SA on state; returns (best_assignment, iterations_executed)."""
    p = state.problem
    n_t = p.n_tables
    if p.n_guests == 0 or n_t < 2 or max_iters <= 0:
        return list(state.assignment), 0

    is_locked = p.is_locked
    movable_guests = [g for g in range(p.n_guests) if not is_locked[g]]
    if not movable_guests:
        return list(state.assignment), 0
    n_mov = len(movable_guests)

    movable_families = [
        f
        for f in range(p.n_families)
        if not p.family_has_frozen[f] and len(p.family_members[f]) >= 2
    ]
    n_mfam = len(movable_families)

    base_p_move = config.prob_move_guest
    base_p_swap = config.prob_swap_guests
    base_p_fam = max(0.0, 1.0 - base_p_move - base_p_swap)
    if n_mfam == 0:
        total_ms = base_p_move + base_p_swap
        w_move = base_p_move / total_ms if total_ms > 0.0 else 0.55
        w_swap = 1.0 - w_move
        w_fam = 0.0
    else:
        total_all = base_p_move + base_p_swap + base_p_fam
        w_move = base_p_move / total_all
        w_swap = base_p_swap / total_all
        w_fam = base_p_fam / total_all
    p_move = w_move
    p_move_swap = w_move + w_swap

    t_start = min(config.sa_initial_temp, 220.0) if repair_mode else config.sa_initial_temp
    t_end = max(1e-4, config.sa_min_temp)
    if t_start <= t_end:
        t_start = t_end * 10.0
    alpha = (t_end / t_start) ** (1.0 / max_iters)
    alpha_fast = alpha ** 1.18
    cur_alpha = alpha
    temp = t_start

    best_hard = 0 if state.hard_cost == 0.0 else state.hard_violations_count()
    best_moved = state.moved_count
    best_total = state.total_cost
    best_assignment = list(state.assignment)

    last_hard_improve = 0
    last_any_improve = 0
    hard_reheats_left = 2
    soft_reheats_left = 1 if not repair_mode else 1
    reheat_interval = max(2000, max_iters // 8)
    soft_reheat_interval = max(8000, max_iters // 4)
    reheat_temp = config.sa_reheat_hard_temp

    # Deterministic early exit once converged & plateaued after minimum sweeps.
    min_iters = max(12_000, min(max_iters, max(25 * n_mov, 16_000)))
    plateau_patience = max(8_000, max_iters // 5)

    rand = rng.random
    exp = math.exp
    perf_counter = time.perf_counter

    assignment = state.assignment
    is_wc = p.is_wheelchair
    is_elder = p.is_elder
    acc_tables = p.accessible_tables
    n_acc = len(acc_tables)
    nd_tables = p.non_draughty_tables
    n_nd = len(nd_tables)
    warm_tables = p.warm_tables
    n_warm = len(warm_tables)
    fam_members = p.family_members
    elder_warmth_cost = state.elder_warmth_cost
    ftc = state.family_table_counts
    seat_load = state.seat_load
    wc_count = state.wc_count
    table_cap = p.table_cap
    table_accessible = p.table_accessible
    table_draughty = p.table_is_draughty
    guest_load = p.guest_load
    max_wc = p.max_wc_per_table
    h_cap = state._h_cap
    h_elder_dr = state._h_elder_draughty
    h_wc_inacc = state._h_wc_inacc
    h_wc_over = state._h_wc_over
    max_ep = max(p.elder_norm_prio, default=0.0)
    max_cg = max(p.table_cold_gap, default=0.0)
    single_soft_bound = (
        state._w_family_split
        + state._w_friend_split
        + state._w_elder_miss
        + state._w_elder_cold * max_ep * max_cg
        + state._w_side_imb
        + state._w_diet_split
        + state._w_move_penalty
        + 1.0
    )
    swap_soft_bound = 2.0 * single_soft_bound
    n_t_m1 = n_t - 1

    delta_move = state.delta_move_guest
    apply_move = state.apply_move_guest
    delta_swap = state.delta_swap_guests
    hv_count = state.hard_violations_count

    epoch_attempts = 0
    epoch_accepts = 0
    imp_move = 0
    imp_swap = 0
    imp_fam = 0
    next_epoch_it = _ADAPT_EPOCH

    iters = 0
    for it in range(1, max_iters + 1):
        iters = it
        if (it & _WALL_CHECK_MASK) == 0:
            if (perf_counter() - t0) >= safety_deadline:
                break

        accepted = False
        move_kind = 0  # 0=move, 1=swap, 2=family
        improved_any = False
        inv_temp = -1.0 / temp

        # Targeted repair move when hard violations are active.
        if state.hard_cost > 0.0 and rand() < 0.65:
            target = _pick_violation_target(state, rng, is_locked)
            if target is not None:
                g, t_new = target
                t_old = assignment[g]
                if t_new != t_old:
                    delta = delta_move(g, t_new)
                    if delta <= 0.0:
                        apply_move(g, t_new)
                        accepted = True
                    else:
                        x = delta * inv_temp
                        if x > -500.0 and rand() < exp(x):
                            apply_move(g, t_new)
                            accepted = True
                    epoch_attempts += 1
                    if accepted:
                        epoch_accepts += 1
                        hc = 0 if state.hard_cost == 0.0 else hv_count()
                        tc = state.total_cost
                        mc = state.moved_count
                        is_better = (
                            (hc < best_hard)
                            or (hc == best_hard and repair_mode and hc == 0 and (mc < best_moved or (mc == best_moved and tc < best_total - 1e-6)))
                            or (hc == best_hard and (not repair_mode or hc > 0) and tc < best_total - 1e-6)
                        )
                        if is_better:
                            if hc < best_hard:
                                last_hard_improve = it
                            best_hard = hc
                            best_moved = mc
                            best_total = tc
                            best_assignment = list(assignment)
                            last_any_improve = it
                            imp_move += 1
                    temp *= cur_alpha
                    if (
                        state.hard_cost > 0.0
                        and hard_reheats_left > 0
                        and (it - last_hard_improve) >= reheat_interval
                        and it < (max_iters * 85 // 100)
                    ):
                        temp = reheat_temp if reheat_temp > temp else temp
                        hard_reheats_left -= 1
                        last_hard_improve = it
                    continue

        u = rand()
        if u < p_move:
            g = movable_guests[int(rand() * n_mov)]
            t_old = assignment[g]
            if is_wc[g] and n_acc > 1 and rand() < 0.75:
                t_new = acc_tables[int(rand() * n_acc)]
                if t_new == t_old:
                    t_new = int(rand() * n_t_m1)
                    if t_new >= t_old:
                        t_new += 1
            elif is_elder[g] and n_nd > 1 and rand() < 0.75:
                if n_warm > 0 and rand() < 0.55:
                    t_new = warm_tables[int(rand() * n_warm)]
                else:
                    t_new = nd_tables[int(rand() * n_nd)]
                if t_new == t_old:
                    t_new = int(rand() * n_t_m1)
                    if t_new >= t_old:
                        t_new += 1
            else:
                t_new = int(rand() * n_t_m1)
                if t_new >= t_old:
                    t_new += 1

            if state.hard_cost == 0.0:
                ld = guest_load[g]
                min_h = 0.0
                if seat_load[t_new] + ld > table_cap[t_new]:
                    min_h += h_cap * (seat_load[t_new] + ld - table_cap[t_new])
                if is_elder[g] and table_draughty[t_new]:
                    min_h += h_elder_dr
                if is_wc[g]:
                    if not table_accessible[t_new]:
                        min_h += h_wc_inacc
                    if wc_count[t_new] >= max_wc:
                        min_h += h_wc_over
                if min_h > 0.0 and (min_h - single_soft_bound) * inv_temp <= -500.0:
                    delta = min_h
                else:
                    delta = delta_move(g, t_new)
            else:
                delta = delta_move(g, t_new)
            if delta <= 0.0:
                apply_move(g, t_new)
                accepted = True
            else:
                x = delta * inv_temp
                if x > -500.0 and rand() < exp(x):
                    apply_move(g, t_new)
                    accepted = True

        elif u < p_move_swap and n_mov >= 2:
            move_kind = 1
            g1 = movable_guests[int(rand() * n_mov)]
            g2 = movable_guests[int(rand() * n_mov)]
            t1 = assignment[g1]
            t2 = assignment[g2]
            if g1 != g2 and t1 != t2:
                skip_swap = False
                if state.hard_cost == 0.0:
                    min_h = 0.0
                    dl = guest_load[g2] - guest_load[g1]
                    if dl > 0 and seat_load[t1] + dl > table_cap[t1]:
                        min_h += h_cap * (seat_load[t1] + dl - table_cap[t1])
                    elif dl < 0 and seat_load[t2] - dl > table_cap[t2]:
                        min_h += h_cap * (seat_load[t2] - dl - table_cap[t2])
                    if is_elder[g1] and table_draughty[t2]:
                        min_h += h_elder_dr
                    if is_elder[g2] and table_draughty[t1]:
                        min_h += h_elder_dr
                    if is_wc[g1] != is_wc[g2]:
                        if is_wc[g1]:
                            if not table_accessible[t2]:
                                min_h += h_wc_inacc
                            if wc_count[t2] >= max_wc:
                                min_h += h_wc_over
                        else:
                            if not table_accessible[t1]:
                                min_h += h_wc_inacc
                            if wc_count[t1] >= max_wc:
                                min_h += h_wc_over
                    if min_h > 0.0 and (min_h - swap_soft_bound) * inv_temp <= -500.0:
                        skip_swap = True
                if not skip_swap:
                    delta = delta_swap(g1, g2)
                    if delta <= 0.0:
                        apply_move(g1, t2)
                        apply_move(g2, t1)
                        accepted = True
                    else:
                        x = delta * inv_temp
                        if x > -500.0 and rand() < exp(x):
                            apply_move(g1, t2)
                            apply_move(g2, t1)
                            accepted = True

        elif n_mfam > 0:
            move_kind = 2
            fam_idx = movable_families[int(rand() * n_mfam)]
            t_new = int(rand() * n_t)
            members = fam_members[fam_idx]
            n_mem = len(members)
            if ftc[fam_idx * n_t + t_new] != n_mem:
                skip_fam = False
                if state.hard_cost == 0.0:
                    add_load = 0
                    add_wc = 0
                    add_eld = 0
                    for g in members:
                        if assignment[g] != t_new:
                            add_load += guest_load[g]
                            if is_wc[g]:
                                add_wc += 1
                            if is_elder[g]:
                                add_eld += 1
                    min_h = 0.0
                    if seat_load[t_new] + add_load > table_cap[t_new]:
                        min_h += h_cap * (seat_load[t_new] + add_load - table_cap[t_new])
                    if add_eld and table_draughty[t_new]:
                        min_h += h_elder_dr * add_eld
                    if add_wc:
                        if not table_accessible[t_new]:
                            min_h += h_wc_inacc * add_wc
                        if wc_count[t_new] + add_wc > max_wc:
                            min_h += h_wc_over * (wc_count[t_new] + add_wc - max_wc)
                    if min_h > 0.0 and (min_h - n_mem * single_soft_bound) * inv_temp <= -500.0:
                        skip_fam = True
                if not skip_fam:
                    moved: list[tuple[int, int]] = []
                    for g in members:
                        tg = assignment[g]
                        if tg != t_new:
                            moved.append((g, tg))
                    if moved:
                        saved_hard = state.hard_cost
                        saved_soft = state.soft_cost
                        saved_total = state.total_cost
                        saved_ec = state.total_elder_cold
                        saved_ew: list[tuple[int, float]] = [(t_new, elder_warmth_cost[t_new])]
                        for _, tg in moved:
                            found = False
                            for tk, _ in saved_ew:
                                if tk == tg:
                                    found = True
                                    break
                            if not found:
                                saved_ew.append((tg, elder_warmth_cost[tg]))

                        for g, _ in moved:
                            apply_move(g, t_new)
                        delta = state.total_cost - saved_total

                        if delta <= 0.0:
                            accepted = True
                        else:
                            x = delta * inv_temp
                            if x > -500.0 and rand() < exp(x):
                                accepted = True
                            else:
                                for g, tg in reversed(moved):
                                    apply_move(g, tg)
                                state.hard_cost = saved_hard
                                state.soft_cost = saved_soft
                                state.total_cost = saved_total
                                state.total_elder_cold = saved_ec
                                for t_k, val in saved_ew:
                                    elder_warmth_cost[t_k] = val

        epoch_attempts += 1
        if accepted:
            epoch_accepts += 1
            hc = 0 if state.hard_cost == 0.0 else hv_count()
            tc = state.total_cost
            mc = state.moved_count
            if hc < best_hard:
                best_hard = hc
                best_moved = mc
                best_total = tc
                best_assignment = list(assignment)
                last_hard_improve = it
                last_any_improve = it
                improved_any = True
            elif hc == best_hard:
                if repair_mode and hc == 0:
                    if mc < best_moved or (mc == best_moved and tc < best_total - 1e-6):
                        best_moved = mc
                        best_total = tc
                        best_assignment = list(assignment)
                        last_any_improve = it
                        improved_any = True
                elif tc < best_total - 1e-6:
                    best_total = tc
                    best_assignment = list(assignment)
                    last_any_improve = it
                    improved_any = True
            if improved_any:
                if move_kind == 0:
                    imp_move += 1
                elif move_kind == 1:
                    imp_swap += 1
                else:
                    imp_fam += 1

        temp *= cur_alpha
        if temp < t_end:
            temp = t_end

        if it == next_epoch_it:
            next_epoch_it += _ADAPT_EPOCH
            acc_rate = epoch_accepts / epoch_attempts if epoch_attempts else 0.0
            # Adaptive temperature schedule: accelerate cooling when feasible & accepting heavily;
            # hold normal cooling when infeasible or acceptance is tight.
            if state.hard_cost == 0.0 and acc_rate > 0.55:
                cur_alpha = alpha_fast
            else:
                cur_alpha = alpha

            # Acceptance/improvement-tuned move-type weights (bounded, deterministic).
            total_imp = imp_move + imp_swap + imp_fam
            if total_imp >= 3:
                target_m = imp_move / total_imp
                target_s = imp_swap / total_imp
                target_f = imp_fam / total_imp if n_mfam > 0 else 0.0
                w_move = 0.7 * w_move + 0.3 * target_m
                w_swap = 0.7 * w_swap + 0.3 * target_s
                if n_mfam > 0:
                    w_fam = 0.7 * w_fam + 0.3 * target_f
                    if w_move < 0.25:
                        w_move = 0.25
                    elif w_move > 0.65:
                        w_move = 0.65
                    if w_swap < 0.20:
                        w_swap = 0.20
                    elif w_swap > 0.55:
                        w_swap = 0.55
                    if w_fam < 0.10:
                        w_fam = 0.10
                    elif w_fam > 0.35:
                        w_fam = 0.35
                    s_w = w_move + w_swap + w_fam
                    w_move /= s_w
                    w_swap /= s_w
                    w_fam /= s_w
                else:
                    if w_move < 0.30:
                        w_move = 0.30
                    elif w_move > 0.70:
                        w_move = 0.70
                    w_swap = 1.0 - w_move
                p_move = w_move
                p_move_swap = w_move + w_swap

            epoch_attempts = 0
            epoch_accepts = 0
            imp_move = 0
            imp_swap = 0
            imp_fam = 0

        if (
            state.hard_cost > 0.0
            and hard_reheats_left > 0
            and (it - last_hard_improve) >= reheat_interval
            and it < (max_iters * 85 // 100)
        ):
            temp = reheat_temp if reheat_temp > temp else temp
            hard_reheats_left -= 1
            last_hard_improve = it
        elif (
            best_hard == 0
            and (it - last_any_improve) >= soft_reheat_interval
        ):
            if soft_reheats_left > 0 and it < (max_iters * 75 // 100):
                # Restore best feasible basin and do one deterministic gentle reheat.
                state = SeatingState(p, best_assignment, state.weights)
                assignment = state.assignment
                elder_warmth_cost = state.elder_warmth_cost
                ftc = state.family_table_counts
                seat_load = state.seat_load
                wc_count = state.wc_count
                delta_move = state.delta_move_guest
                apply_move = state.apply_move_guest
                delta_swap = state.delta_swap_guests
                hv_count = state.hard_violations_count
                reheat_soft = t_start * 0.25
                temp = reheat_soft if reheat_soft > temp else temp
                soft_reheats_left -= 1
                last_any_improve = it
            elif it >= min_iters and (it - last_any_improve) >= plateau_patience:
                break

    return best_assignment, iters


def _polish_best(
    problem: ProblemIndex,
    best_assignment: list[int],
    weights: SoftWeights,
    safety_deadline: float,
    t0: float,
    repair_mode: bool,
) -> list[int]:
    """Deterministic greedy single-guest polish pass (strictly improving)."""
    n_t = problem.n_tables
    if problem.n_guests == 0 or n_t < 2:
        return best_assignment

    state = SeatingState(problem, best_assignment, weights)
    is_locked = problem.is_locked

    # First try improving elders & split families, then remaining guests (skip in heavy repair
    # when move penalty already locks everything tightly).
    if repair_mode:
        candidates = [
            g for g in range(problem.n_guests)
            if not is_locked[g] and problem.baseline_table[g] == -1
        ]
    else:
        candidates = [
            g for g in range(problem.n_guests) if not is_locked[g]
        ]

    delta_move = state.delta_move_guest
    apply_move = state.apply_move_guest
    assignment = state.assignment
    seat_load = state.seat_load
    wc_count = state.wc_count
    table_cap = problem.table_cap
    table_accessible = problem.table_accessible
    table_draughty = problem.table_is_draughty
    guest_load = problem.guest_load
    is_wc = problem.is_wheelchair
    is_elder = problem.is_elder
    max_wc = problem.max_wc_per_table

    for g in candidates:
        if (time.perf_counter() - t0) >= safety_deadline:
            break
        t_old = assignment[g]
        best_t = t_old
        best_d = -1e-9
        feasible_now = state.hard_cost == 0.0
        ld = guest_load[g]
        g_eld = is_elder[g]
        g_wc = is_wc[g]
        for t_new in range(n_t):
            if t_new == t_old:
                continue
            if feasible_now:
                if seat_load[t_new] + ld > table_cap[t_new]:
                    continue
                if g_eld and table_draughty[t_new]:
                    continue
                if g_wc and (not table_accessible[t_new] or wc_count[t_new] >= max_wc):
                    continue
            d = delta_move(g, t_new)
            if d < best_d:
                best_d = d
                best_t = t_new
        if best_t != t_old:
            apply_move(g, best_t)

    return list(state.assignment)


def _compute_max_iters(per_flavor_budget: float, repair_mode: bool) -> int:
    base = _DEFAULT_REPAIR_ITERS if repair_mode else _DEFAULT_MAX_ITERS
    if per_flavor_budget >= 3.0:
        return base
    # Deterministic budget-scaled cap for tighter caller budgets.
    scale = max(0.05, per_flavor_budget / 3.0)
    return max(1_000, int(base * scale))


def solve_single(
    guests: list[Guest],
    tables: list[Table],
    venue: Venue | None = None,
    config: SolverConfig = DEFAULT_CONFIG,
    seed: int = 101,
    flavor: str = "comfort",
    budget_sec: float | None = None,
    current_assignment: dict[str, str] | None = None,
    frozen_ids: Iterable[str] | None = None,
    move_penalty: float | None = None,
    repair_mode: bool = False,
) -> CompactPlanResult:
    """Solve seating for a single flavor and return a CompactPlanResult."""
    t0 = time.perf_counter()

    # Validates flavor name eagerly.
    weights = config.effective_weights(
        flavor,
        move_penalty_override=move_penalty,
        repair_mode=repair_mode,
    )

    per_flavor_budget = (
        float(budget_sec) if budget_sec is not None else float(config.per_flavor_budget_sec)
    )
    safety_deadline = 0.95 * per_flavor_budget

    warmed_tables = (
        compute_table_warmth(tables, venue, config) if venue is not None else list(tables)
    )

    if not guests:
        elapsed = time.perf_counter() - t0
        empty_problem = ProblemIndex(
            guests, warmed_tables, venue, config, frozen_ids, current_assignment
        )
        cost, hard_c, viols = evaluate_full(empty_problem, [], weights)
        return CompactPlanResult(
            flavor=flavor,
            flavor_label=FLAVOR_LABELS.get(flavor, flavor),
            seed=seed,
            table_indices=[],
            hard_violations=hard_c,
            violations_count=len(viols),
            cost=cost,
            elapsed_sec=elapsed,
            iterations=0,
            moved_count=0,
        )
    if not warmed_tables:
        raise ValueError("Cannot assign guests with no tables")

    flavor_seed = seed * 1009 + _FLAVOR_SEED_OFFSET.get(flavor, 0)
    rng = random.Random(flavor_seed)

    problem = ProblemIndex(
        guests=guests,
        tables=warmed_tables,
        venue=venue,
        config=config,
        frozen_ids=frozen_ids,
        baseline_assignment=current_assignment,
    )

    if repair_mode:
        init_assignment, all_cohesive_ok, displaced = _greedy_initial_repair(
            problem, weights, config.repair_max_moves_family_5
        )
        state = SeatingState(problem, init_assignment, weights)
        if all_cohesive_ok and state.hard_cost == 0.0:
            # Stages 1/2 already yielded a feasible cohesive placement with minimal ripple.
            # Stage 3: bounded local polish strictly over displaced guests (never increases ripple,
            # never moves frozen guests, never breaks arriving family cohesion).
            iters = 0
            if (time.perf_counter() - t0) < safety_deadline:
                best_assignment = _repair_stage3_polish_displaced(
                    problem, init_assignment, weights, displaced, safety_deadline, t0
                )
            else:
                best_assignment = init_assignment
        else:
            # Stage 3 fallback: bounded adaptive SA over non-locked guests to resolve conflicts
            # and return the smallest-ripple feasible solution found.
            max_iters = _compute_max_iters(per_flavor_budget, repair_mode=True)
            best_assignment, iters = _run_sa(
                state=state,
                rng=rng,
                config=config,
                max_iters=max_iters,
                safety_deadline=safety_deadline,
                t0=t0,
                repair_mode=True,
            )
            if (time.perf_counter() - t0) < safety_deadline:
                best_assignment = _polish_best(
                    problem, best_assignment, weights, safety_deadline, t0, repair_mode=True
                )
    else:
        init_assignment = _greedy_initial_solve(problem, flavor, weights, rng)
        # In solve mode, fewest_changes anchors its move penalty to the greedy draft baseline
        # when no current_assignment was provided.
        if flavor == "fewest_changes" and not current_assignment:
            draft_map = {
                guests[g].id: warmed_tables[init_assignment[g]].id
                for g in range(len(guests))
            }
            problem = ProblemIndex(
                guests=guests,
                tables=warmed_tables,
                venue=venue,
                config=config,
                frozen_ids=frozen_ids,
                baseline_assignment=draft_map,
            )

        state = SeatingState(problem, init_assignment, weights)
        max_iters = _compute_max_iters(per_flavor_budget, repair_mode=False)
        best_assignment, iters = _run_sa(
            state=state,
            rng=rng,
            config=config,
            max_iters=max_iters,
            safety_deadline=safety_deadline,
            t0=t0,
            repair_mode=False,
        )

        if (time.perf_counter() - t0) < safety_deadline:
            best_assignment = _polish_best(
                problem, best_assignment, weights, safety_deadline, t0, repair_mode=False
            )

    cost, hard_c, viols = evaluate_full(problem, best_assignment, weights)
    moved_count = sum(
        1
        for g in range(problem.n_guests)
        if problem.baseline_table[g] >= 0 and best_assignment[g] != problem.baseline_table[g]
    )
    elapsed = time.perf_counter() - t0

    return CompactPlanResult(
        flavor=flavor,
        flavor_label=FLAVOR_LABELS.get(flavor, flavor),
        seed=seed,
        table_indices=best_assignment,
        hard_violations=hard_c,
        violations_count=len(viols),
        cost=cost,
        elapsed_sec=elapsed,
        iterations=iters,
        moved_count=moved_count,
    )


def solve_all_flavors(
    guests: list[Guest],
    tables: list[Table],
    venue: Venue | None = None,
    config: SolverConfig = DEFAULT_CONFIG,
    seed: int = 101,
    budget_sec: float | None = None,
    current_assignment: dict[str, str] | None = None,
    frozen_ids: Iterable[str] | None = None,
    move_penalty: float | None = None,
    repair_mode: bool = False,
) -> dict[str, CompactPlanResult]:
    """Solve seating for all 3 flavors ('comfort', 'family', 'fewest_changes')."""
    total_budget = (
        float(budget_sec) if budget_sec is not None else float(config.solve_budget_sec)
    )
    per_flavor_budget = total_budget / len(FLAVORS)

    warmed_tables = (
        compute_table_warmth(tables, venue, config) if venue is not None else list(tables)
    )

    results: dict[str, CompactPlanResult] = {}
    for flavor in FLAVORS:
        results[flavor] = solve_single(
            guests=guests,
            tables=warmed_tables,
            venue=None,  # Already computed once above.
            config=config,
            seed=seed,
            flavor=flavor,
            budget_sec=per_flavor_budget,
            current_assignment=current_assignment,
            frozen_ids=frozen_ids,
            move_penalty=move_penalty,
            repair_mode=repair_mode,
        )
    return results
