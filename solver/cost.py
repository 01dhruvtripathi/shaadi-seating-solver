"""Fast O(1) incremental objective evaluator and independent oracle for Shaadi Seating.

Pure Python stdlib only. Compatible with Python 3.10-3.12.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from solver.config import DEFAULT_CONFIG, HardPenalties, SoftWeights, SolverConfig
from solver.models import CostBreakdown, Guest, Table, Venue, Violation

ZONE_DRAUGHTY = 0
ZONE_NEUTRAL = 1
ZONE_WARM = 2
_ZONE_TO_INT: dict[str, int] = {
    "draughty": ZONE_DRAUGHTY,
    "neutral": ZONE_NEUTRAL,
    "warm": ZONE_WARM,
}

SIDE_BRIDE = 0
SIDE_GROOM = 1
SIDE_BOTH = 2
_SIDE_TO_INT: dict[str, int] = {
    "bride": SIDE_BRIDE,
    "groom": SIDE_GROOM,
    "both": SIDE_BOTH,
}

DIET_VEG = 0
DIET_JAIN = 1
DIET_NON_VEG = 2
_DIET_TO_INT: dict[str, int] = {
    "veg": DIET_VEG,
    "jain": DIET_JAIN,
    "non_veg": DIET_NON_VEG,
}

_ELDER_PRIO_NORM = 75.0


class ProblemIndex:
    """Precomputed flat integer arrays for fast incremental seating evaluation."""

    def __init__(
        self,
        guests: list[Guest],
        tables: list[Table],
        venue: Venue | None = None,
        config: SolverConfig = DEFAULT_CONFIG,
        frozen_ids: Iterable[str] | None = None,
        baseline_assignment: dict[str, str] | None = None,
    ) -> None:
        self.guests: list[Guest] = guests
        self.tables: list[Table] = tables
        self.venue: Venue | None = venue
        self.config: SolverConfig = config
        self.hard: HardPenalties = config.hard
        self.max_wc_per_table: int = config.max_wheelchairs_per_table
        self.wc_extra_seats: int = config.wheelchair_extra_seats

        n_g = len(guests)
        n_t = len(tables)
        self.n_guests: int = n_g
        self.n_tables: int = n_t

        self.guest_id_to_idx: dict[str, int] = {g.id: i for i, g in enumerate(guests)}
        self.table_id_to_idx: dict[str, int] = {t.id: i for i, t in enumerate(tables)}

        frozen_set: set[str] = set(frozen_ids) if frozen_ids else set()

        # Table arrays
        self.table_cap: list[int] = [t.capacity for t in tables]
        self.table_accessible: list[bool] = [bool(t.accessible) for t in tables]
        self.table_near_aisle: list[bool] = [bool(t.near_aisle) for t in tables]
        self.table_zone: list[int] = [_ZONE_TO_INT.get(t.zone, ZONE_NEUTRAL) for t in tables]
        self.table_warmth: list[float] = [float(t.warmth) for t in tables]
        self.table_is_draughty: list[bool] = [z == ZONE_DRAUGHTY for z in self.table_zone]
        self.table_is_not_warm: list[bool] = [z != ZONE_WARM for z in self.table_zone]

        max_warmth = max(self.table_warmth, default=0.0)
        self.max_warmth: float = max_warmth
        self.table_cold_gap: list[float] = [
            max(0.0, max_warmth - w) for w in self.table_warmth
        ]

        # Family and friend group indexing
        fam_map: dict[str, int] = {}
        fam_members_mut: list[list[int]] = []
        self.family_ids: list[str] = []

        friend_map: dict[str, int] = {}
        friend_members_mut: list[list[int]] = []
        self.friend_ids: list[str] = []

        # Per-guest arrays
        guest_family: list[int] = [0] * n_g
        guest_friend: list[int] = [-1] * n_g
        side: list[int] = [SIDE_BOTH] * n_g
        diet: list[int] = [DIET_VEG] * n_g
        is_elder: list[bool] = [False] * n_g
        elder_priority: list[int] = [0] * n_g
        elder_norm_prio: list[float] = [0.0] * n_g
        is_wheelchair: list[bool] = [False] * n_g
        is_minor: list[bool] = [False] * n_g
        is_guardian: list[bool] = [False] * n_g
        is_frozen: list[bool] = [False] * n_g
        baseline_table: list[int] = [-1] * n_g

        elder_age_th = config.elder_age_threshold
        minor_age_th = config.minor_age_threshold
        base_map = baseline_assignment or {}

        for i, g in enumerate(guests):
            f_idx = fam_map.get(g.family_id)
            if f_idx is None:
                f_idx = len(self.family_ids)
                fam_map[g.family_id] = f_idx
                self.family_ids.append(g.family_id)
                fam_members_mut.append([])
            guest_family[i] = f_idx
            fam_members_mut[f_idx].append(i)

            if g.friend_group:
                r_idx = friend_map.get(g.friend_group)
                if r_idx is None:
                    r_idx = len(self.friend_ids)
                    friend_map[g.friend_group] = r_idx
                    self.friend_ids.append(g.friend_group)
                    friend_members_mut.append([])
                guest_friend[i] = r_idx
                friend_members_mut[r_idx].append(i)

            side[i] = _SIDE_TO_INT.get(g.side, SIDE_BOTH)
            diet[i] = _DIET_TO_INT.get(g.diet, DIET_VEG)

            elder_flag = bool(g.is_elder or g.age >= elder_age_th)
            is_elder[i] = elder_flag
            if elder_flag:
                prio = (
                    g.elder_priority
                    if g.elder_priority > 0
                    else (max(1, g.age) + (15 if g.wheelchair else 0))
                )
                elder_priority[i] = prio
                elder_norm_prio[i] = prio / _ELDER_PRIO_NORM

            is_wheelchair[i] = bool(g.wheelchair)

            minor_flag = bool(g.is_minor or g.age < minor_age_th)
            is_minor[i] = minor_flag
            is_guardian[i] = bool(g.can_be_guardian and not minor_flag)

            frozen_flag = bool(g.frozen or g.id in frozen_set)
            is_frozen[i] = frozen_flag

            if base_map:
                t_id = base_map.get(g.id)
                if t_id is not None:
                    t_idx = self.table_id_to_idx.get(t_id, -1)
                    baseline_table[i] = t_idx

        self.guest_family: list[int] = guest_family
        self.guest_friend: list[int] = guest_friend
        self.family_members: list[tuple[int, ...]] = [tuple(m) for m in fam_members_mut]
        self.friend_members: list[tuple[int, ...]] = [tuple(m) for m in friend_members_mut]
        self.n_families: int = len(self.family_ids)
        self.n_friends: int = len(self.friend_ids)

        self.side: list[int] = side
        self.diet: list[int] = diet
        self.is_elder: list[bool] = is_elder
        self.elder_priority: list[int] = elder_priority
        self.elder_norm_prio: list[float] = elder_norm_prio
        self.is_wheelchair: list[bool] = is_wheelchair
        self.is_minor: list[bool] = is_minor
        self.is_guardian: list[bool] = is_guardian
        self.is_frozen: list[bool] = is_frozen
        self.baseline_table: list[int] = baseline_table

        # A guest is actively locked when marked frozen and anchored to a baseline table.
        self.is_locked: list[bool] = [
            is_frozen[i] and baseline_table[i] >= 0 for i in range(n_g)
        ]
        self.family_has_frozen: list[bool] = [
            any(self.is_locked[m] for m in members)
            for members in self.family_members
        ]

        # Symmetric, deduplicated feud pairs and adjacency lists.
        pair_set: set[tuple[int, int]] = set()
        for i, g in enumerate(guests):
            if not g.feud_ids:
                continue
            for other_id in g.feud_ids:
                j = self.guest_id_to_idx.get(other_id)
                if j is None or j == i:
                    continue
                if i < j:
                    pair_set.add((i, j))
                else:
                    pair_set.add((j, i))

        self.feud_pairs: list[tuple[int, int]] = sorted(pair_set)
        adj_mut: list[list[int]] = [[] for _ in range(n_g)]
        for u, v in self.feud_pairs:
            adj_mut[u].append(v)
            adj_mut[v].append(u)
        self.feud_adj: list[tuple[int, ...]] = [tuple(a) for a in adj_mut]

        # Helpful precomputed index lists
        self.elder_indices: list[int] = [i for i in range(n_g) if is_elder[i]]
        self.wheelchair_indices: list[int] = [i for i in range(n_g) if is_wheelchair[i]]
        self.minor_indices: list[int] = [i for i in range(n_g) if is_minor[i]]
        self.accessible_tables: list[int] = [
            t for t in range(n_t) if self.table_accessible[t]
        ]
        self.non_draughty_tables: list[int] = [
            t for t in range(n_t) if not self.table_is_draughty[t]
        ]
        self.warm_tables: list[int] = [
            t for t in range(n_t) if self.table_zone[t] == ZONE_WARM
        ]
        self.tables_by_warmth_desc: list[int] = sorted(
            range(n_t), key=lambda t: (-self.table_warmth[t], t)
        )


def _distinct_diets(c0: int, c1: int, c2: int) -> int:
    return (1 if c0 > 0 else 0) + (1 if c1 > 0 else 0) + (1 if c2 > 0 else 0)


class SeatingState:
    """Mutable seating state with O(1) incremental hard and soft cost tracking.

    Note on frozen guests:
    - Single-guest move/swap APIs allow moving any guest (recording `frozen_moved_count`
      with the `frozen_moved` hard penalty) so callers can evaluate violations accurately.
    - Atomic family move APIs (`delta_move_family` / `apply_move_family`) are blocked
      (no-op, returning 0.0) when `problem.family_has_frozen[fam_idx]` is True.
    """

    def __init__(
        self,
        problem: ProblemIndex,
        table_indices: list[int],
        weights: SoftWeights,
    ) -> None:
        if len(table_indices) != problem.n_guests:
            raise ValueError(
                f"Expected {problem.n_guests} table indices, got {len(table_indices)}"
            )
        self.problem: ProblemIndex = problem
        self.weights: SoftWeights = weights
        self.assignment: list[int] = list(table_indices)

        n_g = problem.n_guests
        n_t = problem.n_tables
        n_f = problem.n_families
        n_r = problem.n_friends
        wc_extra = problem.wc_extra_seats
        max_wc = problem.max_wc_per_table

        # Per-table counters
        guest_count = [0] * n_t
        wc_count = [0] * n_t
        seat_load = [0] * n_t
        guardian_count = [0] * n_t
        minor_count = [0] * n_t
        feud_pairs_at_table = [0] * n_t
        elder_draughty_count = [0] * n_t
        elder_miss_count = [0] * n_t
        elder_warmth_cost = [0.0] * n_t
        bride_count = [0] * n_t
        groom_count = [0] * n_t
        diet_counts = [0] * (n_t * 3)

        family_table_counts = [0] * (n_f * n_t)
        friend_table_counts = [0] * (n_r * n_t)
        family_occupied = [0] * n_f
        friend_occupied = [0] * n_r

        moved_count = 0
        frozen_moved_count = 0

        guest_family = problem.guest_family
        guest_friend = problem.guest_friend
        side_arr = problem.side
        diet_arr = problem.diet
        is_elder = problem.is_elder
        elder_norm_prio = problem.elder_norm_prio
        is_wc = problem.is_wheelchair
        is_minor = problem.is_minor
        is_guardian = problem.is_guardian
        is_locked = problem.is_locked
        baseline_table = problem.baseline_table
        table_draughty = problem.table_is_draughty
        table_not_warm = problem.table_is_not_warm
        table_cold_gap = problem.table_cold_gap
        table_accessible = problem.table_accessible
        table_cap = problem.table_cap

        for g in range(n_g):
            t = self.assignment[g]
            if t < 0 or t >= n_t:
                raise ValueError(f"Guest index {g} assigned to invalid table index {t}")
            guest_count[t] += 1
            if is_wc[g]:
                wc_count[t] += 1
                seat_load[t] += 1 + wc_extra
            else:
                seat_load[t] += 1

            if is_guardian[g]:
                guardian_count[t] += 1
            if is_minor[g]:
                minor_count[t] += 1

            if is_elder[g]:
                if table_draughty[t]:
                    elder_draughty_count[t] += 1
                if table_not_warm[t]:
                    elder_miss_count[t] += 1
                elder_warmth_cost[t] += elder_norm_prio[g] * table_cold_gap[t]

            s = side_arr[g]
            if s == SIDE_BRIDE:
                bride_count[t] += 1
            elif s == SIDE_GROOM:
                groom_count[t] += 1

            diet_counts[t * 3 + diet_arr[g]] += 1

            f_idx = guest_family[g]
            fk = f_idx * n_t + t
            if family_table_counts[fk] == 0:
                family_occupied[f_idx] += 1
            family_table_counts[fk] += 1

            r_idx = guest_friend[g]
            if r_idx >= 0:
                rk = r_idx * n_t + t
                if friend_table_counts[rk] == 0:
                    friend_occupied[r_idx] += 1
                friend_table_counts[rk] += 1

            bt = baseline_table[g]
            if bt >= 0 and bt != t:
                moved_count += 1
                if is_locked[g]:
                    frozen_moved_count += 1

        for u, v in problem.feud_pairs:
            tu = self.assignment[u]
            if tu == self.assignment[v]:
                feud_pairs_at_table[tu] += 1

        self.guest_count: list[int] = guest_count
        self.wc_count: list[int] = wc_count
        self.seat_load: list[int] = seat_load
        self.guardian_count: list[int] = guardian_count
        self.minor_count: list[int] = minor_count
        self.feud_pairs_at_table: list[int] = feud_pairs_at_table
        self.elder_draughty_count: list[int] = elder_draughty_count
        self.elder_miss_count: list[int] = elder_miss_count
        self.elder_warmth_cost: list[float] = elder_warmth_cost
        self.bride_count: list[int] = bride_count
        self.groom_count: list[int] = groom_count
        self.diet_counts_flat: list[int] = diet_counts
        self.family_table_counts: list[int] = family_table_counts
        self.friend_table_counts: list[int] = friend_table_counts
        self.family_occupied: list[int] = family_occupied
        self.friend_occupied: list[int] = friend_occupied
        self.moved_count: int = moved_count
        self.frozen_moved_count: int = frozen_moved_count

        # Aggregate hard counters
        total_cap_excess = 0
        total_feud_pairs = 0
        total_elder_draughty = 0
        total_wc_inacc = 0
        total_wc_over = 0
        total_minor_no_guard = 0

        # Aggregate soft counters
        total_elder_miss = 0
        total_elder_cold = 0.0
        total_side_imb = 0
        total_diet_split = 0

        for t in range(n_t):
            ov = seat_load[t] - table_cap[t]
            if ov > 0:
                total_cap_excess += ov
            total_feud_pairs += feud_pairs_at_table[t]
            total_elder_draughty += elder_draughty_count[t]
            wcc = wc_count[t]
            if wcc > 0:
                if not table_accessible[t]:
                    total_wc_inacc += wcc
                if wcc > max_wc:
                    total_wc_over += wcc - max_wc
            if minor_count[t] > 0 and guardian_count[t] == 0:
                total_minor_no_guard += minor_count[t]

            total_elder_miss += elder_miss_count[t]
            total_elder_cold += elder_warmth_cost[t]
            b = bride_count[t]
            gr = groom_count[t]
            total_side_imb += b if b < gr else gr
            d_base = t * 3
            dd = _distinct_diets(
                diet_counts[d_base], diet_counts[d_base + 1], diet_counts[d_base + 2]
            )
            if dd > 1:
                total_diet_split += dd - 1

        total_family_split = 0
        for occ in family_occupied:
            if occ > 1:
                total_family_split += occ - 1

        total_friend_split = 0
        for occ in friend_occupied:
            if occ > 1:
                total_friend_split += occ - 1

        self.total_cap_excess: int = total_cap_excess
        self.total_feud_pairs: int = total_feud_pairs
        self.total_elder_draughty: int = total_elder_draughty
        self.total_wc_inacc: int = total_wc_inacc
        self.total_wc_over: int = total_wc_over
        self.total_minor_no_guard: int = total_minor_no_guard

        self.total_family_split: int = total_family_split
        self.total_elder_miss: int = total_elder_miss
        self.total_elder_cold: float = total_elder_cold
        self.total_side_imb: int = total_side_imb
        self.total_diet_split: int = total_diet_split
        self.total_friend_split: int = total_friend_split

        self.hard_cost: float = 0.0
        self.soft_cost: float = 0.0
        self.total_cost: float = 0.0
        self._sync_totals()

    @property
    def side_counts(self) -> list[tuple[int, int]]:
        """Per-table (bride_count, groom_count) pairs."""
        return list(zip(self.bride_count, self.groom_count))

    @property
    def diet_counts(self) -> list[tuple[int, int, int]]:
        """Per-table (veg, jain, non_veg) counts."""
        dc = self.diet_counts_flat
        return [(dc[t * 3], dc[t * 3 + 1], dc[t * 3 + 2]) for t in range(self.problem.n_tables)]

    def _sync_totals(self) -> None:
        h = self.problem.hard
        w = self.weights
        hc = (
            h.capacity * self.total_cap_excess
            + h.feud * self.total_feud_pairs
            + h.elder_draughty * self.total_elder_draughty
            + h.wheelchair_inaccessible * self.total_wc_inacc
            + h.wheelchair_over_limit * self.total_wc_over
            + h.minor_without_guardian * self.total_minor_no_guard
            + h.frozen_moved * self.frozen_moved_count
        )
        sc = (
            w.family_split * self.total_family_split
            + w.elder_warmth_miss * self.total_elder_miss
            + w.elder_cold_rank * self.total_elder_cold
            + w.side_imbalance * self.total_side_imb
            + w.diet_split * self.total_diet_split
            + w.friend_split * self.total_friend_split
            + w.move_penalty * self.moved_count
        )
        self.hard_cost = hc
        self.soft_cost = sc
        self.total_cost = hc + sc

    def delta_move_guest(self, g: int, t_new: int) -> float:
        """Compute exact O(1) total cost delta of moving guest g to table t_new."""
        t_old = self.assignment[g]
        if t_old == t_new:
            return 0.0

        p = self.problem
        h = p.hard
        w = self.weights
        n_t = p.n_tables

        d_hard = 0.0
        d_soft = 0.0

        # Seat load & capacity & wheelchair
        if p.is_wheelchair[g]:
            load_delta = 1 + p.wc_extra_seats
            max_wc = p.max_wc_per_table

            old_wc = self.wc_count[t_old]
            new_wc = self.wc_count[t_new]
            d_inacc = 0
            if not p.table_accessible[t_old]:
                d_inacc -= 1
            if not p.table_accessible[t_new]:
                d_inacc += 1
            if d_inacc:
                d_hard += h.wheelchair_inaccessible * d_inacc

            d_over = 0
            if old_wc > max_wc:
                d_over -= 1
            if new_wc >= max_wc:
                d_over += 1
            if d_over:
                d_hard += h.wheelchair_over_limit * d_over
        else:
            load_delta = 1

        cap_old = p.table_cap[t_old]
        old_load = self.seat_load[t_old]
        ov_old_before = old_load - cap_old
        if ov_old_before < 0:
            ov_old_before = 0
        ov_old_after = old_load - load_delta - cap_old
        if ov_old_after < 0:
            ov_old_after = 0

        cap_new = p.table_cap[t_new]
        new_load = self.seat_load[t_new]
        ov_new_before = new_load - cap_new
        if ov_new_before < 0:
            ov_new_before = 0
        ov_new_after = new_load + load_delta - cap_new
        if ov_new_after < 0:
            ov_new_after = 0

        d_cap = (ov_old_after - ov_old_before) + (ov_new_after - ov_new_before)
        if d_cap:
            d_hard += h.capacity * d_cap

        # Minor / guardian
        is_min = p.is_minor[g]
        is_grd = p.is_guardian[g]
        if is_min or is_grd:
            om = self.minor_count[t_old]
            og = self.guardian_count[t_old]
            nm = self.minor_count[t_new]
            ng = self.guardian_count[t_new]
            before_mg = (om if (om > 0 and og == 0) else 0) + (
                nm if (nm > 0 and ng == 0) else 0
            )
            if is_min:
                om2, og2 = om - 1, og
                nm2, ng2 = nm + 1, ng
            else:
                om2, og2 = om, og - 1
                nm2, ng2 = nm, ng + 1
            after_mg = (om2 if (om2 > 0 and og2 == 0) else 0) + (
                nm2 if (nm2 > 0 and ng2 == 0) else 0
            )
            d_mg = after_mg - before_mg
            if d_mg:
                d_hard += h.minor_without_guardian * d_mg

        # Feud pairs
        f_adj = p.feud_adj[g]
        if f_adj:
            assignment = self.assignment
            d_feud = 0
            for opp in f_adj:
                ot = assignment[opp]
                if ot == t_old:
                    d_feud -= 1
                elif ot == t_new:
                    d_feud += 1
            if d_feud:
                d_hard += h.feud * d_feud

        # Elder draughty / warmth
        if p.is_elder[g]:
            d_dr = (1 if p.table_is_draughty[t_new] else 0) - (
                1 if p.table_is_draughty[t_old] else 0
            )
            if d_dr:
                d_hard += h.elder_draughty * d_dr
            d_miss = (1 if p.table_is_not_warm[t_new] else 0) - (
                1 if p.table_is_not_warm[t_old] else 0
            )
            if d_miss:
                d_soft += w.elder_warmth_miss * d_miss
            d_cold = p.elder_norm_prio[g] * (
                p.table_cold_gap[t_new] - p.table_cold_gap[t_old]
            )
            if d_cold != 0.0:
                d_soft += w.elder_cold_rank * d_cold

        # Side imbalance
        s = p.side[g]
        if s == SIDE_BRIDE:
            ob, ogr = self.bride_count[t_old], self.groom_count[t_old]
            nb, ngr = self.bride_count[t_new], self.groom_count[t_new]
            before_si = (ob if ob < ogr else ogr) + (nb if nb < ngr else ngr)
            ob2 = ob - 1
            nb2 = nb + 1
            after_si = (ob2 if ob2 < ogr else ogr) + (nb2 if nb2 < ngr else ngr)
            d_si = after_si - before_si
            if d_si:
                d_soft += w.side_imbalance * d_si
        elif s == SIDE_GROOM:
            ob, ogr = self.bride_count[t_old], self.groom_count[t_old]
            nb, ngr = self.bride_count[t_new], self.groom_count[t_new]
            before_si = (ob if ob < ogr else ogr) + (nb if nb < ngr else ngr)
            ogr2 = ogr - 1
            ngr2 = ngr + 1
            after_si = (ob if ob < ogr2 else ogr2) + (nb if nb < ngr2 else ngr2)
            d_si = after_si - before_si
            if d_si:
                d_soft += w.side_imbalance * d_si

        # Diet split
        d_idx = p.diet[g]
        dc = self.diet_counts_flat
        old_d = dc[t_old * 3 + d_idx]
        new_d = dc[t_new * 3 + d_idx]
        d_diet = 0
        if old_d == 1:
            # Losing this diet at t_old: if t_old still had >= 2 diets, split drops by 1.
            ob_base = t_old * 3
            if _distinct_diets(dc[ob_base], dc[ob_base + 1], dc[ob_base + 2]) > 1:
                d_diet -= 1
        if new_d == 0:
            # Adding this diet at t_new: if t_new already had >= 1 diet, split rises by 1.
            nb_base = t_new * 3
            if _distinct_diets(dc[nb_base], dc[nb_base + 1], dc[nb_base + 2]) >= 1:
                d_diet += 1
        if d_diet:
            d_soft += w.diet_split * d_diet

        # Family split
        f_idx = p.guest_family[g]
        f_base = f_idx * n_t
        ftc = self.family_table_counts
        d_fam = 0
        if ftc[f_base + t_old] == 1:
            d_fam -= 1
        if ftc[f_base + t_new] == 0:
            d_fam += 1
        if d_fam:
            d_soft += w.family_split * d_fam

        # Friend group split
        r_idx = p.guest_friend[g]
        if r_idx >= 0:
            r_base = r_idx * n_t
            rtc = self.friend_table_counts
            d_fr = 0
            if rtc[r_base + t_old] == 1:
                d_fr -= 1
            if rtc[r_base + t_new] == 0:
                d_fr += 1
            if d_fr:
                d_soft += w.friend_split * d_fr

        # Move penalty & frozen moved
        bt = p.baseline_table[g]
        if bt >= 0:
            d_mv = 0
            if t_old == bt:
                d_mv = 1
            elif t_new == bt:
                d_mv = -1
            if d_mv:
                d_soft += w.move_penalty * d_mv
                if p.is_locked[g]:
                    d_hard += h.frozen_moved * d_mv

        return d_hard + d_soft

    def apply_move_guest(self, g: int, t_new: int) -> float:
        """Apply moving guest g to table t_new in O(1) and return total cost delta."""
        t_old = self.assignment[g]
        if t_old == t_new:
            return 0.0

        prev_total = self.total_cost
        p = self.problem
        h = p.hard
        w = self.weights
        n_t = p.n_tables

        self.assignment[g] = t_new

        d_hard = 0.0
        d_soft = 0.0

        # Guest count & wheelchair & seat load
        self.guest_count[t_old] -= 1
        self.guest_count[t_new] += 1

        if p.is_wheelchair[g]:
            load_delta = 1 + p.wc_extra_seats
            max_wc = p.max_wc_per_table
            old_wc_before = self.wc_count[t_old]
            new_wc_before = self.wc_count[t_new]
            self.wc_count[t_old] = old_wc_before - 1
            self.wc_count[t_new] = new_wc_before + 1

            d_inacc = 0
            if not p.table_accessible[t_old]:
                d_inacc -= 1
            if not p.table_accessible[t_new]:
                d_inacc += 1
            if d_inacc:
                self.total_wc_inacc += d_inacc
                d_hard += h.wheelchair_inaccessible * d_inacc

            d_over = 0
            if old_wc_before > max_wc:
                d_over -= 1
            if new_wc_before >= max_wc:
                d_over += 1
            if d_over:
                self.total_wc_over += d_over
                d_hard += h.wheelchair_over_limit * d_over
        else:
            load_delta = 1

        cap_old = p.table_cap[t_old]
        old_load_before = self.seat_load[t_old]
        old_load_after = old_load_before - load_delta
        self.seat_load[t_old] = old_load_after
        ov_old_before = old_load_before - cap_old
        if ov_old_before < 0:
            ov_old_before = 0
        ov_old_after = old_load_after - cap_old
        if ov_old_after < 0:
            ov_old_after = 0

        cap_new = p.table_cap[t_new]
        new_load_before = self.seat_load[t_new]
        new_load_after = new_load_before + load_delta
        self.seat_load[t_new] = new_load_after
        ov_new_before = new_load_before - cap_new
        if ov_new_before < 0:
            ov_new_before = 0
        ov_new_after = new_load_after - cap_new
        if ov_new_after < 0:
            ov_new_after = 0

        d_cap = (ov_old_after - ov_old_before) + (ov_new_after - ov_new_before)
        if d_cap:
            self.total_cap_excess += d_cap
            d_hard += h.capacity * d_cap

        # Minor / guardian
        is_min = p.is_minor[g]
        is_grd = p.is_guardian[g]
        if is_min or is_grd:
            om = self.minor_count[t_old]
            og = self.guardian_count[t_old]
            nm = self.minor_count[t_new]
            ng = self.guardian_count[t_new]
            before_mg = (om if (om > 0 and og == 0) else 0) + (
                nm if (nm > 0 and ng == 0) else 0
            )
            if is_min:
                om -= 1
                nm += 1
                self.minor_count[t_old] = om
                self.minor_count[t_new] = nm
            else:
                og -= 1
                ng += 1
                self.guardian_count[t_old] = og
                self.guardian_count[t_new] = ng
            after_mg = (om if (om > 0 and og == 0) else 0) + (
                nm if (nm > 0 and ng == 0) else 0
            )
            d_mg = after_mg - before_mg
            if d_mg:
                self.total_minor_no_guard += d_mg
                d_hard += h.minor_without_guardian * d_mg

        # Feud pairs
        f_adj = p.feud_adj[g]
        if f_adj:
            assignment = self.assignment
            old_f = 0
            new_f = 0
            for opp in f_adj:
                ot = assignment[opp]
                if ot == t_old:
                    old_f += 1
                elif ot == t_new:
                    new_f += 1
            if old_f:
                self.feud_pairs_at_table[t_old] -= old_f
            if new_f:
                self.feud_pairs_at_table[t_new] += new_f
            d_feud = new_f - old_f
            if d_feud:
                self.total_feud_pairs += d_feud
                d_hard += h.feud * d_feud

        # Elder draughty / warmth
        if p.is_elder[g]:
            old_dr = 1 if p.table_is_draughty[t_old] else 0
            new_dr = 1 if p.table_is_draughty[t_new] else 0
            if old_dr:
                self.elder_draughty_count[t_old] -= 1
            if new_dr:
                self.elder_draughty_count[t_new] += 1
            d_dr = new_dr - old_dr
            if d_dr:
                self.total_elder_draughty += d_dr
                d_hard += h.elder_draughty * d_dr

            old_nw = 1 if p.table_is_not_warm[t_old] else 0
            new_nw = 1 if p.table_is_not_warm[t_new] else 0
            if old_nw:
                self.elder_miss_count[t_old] -= 1
            if new_nw:
                self.elder_miss_count[t_new] += 1
            d_miss = new_nw - old_nw
            if d_miss:
                self.total_elder_miss += d_miss
                d_soft += w.elder_warmth_miss * d_miss

            np = p.elder_norm_prio[g]
            c_old = np * p.table_cold_gap[t_old]
            c_new = np * p.table_cold_gap[t_new]
            self.elder_warmth_cost[t_old] -= c_old
            self.elder_warmth_cost[t_new] += c_new
            d_cold = c_new - c_old
            self.total_elder_cold += d_cold
            d_soft += w.elder_cold_rank * d_cold

        # Side imbalance
        s = p.side[g]
        if s == SIDE_BRIDE:
            ob, ogr = self.bride_count[t_old], self.groom_count[t_old]
            nb, ngr = self.bride_count[t_new], self.groom_count[t_new]
            before_si = (ob if ob < ogr else ogr) + (nb if nb < ngr else ngr)
            ob -= 1
            nb += 1
            self.bride_count[t_old] = ob
            self.bride_count[t_new] = nb
            after_si = (ob if ob < ogr else ogr) + (nb if nb < ngr else ngr)
            d_si = after_si - before_si
            if d_si:
                self.total_side_imb += d_si
                d_soft += w.side_imbalance * d_si
        elif s == SIDE_GROOM:
            ob, ogr = self.bride_count[t_old], self.groom_count[t_old]
            nb, ngr = self.bride_count[t_new], self.groom_count[t_new]
            before_si = (ob if ob < ogr else ogr) + (nb if nb < ngr else ngr)
            ogr -= 1
            ngr += 1
            self.groom_count[t_old] = ogr
            self.groom_count[t_new] = ngr
            after_si = (ob if ob < ogr else ogr) + (nb if nb < ngr else ngr)
            d_si = after_si - before_si
            if d_si:
                self.total_side_imb += d_si
                d_soft += w.side_imbalance * d_si

        # Diet split
        d_idx = p.diet[g]
        dc = self.diet_counts_flat
        ok = t_old * 3 + d_idx
        nk = t_new * 3 + d_idx
        d_diet = 0
        if dc[ok] == 1:
            ob_base = t_old * 3
            if _distinct_diets(dc[ob_base], dc[ob_base + 1], dc[ob_base + 2]) > 1:
                d_diet -= 1
        dc[ok] -= 1
        if dc[nk] == 0:
            nb_base = t_new * 3
            if _distinct_diets(dc[nb_base], dc[nb_base + 1], dc[nb_base + 2]) >= 1:
                d_diet += 1
        dc[nk] += 1
        if d_diet:
            self.total_diet_split += d_diet
            d_soft += w.diet_split * d_diet

        # Family split
        f_idx = p.guest_family[g]
        f_base = f_idx * n_t
        ftc = self.family_table_counts
        fk_old = f_base + t_old
        fk_new = f_base + t_new
        d_fam = 0
        if ftc[fk_old] == 1:
            d_fam -= 1
        ftc[fk_old] -= 1
        if ftc[fk_new] == 0:
            d_fam += 1
        ftc[fk_new] += 1
        if d_fam:
            self.family_occupied[f_idx] += d_fam
            self.total_family_split += d_fam
            d_soft += w.family_split * d_fam

        # Friend group split
        r_idx = p.guest_friend[g]
        if r_idx >= 0:
            r_base = r_idx * n_t
            rtc = self.friend_table_counts
            rk_old = r_base + t_old
            rk_new = r_base + t_new
            d_fr = 0
            if rtc[rk_old] == 1:
                d_fr -= 1
            rtc[rk_old] -= 1
            if rtc[rk_new] == 0:
                d_fr += 1
            rtc[rk_new] += 1
            if d_fr:
                self.friend_occupied[r_idx] += d_fr
                self.total_friend_split += d_fr
                d_soft += w.friend_split * d_fr

        # Move penalty & frozen moved
        bt = p.baseline_table[g]
        if bt >= 0:
            d_mv = 0
            if t_old == bt:
                d_mv = 1
            elif t_new == bt:
                d_mv = -1
            if d_mv:
                self.moved_count += d_mv
                d_soft += w.move_penalty * d_mv
                if p.is_locked[g]:
                    self.frozen_moved_count += d_mv
                    d_hard += h.frozen_moved * d_mv

        self.hard_cost += d_hard
        self.soft_cost += d_soft
        self.total_cost = self.hard_cost + self.soft_cost
        return self.total_cost - prev_total

    def delta_swap_guests(self, g1: int, g2: int) -> float:
        """Compute exact total cost delta of swapping guests g1 and g2 without mutating state."""
        t1 = self.assignment[g1]
        t2 = self.assignment[g2]
        if g1 == g2 or t1 == t2:
            return 0.0

        saved_hard = self.hard_cost
        saved_soft = self.soft_cost
        saved_total = self.total_cost
        saved_elder_cold = self.total_elder_cold
        saved_ew_t1 = self.elder_warmth_cost[t1]
        saved_ew_t2 = self.elder_warmth_cost[t2]

        d1 = self.apply_move_guest(g1, t2)
        d2 = self.delta_move_guest(g2, t1)
        self.apply_move_guest(g1, t1)

        # Restore exact float accumulators so rejected probes leave zero drift.
        self.hard_cost = saved_hard
        self.soft_cost = saved_soft
        self.total_cost = saved_total
        self.total_elder_cold = saved_elder_cold
        self.elder_warmth_cost[t1] = saved_ew_t1
        self.elder_warmth_cost[t2] = saved_ew_t2
        return d1 + d2

    def apply_swap_guests(self, g1: int, g2: int) -> float:
        """Swap tables of guests g1 and g2 and return total cost delta."""
        t1 = self.assignment[g1]
        t2 = self.assignment[g2]
        if g1 == g2 or t1 == t2:
            return 0.0
        prev_total = self.total_cost
        self.apply_move_guest(g1, t2)
        self.apply_move_guest(g2, t1)
        return self.total_cost - prev_total

    def delta_move_family(self, fam_idx: int, t_new: int) -> float:
        """Compute exact total cost delta of moving an entire family to t_new.

        Returns 0.0 if any family member is frozen (anchored) or already at t_new.
        """
        p = self.problem
        if p.family_has_frozen[fam_idx]:
            return 0.0
        members = p.family_members[fam_idx]
        assignment = self.assignment
        moved: list[tuple[int, int]] = []
        for g in members:
            tg = assignment[g]
            if tg != t_new:
                moved.append((g, tg))
        if not moved:
            return 0.0

        saved_hard = self.hard_cost
        saved_soft = self.soft_cost
        saved_total = self.total_cost
        saved_elder_cold = self.total_elder_cold
        saved_ew: dict[int, float] = {t_new: self.elder_warmth_cost[t_new]}
        for _, tg in moved:
            if tg not in saved_ew:
                saved_ew[tg] = self.elder_warmth_cost[tg]

        for g, _ in moved:
            self.apply_move_guest(g, t_new)
        delta = self.total_cost - saved_total

        for g, tg in reversed(moved):
            self.apply_move_guest(g, tg)

        self.hard_cost = saved_hard
        self.soft_cost = saved_soft
        self.total_cost = saved_total
        self.total_elder_cold = saved_elder_cold
        for t, val in saved_ew.items():
            self.elder_warmth_cost[t] = val
        return delta

    def apply_move_family(self, fam_idx: int, t_new: int) -> float:
        """Move an entire family atomically to t_new; blocked if any member is frozen."""
        p = self.problem
        if p.family_has_frozen[fam_idx]:
            return 0.0
        prev_total = self.total_cost
        assignment = self.assignment
        for g in p.family_members[fam_idx]:
            if assignment[g] != t_new:
                self.apply_move_guest(g, t_new)
        return self.total_cost - prev_total

    def resync_floats(self) -> None:
        """Recompute float accumulators from per-table counts to remove rounding drift."""
        p = self.problem
        n_t = p.n_tables
        ew = [0.0] * n_t
        for g in p.elder_indices:
            t = self.assignment[g]
            ew[t] += p.elder_norm_prio[g] * p.table_cold_gap[t]
        self.elder_warmth_cost = ew
        self.total_elder_cold = sum(ew)
        self._sync_totals()

    def cost_breakdown(self) -> CostBreakdown:
        """Return decomposed objective breakdown matching evaluate_full."""
        w = self.weights
        fam_c = w.family_split * self.total_family_split
        ew_c = w.elder_warmth_miss * self.total_elder_miss + w.elder_cold_rank * self.total_elder_cold
        side_c = w.side_imbalance * self.total_side_imb
        diet_c = w.diet_split * self.total_diet_split
        friend_c = w.friend_split * self.total_friend_split
        move_c = w.move_penalty * self.moved_count
        soft_c = fam_c + ew_c + side_c + diet_c + friend_c + move_c
        hard_c = self.hard_cost
        return CostBreakdown(
            hard_cost=hard_c,
            soft_cost=soft_c,
            total_cost=hard_c + soft_c,
            family_split=fam_c,
            elder_warmth=ew_c,
            side_imbalance=side_c,
            diet_split=diet_c,
            friend_split=friend_c,
            move_penalty=move_c,
        )

    def hard_violations_count(self) -> int:
        """Return exact total hard violation unit count."""
        return (
            self.total_cap_excess
            + self.total_feud_pairs
            + self.total_elder_draughty
            + self.total_wc_inacc
            + self.total_wc_over
            + self.total_minor_no_guard
            + self.frozen_moved_count
        )

    def collect_violations(self) -> list[Violation]:
        """Collect structured Violation records for the current state."""
        return _collect_violations_from_assignment(self.problem, self.assignment)


def _collect_violations_from_assignment(
    problem: ProblemIndex, table_indices: list[int]
) -> list[Violation]:
    n_t = problem.n_tables
    n_g = problem.n_guests
    guests = problem.guests
    tables = problem.tables
    wc_extra = problem.wc_extra_seats
    max_wc = problem.max_wc_per_table

    at_table: list[list[int]] = [[] for _ in range(n_t)]
    for g in range(n_g):
        at_table[table_indices[g]].append(g)

    violations: list[Violation] = []

    for t in range(n_t):
        members = at_table[t]
        if not members:
            continue
        tid = tables[t].id
        wc_guests = [g for g in members if problem.is_wheelchair[g]]
        load = len(members) + len(wc_guests) * wc_extra
        cap = problem.table_cap[t]
        if load > cap:
            overflow = load - cap
            violations.append(
                Violation(
                    kind="capacity",
                    table_id=tid,
                    guest_ids=[guests[g].id for g in members],
                    message=f"Table {tid} load {load}/{cap} exceeds capacity by {overflow} seat-equivalents",
                )
            )

        if wc_guests and not problem.table_accessible[t]:
            for g in wc_guests:
                violations.append(
                    Violation(
                        kind="wheelchair_inaccessible",
                        table_id=tid,
                        guest_ids=[guests[g].id],
                        message=f"{guests[g].name} requires an accessible table but is at {tid}",
                    )
                )

        if len(wc_guests) > max_wc:
            violations.append(
                Violation(
                    kind="wheelchair_over_limit",
                    table_id=tid,
                    guest_ids=[guests[g].id for g in wc_guests],
                    message=f"Table {tid} has {len(wc_guests)} wheelchair users (max {max_wc})",
                )
            )

        if problem.table_is_draughty[t]:
            for g in members:
                if problem.is_elder[g]:
                    violations.append(
                        Violation(
                            kind="elder_draughty",
                            table_id=tid,
                            guest_ids=[guests[g].id],
                            message=f"Elder {guests[g].name} (age {guests[g].age}) is seated at draughty table {tid}",
                        )
                    )

        minors = [g for g in members if problem.is_minor[g]]
        if minors and not any(problem.is_guardian[g] for g in members):
            violations.append(
                Violation(
                    kind="minor_without_guardian",
                    table_id=tid,
                    guest_ids=[guests[g].id for g in minors],
                    message=f"{len(minors)} minor(s) at {tid} without an adult guardian",
                )
            )

    for u, v in problem.feud_pairs:
        tu = table_indices[u]
        if tu == table_indices[v]:
            tid = tables[tu].id
            violations.append(
                Violation(
                    kind="feud",
                    table_id=tid,
                    guest_ids=[guests[u].id, guests[v].id],
                    message=f"Feuding guests {guests[u].name} and {guests[v].name} are both at {tid}",
                )
            )

    for g in range(n_g):
        bt = problem.baseline_table[g]
        if problem.is_locked[g] and bt >= 0 and table_indices[g] != bt:
            from_tid = tables[bt].id
            to_tid = tables[table_indices[g]].id
            violations.append(
                Violation(
                    kind="frozen_moved",
                    table_id=to_tid,
                    guest_ids=[guests[g].id],
                    message=f"Frozen guest {guests[g].name} moved from {from_tid} to {to_tid}",
                )
            )

    return violations


def evaluate_full(
    problem: ProblemIndex,
    table_indices: list[int],
    weights: SoftWeights,
) -> tuple[CostBreakdown, int, list[Violation]]:
    """Independent from-scratch oracle evaluator for testing incremental deltas."""
    n_g = problem.n_guests
    n_t = problem.n_tables
    if len(table_indices) != n_g:
        raise ValueError(
            f"Expected {n_g} table indices, got {len(table_indices)}"
        )

    wc_extra = problem.wc_extra_seats
    max_wc = problem.max_wc_per_table
    h = problem.hard

    at_table: list[list[int]] = [[] for _ in range(n_t)]
    for g, t in enumerate(table_indices):
        if t < 0 or t >= n_t:
            raise ValueError(f"Guest index {g} assigned to invalid table index {t}")
        at_table[t].append(g)

    cap_excess = 0
    wc_inacc = 0
    wc_over = 0
    elder_draughty = 0
    elder_miss = 0
    elder_cold = 0.0
    minor_no_guard = 0
    side_imb = 0
    diet_split = 0

    for t in range(n_t):
        members = at_table[t]
        wc_c = sum(1 for g in members if problem.is_wheelchair[g])
        load = len(members) + wc_c * wc_extra
        if load > problem.table_cap[t]:
            cap_excess += load - problem.table_cap[t]
        if wc_c > 0 and not problem.table_accessible[t]:
            wc_inacc += wc_c
        if wc_c > max_wc:
            wc_over += wc_c - max_wc

        min_c = sum(1 for g in members if problem.is_minor[g])
        grd_c = sum(1 for g in members if problem.is_guardian[g])
        if min_c > 0 and grd_c == 0:
            minor_no_guard += min_c

        for g in members:
            if problem.is_elder[g]:
                if problem.table_is_draughty[t]:
                    elder_draughty += 1
                if problem.table_is_not_warm[t]:
                    elder_miss += 1
                elder_cold += problem.elder_norm_prio[g] * problem.table_cold_gap[t]

        bride_c = sum(1 for g in members if problem.side[g] == SIDE_BRIDE)
        groom_c = sum(1 for g in members if problem.side[g] == SIDE_GROOM)
        side_imb += min(bride_c, groom_c)

        diets_present = {problem.diet[g] for g in members}
        if len(diets_present) > 1:
            diet_split += len(diets_present) - 1

    feud_pairs_violated = sum(
        1 for u, v in problem.feud_pairs if table_indices[u] == table_indices[v]
    )

    fam_split = 0
    for members in problem.family_members:
        tables_used = {table_indices[g] for g in members}
        if len(tables_used) > 1:
            fam_split += len(tables_used) - 1

    friend_split = 0
    for members in problem.friend_members:
        tables_used = {table_indices[g] for g in members}
        if len(tables_used) > 1:
            friend_split += len(tables_used) - 1

    moved_count = 0
    frozen_moved = 0
    for g in range(n_g):
        bt = problem.baseline_table[g]
        if bt >= 0 and table_indices[g] != bt:
            moved_count += 1
            if problem.is_locked[g]:
                frozen_moved += 1

    hard_count = (
        cap_excess
        + feud_pairs_violated
        + elder_draughty
        + wc_inacc
        + wc_over
        + minor_no_guard
        + frozen_moved
    )
    hard_cost = (
        h.capacity * cap_excess
        + h.feud * feud_pairs_violated
        + h.elder_draughty * elder_draughty
        + h.wheelchair_inaccessible * wc_inacc
        + h.wheelchair_over_limit * wc_over
        + h.minor_without_guardian * minor_no_guard
        + h.frozen_moved * frozen_moved
    )

    fam_c = weights.family_split * fam_split
    ew_c = weights.elder_warmth_miss * elder_miss + weights.elder_cold_rank * elder_cold
    side_c = weights.side_imbalance * side_imb
    diet_c = weights.diet_split * diet_split
    friend_c = weights.friend_split * friend_split
    move_c = weights.move_penalty * moved_count
    soft_cost = fam_c + ew_c + side_c + diet_c + friend_c + move_c

    breakdown = CostBreakdown(
        hard_cost=hard_cost,
        soft_cost=soft_cost,
        total_cost=hard_cost + soft_cost,
        family_split=fam_c,
        elder_warmth=ew_c,
        side_imbalance=side_c,
        diet_split=diet_c,
        friend_split=friend_c,
        move_penalty=move_c,
    )
    violations = _collect_violations_from_assignment(problem, table_indices)
    return breakdown, hard_count, violations
