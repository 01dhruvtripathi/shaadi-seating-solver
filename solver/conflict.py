"""Deterministic arithmetic conflict audit and ranked fix proposals (no LLM).

Pure Python stdlib only. Compatible with Python 3.10-3.12.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Iterable

from solver.config import DEFAULT_CONFIG, SolverConfig
from solver.models import (
    ConflictFix,
    ConflictItem,
    ConflictReport,
    Fixture,
    Guest,
    Table,
    Venue,
    Violation,
)


def _fixture_weight(fixture: Fixture, config: SolverConfig) -> float:
    if fixture.weight is not None:
        return fixture.weight
    if fixture.type == "heater":
        return config.warmth.heater_weight
    if fixture.type == "door":
        return config.warmth.door_weight
    return config.warmth.window_weight


def _compute_tables_warmth(
    tables: list[Table],
    venue: Venue,
    config: SolverConfig,
) -> list[Table]:
    """Use solver.warmth if available; otherwise exact matching formula fallback."""
    try:
        from solver.warmth import compute_table_warmth  # type: ignore

        return compute_table_warmth(tables, venue, config)
    except ImportError:
        enabled = [f for f in venue.fixtures if f.enabled]
        out: list[Table] = []
        for t in tables:
            score = 0.0
            for f in enabled:
                w = _fixture_weight(f, config)
                dx = t.x - f.x
                dy = t.y - f.y
                contrib = w / (1.0 + dx * dx + dy * dy)
                if f.type == "heater":
                    score += contrib
                else:
                    score -= contrib
            if score >= config.warmth.warm_threshold:
                zone = "warm"
            elif score <= config.warmth.draughty_threshold:
                zone = "draughty"
            else:
                zone = "neutral"
            out.append(
                Table(
                    id=t.id,
                    x=t.x,
                    y=t.y,
                    capacity=t.capacity,
                    accessible=t.accessible,
                    near_aisle=t.near_aisle,
                    warmth=score,
                    zone=zone,
                    label=t.label,
                )
            )
        return out


def _is_elder(guest: Guest, config: SolverConfig) -> bool:
    return guest.is_elder or guest.age >= config.elder_age_threshold


def _is_minor(guest: Guest, config: SolverConfig) -> bool:
    return guest.is_minor or guest.age < config.minor_age_threshold


def _is_guardian(guest: Guest, config: SolverConfig) -> bool:
    return guest.can_be_guardian and not _is_minor(guest, config)


def _feud_graph(guests: list[Guest]) -> tuple[dict[str, set[str]], list[tuple[str, str]], list[str]]:
    known = {g.id for g in guests}
    adj: dict[str, set[str]] = defaultdict(set)
    self_feuds: list[str] = []
    edges: set[tuple[str, str]] = set()
    for g in guests:
        for fid in g.feud_ids:
            if fid == g.id:
                self_feuds.append(g.id)
                continue
            if fid not in known:
                continue
            adj[g.id].add(fid)
            adj[fid].add(g.id)
            edge = (g.id, fid) if g.id < fid else (fid, g.id)
            edges.add(edge)
    return adj, sorted(edges), sorted(set(self_feuds))


def _max_clique_nodes(adj: dict[str, set[str]]) -> list[str]:
    """Exact Bron-Kerbosch clique search on the sparse feud subgraph."""
    best: list[str] = []

    def bron_kerbosch(r: list[str], p: set[str], x: set[str]) -> None:
        nonlocal best
        if not p and not x:
            if len(r) > len(best):
                best = sorted(r)
            return
        if len(r) + len(p) <= len(best):
            return
        pivot = max(p | x, key=lambda v: len(adj.get(v, ())))
        candidates = list(p - adj.get(pivot, set()))
        for v in candidates:
            nv = adj.get(v, set())
            bron_kerbosch(r + [v], p & nv, x & nv)
            p.remove(v)
            x.add(v)

    nodes = set(adj.keys())
    if nodes:
        bron_kerbosch([], nodes, set())
    return best


def _wc_slots_for_table(table: Table, config: SolverConfig) -> int:
    return min(
        config.max_wheelchairs_per_table,
        table.capacity // (1 + config.wheelchair_extra_seats),
    )


def _simulate_with_fixtures(
    tables: list[Table],
    venue: Venue,
    fixtures: list[Fixture],
    config: SolverConfig,
) -> tuple[list[Table], int, int]:
    sim_venue = Venue(
        width_m=venue.width_m,
        height_m=venue.height_m,
        aisle_x_min=venue.aisle_x_min,
        aisle_x_max=venue.aisle_x_max,
        fixtures=fixtures,
        name=venue.name,
    )
    sim_tables = _compute_tables_warmth(tables, sim_venue, config)
    non_draughty_seats = sum(t.capacity for t in sim_tables if t.zone != "draughty")
    warm_seats = sum(t.capacity for t in sim_tables if t.zone == "warm")
    return sim_tables, non_draughty_seats, warm_seats


def _fixture_copy(f: Fixture, enabled: bool | None = None) -> Fixture:
    return Fixture(
        id=f.id,
        type=f.type,
        x=f.x,
        y=f.y,
        weight=f.weight,
        enabled=f.enabled if enabled is None else enabled,
        label=f.label,
    )


def _fmt_names(items: list[str], limit: int = 3) -> str:
    if len(items) <= limit:
        return ", ".join(items)
    return ", ".join(items[:limit]) + f" (+{len(items) - limit} more)"


def explain_conflicts(
    guests: list[Guest],
    tables: list[Table],
    venue: Venue,
    violations: list[Violation] | None = None,
    config: SolverConfig = DEFAULT_CONFIG,
    frozen_ids: Iterable[str] | None = None,
    current_assignment: dict[str, str] | None = None,
) -> ConflictReport:
    """Deterministically audit feasibility constraints and propose ranked fixes."""
    eff_tables = _compute_tables_warmth(tables, venue, config)
    table_by_id = {t.id: t for t in eff_tables}
    guest_by_id = {g.id: g for g in guests}

    extra = config.wheelchair_extra_seats
    wc_guests = [g for g in guests if g.wheelchair]
    wc_count = len(wc_guests)
    elders = [g for g in guests if _is_elder(g, config)]
    elder_count = len(elders)
    wc_elders = [g for g in elders if g.wheelchair]
    minors = [g for g in guests if _is_minor(g, config)]
    guardians = [g for g in guests if _is_guardian(g, config)]

    frozen_set: set[str] = {g.id for g in guests if g.frozen}
    if frozen_ids is not None:
        frozen_set.update(fid for fid in frozen_ids if fid in guest_by_id)

    total_capacity = sum(t.capacity for t in eff_tables)
    required_seats = len(guests) + wc_count * extra
    max_table_cap = max((t.capacity for t in eff_tables), default=0)

    warm_tables = [t for t in eff_tables if t.zone == "warm"]
    draughty_tables = [t for t in eff_tables if t.zone == "draughty"]
    non_draughty_tables = [t for t in eff_tables if t.zone != "draughty"]
    accessible_tables = [t for t in eff_tables if t.accessible]

    warm_seats = sum(t.capacity for t in warm_tables)
    non_draughty_seats = sum(t.capacity for t in non_draughty_tables)
    wc_slot_capacity = sum(_wc_slots_for_table(t, config) for t in accessible_tables)
    acc_non_draughty_wc_slots = sum(
        _wc_slots_for_table(t, config) for t in accessible_tables if t.zone != "draughty"
    )

    disabled_heaters = [f for f in venue.fixtures if f.type == "heater" and not f.enabled]
    enabled_heaters = [f for f in venue.fixtures if f.type == "heater" and f.enabled]
    enabled_doors = [f for f in venue.fixtures if f.type == "door" and f.enabled]
    enabled_windows = [f for f in venue.fixtures if f.type == "window" and f.enabled]

    hard_conflicts: list[ConflictItem] = []
    advisory_conflicts: list[ConflictItem] = []

    # (a) Total seat-equivalents vs capacity
    cap_deficit = max(0, required_seats - total_capacity)
    if cap_deficit > 0:
        hard_conflicts.append(
            ConflictItem(
                kind="capacity",
                message=(
                    f"{required_seats} seat-equivalents needed "
                    f"({len(guests)} guests + {wc_count} wheelchair extra seat(s)), "
                    f"only {total_capacity} seats available across {len(eff_tables)} table(s)."
                ),
                required=required_seats,
                available=total_capacity,
                deficit=cap_deficit,
            )
        )

    # (b) Wheelchair guests vs accessible table wheelchair slot capacity
    wc_deficit = max(0, wc_count - wc_slot_capacity)
    if wc_deficit > 0:
        hard_conflicts.append(
            ConflictItem(
                kind="wheelchair_slots",
                message=(
                    f"{wc_count} wheelchair guest(s) need accessible spots "
                    f"(max {config.max_wheelchairs_per_table}/table), "
                    f"only {wc_slot_capacity} spot(s) available across "
                    f"{len(accessible_tables)} accessible table(s)."
                ),
                required=wc_count,
                available=wc_slot_capacity,
                deficit=wc_deficit,
            )
        )

    # (c) Elders vs non-draughty seat capacity
    elder_deficit = max(0, elder_count - non_draughty_seats)
    elder_seat_equiv = elder_count + len(wc_elders) * extra
    sim_all_nd = non_draughty_seats
    sim_all_warm = warm_seats
    if disabled_heaters:
        all_on_fixtures = [
            _fixture_copy(f, enabled=True) if f.type == "heater" else _fixture_copy(f)
            for f in venue.fixtures
        ]
        _, sim_all_nd, sim_all_warm = _simulate_with_fixtures(
            tables, venue, all_on_fixtures, config
        )

    if elder_deficit > 0:
        if disabled_heaters:
            h_names = ", ".join(f.id for f in disabled_heaters)
            gain_nd = sim_all_nd - non_draughty_seats
            if sim_all_nd >= elder_count:
                cause = (
                    f"{len(disabled_heaters)} heater(s) ({h_names}) are disabled; "
                    f"re-enabling restores {sim_all_nd} non-draughty seats (+{gain_nd})."
                )
            else:
                cause = (
                    f"{len(disabled_heaters)} heater(s) ({h_names}) are disabled "
                    f"(re-enabling reaches {sim_all_nd}, +{gain_nd}), and venue "
                    f"doors/windows ({len(enabled_doors)} doors, {len(enabled_windows)} windows) "
                    f"still leave {elder_count - sim_all_nd} short."
                )
        else:
            cause = (
                f"All {len(enabled_heaters)} heater(s) are enabled; venue geometry "
                f"({len(enabled_doors)} door(s), {len(enabled_windows)} window(s)) "
                f"leaves {len(draughty_tables)} table(s) draughty."
            )
        hard_conflicts.append(
            ConflictItem(
                kind="elder_draughty",
                message=(
                    f"{elder_count} elders need non-draughty seats, "
                    f"only {non_draughty_seats} available (deficit {elder_deficit}). {cause}"
                ),
                required=elder_count,
                available=non_draughty_seats,
                deficit=elder_deficit,
            )
        )
    elif elder_seat_equiv > non_draughty_seats:
        deficit_eq = elder_seat_equiv - non_draughty_seats
        hard_conflicts.append(
            ConflictItem(
                kind="elder_draughty",
                message=(
                    f"Elders need {elder_seat_equiv} non-draughty seat-equivalents "
                    f"(including {len(wc_elders)} wheelchair elder(s)), "
                    f"only {non_draughty_seats} available."
                ),
                required=elder_seat_equiv,
                available=non_draughty_seats,
                deficit=deficit_eq,
            )
        )

    # Combined wheelchair + elder non-draughty intersection
    wc_elder_deficit = max(0, len(wc_elders) - acc_non_draughty_wc_slots)
    if wc_elders and wc_elder_deficit > 0 and elder_deficit == 0 and wc_deficit == 0:
        hard_conflicts.append(
            ConflictItem(
                kind="wheelchair_elder_overlap",
                message=(
                    f"{len(wc_elders)} wheelchair-using elder(s) need accessible "
                    f"non-draughty spots, only {acc_non_draughty_wc_slots} available."
                ),
                required=len(wc_elders),
                available=acc_non_draughty_wc_slots,
                deficit=wc_elder_deficit,
            )
        )

    # (d) Elders vs warm seat capacity (explicit shortage report; soft unless draughty)
    warm_deficit = max(0, elder_count - warm_seats)
    if warm_deficit > 0:
        advisory_conflicts.append(
            ConflictItem(
                kind="elder_warmth",
                message=(
                    f"{elder_count} elders prefer warm seats, only {warm_seats} "
                    f"warm seat(s) available across {len(warm_tables)} warm table(s) "
                    f"(shortage {warm_deficit})."
                ),
                required=elder_count,
                available=warm_seats,
                deficit=warm_deficit,
            )
        )

    # (e) Feud graph feasibility / table count check
    feud_adj, feud_edges, self_feuds = _feud_graph(guests)
    clique = _max_clique_nodes(feud_adj)
    if self_feuds:
        hard_conflicts.append(
            ConflictItem(
                kind="feud",
                message=f"{len(self_feuds)} guest(s) list a self-feud: {_fmt_names(self_feuds)}.",
                required=len(self_feuds),
                available=0,
                deficit=len(self_feuds),
            )
        )
    if feud_edges and len(eff_tables) < 2:
        hard_conflicts.append(
            ConflictItem(
                kind="feud",
                message=(
                    f"{len(feud_edges)} feud pair(s) require at least 2 tables, "
                    f"only {len(eff_tables)} available."
                ),
                required=2,
                available=len(eff_tables),
                deficit=2 - len(eff_tables),
            )
        )
    elif len(clique) > len(eff_tables):
        hard_conflicts.append(
            ConflictItem(
                kind="feud",
                message=(
                    f"Mutually feuding group of {len(clique)} guests requires "
                    f"{len(clique)} tables, only {len(eff_tables)} available."
                ),
                required=len(clique),
                available=len(eff_tables),
                deficit=len(clique) - len(eff_tables),
            )
        )

    # (f) Minor-without-guardian check
    if minors:
        if len(guardians) == 0:
            hard_conflicts.append(
                ConflictItem(
                    kind="minor_without_guardian",
                    message=(
                        f"{len(minors)} minor(s) require at least 1 adult guardian, "
                        f"but 0 guardians exist in the guest list."
                    ),
                    required=1,
                    available=0,
                    deficit=1,
                )
            )
        elif max_table_cap >= 2:
            min_guardians_needed = math.ceil(len(minors) / (max_table_cap - 1))
            if len(guardians) < min_guardians_needed:
                hard_conflicts.append(
                    ConflictItem(
                        kind="minor_without_guardian",
                        message=(
                            f"{len(minors)} minor(s) across {max_table_cap}-seat tables "
                            f"need at least {min_guardians_needed} adult guardian(s), "
                            f"only {len(guardians)} available."
                        ),
                        required=min_guardians_needed,
                        available=len(guardians),
                        deficit=min_guardians_needed - len(guardians),
                    )
                )

        by_family: dict[str, list[Guest]] = defaultdict(list)
        for g in guests:
            by_family[g.family_id].append(g)
        unaccompanied_families = sorted(
            fid
            for fid, members in by_family.items()
            if any(_is_minor(m, config) for m in members)
            and not any(_is_guardian(m, config) for m in members)
        )
        if unaccompanied_families:
            advisory_conflicts.append(
                ConflictItem(
                    kind="minor_without_guardian_family",
                    message=(
                        f"{len(unaccompanied_families)} family unit(s) have minors "
                        f"with 0 family guardians ({_fmt_names(unaccompanied_families)}); "
                        f"an external adult guardian must share their table."
                    ),
                    required=len(unaccompanied_families),
                    available=0,
                    deficit=len(unaccompanied_families),
                )
            )

    # (g) Frozen guest conflicts (from current_assignment and/or violations)
    frozen_issue_ids: set[str] = set()
    if current_assignment and frozen_set:
        frozen_by_table: dict[str, list[Guest]] = defaultdict(list)
        for gid in sorted(frozen_set):
            tid = current_assignment.get(gid)
            g = guest_by_id.get(gid)
            if tid is None or g is None:
                continue
            frozen_by_table[tid].append(g)
            table = table_by_id.get(tid)
            if table is None:
                frozen_issue_ids.add(gid)
                continue
            if _is_elder(g, config) and table.zone == "draughty":
                frozen_issue_ids.add(gid)
            if g.wheelchair and not table.accessible:
                frozen_issue_ids.add(gid)

        frozen_feud_pairs = 0
        frozen_overcap = 0
        frozen_wc_over = 0
        frozen_minor_trapped = 0
        for tid, fmembers in frozen_by_table.items():
            table = table_by_id.get(tid)
            fids = {m.id for m in fmembers}
            for m in fmembers:
                for other in feud_adj.get(m.id, ()):
                    if other in fids and m.id < other:
                        frozen_feud_pairs += 1
                        frozen_issue_ids.update((m.id, other))
            if table is not None:
                f_wc = sum(1 for m in fmembers if m.wheelchair)
                f_load = len(fmembers) + f_wc * extra
                if f_load > table.capacity:
                    frozen_overcap += 1
                    frozen_issue_ids.update(fids)
                if f_wc > config.max_wheelchairs_per_table:
                    frozen_wc_over += 1
                    frozen_issue_ids.update(m.id for m in fmembers if m.wheelchair)
                f_minors = [m for m in fmembers if _is_minor(m, config)]
                f_guards = [m for m in fmembers if _is_guardian(m, config)]
                if f_minors and not f_guards and f_load >= table.capacity:
                    frozen_minor_trapped += 1
                    frozen_issue_ids.update(m.id for m in f_minors)

        if frozen_issue_ids:
            details: list[str] = []
            if frozen_feud_pairs:
                details.append(f"{frozen_feud_pairs} frozen feud pair(s)")
            if frozen_overcap:
                details.append(f"{frozen_overcap} over-capacity frozen table(s)")
            if frozen_wc_over:
                details.append(f"{frozen_wc_over} frozen wheelchair-limit table(s)")
            if frozen_minor_trapped:
                details.append(f"{frozen_minor_trapped} table(s) with unguarded frozen minors")
            if not details:
                details.append("frozen guest(s) on draughty/inaccessible tables")
            hard_conflicts.append(
                ConflictItem(
                    kind="frozen_conflict",
                    message=(
                        f"{len(frozen_issue_ids)} frozen guest(s) violate hard rules "
                        f"at their locked seats ({', '.join(details)})."
                    ),
                    required=len(frozen_issue_ids),
                    available=0,
                    deficit=len(frozen_issue_ids),
                )
            )

    # Summarize solver-reported violations not already captured above
    viol_list = list(violations) if violations is not None else []
    viol_counts: Counter[str] = Counter(v.kind for v in viol_list)
    existing_kinds = {c.kind for c in hard_conflicts}
    if viol_counts:
        for vkind, count in sorted(viol_counts.items()):
            mapped = "wheelchair_slots" if vkind == "wheelchair_over_limit" else vkind
            if mapped in existing_kinds or (
                vkind == "wheelchair_inaccessible" and "wheelchair_slots" in existing_kinds
            ):
                continue
            sample_msg = next((v.message for v in viol_list if v.kind == vkind), vkind)
            hard_conflicts.append(
                ConflictItem(
                    kind=vkind,
                    message=f"{count} {vkind} violation(s) in current plan: {sample_msg}",
                    required=count,
                    available=0,
                    deficit=count,
                )
            )

    all_conflicts = hard_conflicts + advisory_conflicts
    feasible = len(hard_conflicts) == 0 and len(viol_list) == 0
    if violations is not None:
        hard_violations_count = len(viol_list)
    else:
        hard_violations_count = sum(c.deficit for c in hard_conflicts)

    if feasible:
        summary = (
            f"Feasible: 0 hard violations. {elder_count} elder(s) have "
            f"{non_draughty_seats} non-draughty seat(s) ({warm_seats} warm), "
            f"{wc_count} wheelchair guest(s) have {wc_slot_capacity} accessible spot(s), "
            f"and {required_seats}/{total_capacity} seat-equivalents fit."
        )
        if warm_deficit > 0:
            summary += f" Note: {warm_deficit} elder(s) may sit in neutral rather than warm zone."
        return ConflictReport(
            feasible=True,
            hard_violations=0,
            summary=summary,
            conflicts=advisory_conflicts,
            fixes=[],
        )

    fixes = _rank_fixes(
        guests=guests,
        tables=tables,
        eff_tables=eff_tables,
        venue=venue,
        config=config,
        elders=elders,
        disabled_heaters=disabled_heaters,
        non_draughty_seats=non_draughty_seats,
        warm_seats=warm_seats,
        sim_all_nd=sim_all_nd,
        sim_all_warm=sim_all_warm,
        cap_deficit=cap_deficit,
        wc_deficit=wc_deficit,
        wc_elder_deficit=wc_elder_deficit,
        elder_deficit=elder_deficit,
        warm_deficit=warm_deficit,
        feud_edges=feud_edges,
        viol_counts=viol_counts,
        frozen_issue_ids=frozen_issue_ids,
    )

    headline = hard_conflicts[0].message if hard_conflicts else (
        f"{hard_violations_count} hard violation(s) found."
    )
    summary = (
        f"Infeasible ({hard_violations_count} hard violation(s)/deficit): {headline} "
        f"Proposed {len(fixes)} ranked fix(es)."
    )
    return ConflictReport(
        feasible=False,
        hard_violations=hard_violations_count,
        summary=summary,
        conflicts=all_conflicts,
        fixes=fixes,
    )


def _best_portable_heater_table(
    tables: list[Table],
    eff_tables: list[Table],
    venue: Venue,
    config: SolverConfig,
    base_nd: int,
    base_warm: int,
    base_total_warmth: float,
) -> tuple[Table | None, int, int, list[str]]:
    """Find the draughty (or coldest) table maximizing gained non-draughty/warm seats."""
    if not eff_tables:
        return None, 0, 0, []
    candidates = [t for t in eff_tables if t.zone == "draughty"]
    if not candidates:
        candidates = sorted(eff_tables, key=lambda t: (t.warmth, t.id))[: min(8, len(eff_tables))]

    best_table: Table | None = None
    best_key = (-1, -1, -1e18, "")
    best_gain_nd = 0
    best_gain_warm = 0
    best_upgraded: list[str] = []

    base_zones = {t.id: t.zone for t in eff_tables}
    w = config.warmth.heater_weight

    for cand in candidates:
        temp_heater = Fixture(
            id="H_PORTABLE",
            type="heater",
            x=cand.x,
            y=cand.y,
            weight=w,
            enabled=True,
            label=f"Portable Heater near {cand.id}",
        )
        sim_fixtures = [_fixture_copy(f) for f in venue.fixtures] + [temp_heater]
        sim_tables, sim_nd, sim_warm = _simulate_with_fixtures(
            tables, venue, sim_fixtures, config
        )
        gain_nd = sim_nd - base_nd
        gain_warm = sim_warm - base_warm
        gain_total_w = sum(t.warmth for t in sim_tables) - base_total_warmth
        score_key = (gain_nd, gain_warm, round(gain_total_w, 6), cand.id)
        # Prefer smallest ID on exact ties.
        if (
            best_table is None
            or score_key[:3] > best_key[:3]
            or (score_key[:3] == best_key[:3] and cand.id < best_key[3])
        ):
            best_key = score_key
            best_table = cand
            best_gain_nd = gain_nd
            best_gain_warm = gain_warm
            best_upgraded = [
                t.id
                for t in sim_tables
                if (base_zones[t.id] == "draughty" and t.zone != "draughty")
                or (base_zones[t.id] != "warm" and t.zone == "warm")
            ]

    return best_table, best_gain_nd, best_gain_warm, best_upgraded


def _pick_accessible_candidate(
    eff_tables: list[Table],
    venue: Venue,
    prefer_non_draughty: bool,
    exclude_ids: set[str],
) -> Table | None:
    aisle_mid = (venue.aisle_x_min + venue.aisle_x_max) / 2.0
    candidates = [
        t for t in eff_tables if not t.accessible and t.id not in exclude_ids
    ]
    if not candidates:
        return None
    candidates.sort(
        key=lambda t: (
            0 if (prefer_non_draughty and t.zone != "draughty") else 1,
            0 if t.near_aisle else 1,
            round(abs(t.x - aisle_mid), 4),
            -t.capacity,
            t.id,
        )
    )
    return candidates[0]


def _rank_fixes(
    guests: list[Guest],
    tables: list[Table],
    eff_tables: list[Table],
    venue: Venue,
    config: SolverConfig,
    elders: list[Guest],
    disabled_heaters: list[Fixture],
    non_draughty_seats: int,
    warm_seats: int,
    sim_all_nd: int,
    sim_all_warm: int,
    cap_deficit: int,
    wc_deficit: int,
    wc_elder_deficit: int,
    elder_deficit: int,
    warm_deficit: int,
    feud_edges: list[tuple[str, str]],
    viol_counts: Counter[str],
    frozen_issue_ids: set[str],
) -> list[ConflictFix]:
    fixes: list[ConflictFix] = []
    used_action_keys: set[str] = set()
    base_total_warmth = sum(t.warmth for t in eff_tables)

    needs_warmth = elder_deficit > 0 or viol_counts.get("elder_draughty", 0) > 0
    needs_wc_hard = (
        wc_deficit > 0
        or viol_counts.get("wheelchair_inaccessible", 0) > 0
        or viol_counts.get("wheelchair_over_limit", 0) > 0
    )
    needs_wc = needs_wc_hard or (wc_elder_deficit > 0 and elder_deficit == 0)
    needs_capacity = cap_deficit > 0 or viol_counts.get("capacity", 0) > 0
    needs_feud = viol_counts.get("feud", 0) > 0 or (len(feud_edges) > 0 and len(eff_tables) < 2)

    # 1. Re-enable disabled heaters (when warmth/elder draughty conflict exists)
    if disabled_heaters and (needs_warmth or warm_deficit > 0):
        gain_all_nd = sim_all_nd - non_draughty_seats
        gain_all_warm = sim_all_warm - warm_seats
        h_ids = [f.id for f in disabled_heaters]
        if len(disabled_heaters) > 1:
            # Check whether a single heater alone already resolves the elder deficit.
            best_single = None
            for dh in disabled_heaters:
                sim_fx = [
                    _fixture_copy(f, enabled=True) if f.id == dh.id else _fixture_copy(f)
                    for f in venue.fixtures
                ]
                _, s_nd, s_warm = _simulate_with_fixtures(tables, venue, sim_fx, config)
                g_nd = s_nd - non_draughty_seats
                g_w = s_warm - warm_seats
                if best_single is None or (g_nd, g_w) > (best_single[1], best_single[2]):
                    best_single = (dh, g_nd, g_w, s_nd, s_warm)

            h_list_str = " and ".join(h_ids)
            fixes.append(
                ConflictFix(
                    id="fix_reenable_all_heaters",
                    title=f"Re-enable heater(s) {h_list_str}",
                    description=(
                        f"Turn {h_list_str} back on to restore the hall's intended warmth zones "
                        f"without moving any tables."
                    ),
                    impact=(
                        f"+{gain_all_nd} non-draughty seats (total {sim_all_nd}), "
                        f"+{gain_all_warm} warm seats (total {sim_all_warm})"
                    ),
                    action_type="add_heater",
                    params={
                        "mode": "enable_existing",
                        "fixture_ids": h_ids,
                        "enabled": True,
                        "added_non_draughty_seats": gain_all_nd,
                        "added_warm_seats": gain_all_warm,
                    },
                )
            )
            used_action_keys.add("reenable_all")

            # If a single heater alone hits the threshold, mention it too.
            if best_single is not None and best_single[3] >= len(elders) and best_single[1] > 0:
                dh, g_nd, g_w, s_nd, s_w = best_single
                fixes.append(
                    ConflictFix(
                        id=f"fix_reenable_{dh.id}",
                        title=f"Re-enable only heater {dh.id}",
                        description=(
                            f"Enable {dh.label} ({dh.id}) alone as a minimal power option."
                        ),
                        impact=(
                            f"+{g_nd} non-draughty seats (total {s_nd}), "
                            f"+{g_w} warm seats (total {s_w})"
                        ),
                        action_type="add_heater",
                        params={
                            "mode": "enable_existing",
                            "fixture_ids": [dh.id],
                            "enabled": True,
                            "added_non_draughty_seats": g_nd,
                            "added_warm_seats": g_w,
                        },
                    )
                )
        else:
            dh = disabled_heaters[0]
            fixes.append(
                ConflictFix(
                    id=f"fix_reenable_{dh.id}",
                    title=f"Re-enable heater {dh.id}",
                    description=f"Turn {dh.label} ({dh.id}) back on to restore warmth near cold tables.",
                    impact=(
                        f"+{gain_all_nd} non-draughty seats (total {sim_all_nd}), "
                        f"+{gain_all_warm} warm seats (total {sim_all_warm})"
                    ),
                    action_type="add_heater",
                    params={
                        "mode": "enable_existing",
                        "fixture_ids": h_ids,
                        "enabled": True,
                        "added_non_draughty_seats": gain_all_nd,
                        "added_warm_seats": gain_all_warm,
                    },
                )
            )
            used_action_keys.add("reenable_all")

    # 2. Add a portable heater near the best draughty table ID
    if needs_warmth or warm_deficit > 0:
        best_t, g_nd, g_warm, upgraded = _best_portable_heater_table(
            tables, eff_tables, venue, config, non_draughty_seats, warm_seats, base_total_warmth
        )
        if best_t is not None:
            upd_str = _fmt_names(upgraded, limit=4) if upgraded else best_t.id
            fixes.append(
                ConflictFix(
                    id=f"fix_portable_heater_{best_t.id}",
                    title=f"Place a portable heater near {best_t.id}",
                    description=(
                        f"Add a portable heater (weight {config.warmth.heater_weight:g}) "
                        f"at ({best_t.x:.1f}m, {best_t.y:.1f}m) next to {best_t.id} "
                        f"to upgrade nearby draughty tables."
                    ),
                    impact=(
                        f"+{g_nd} non-draughty seats, +{g_warm} warm seats "
                        f"(improves {upd_str})"
                    ),
                    action_type="add_heater",
                    params={
                        "mode": "add_portable",
                        "near_table_id": best_t.id,
                        "x": round(best_t.x, 2),
                        "y": round(best_t.y, 2),
                        "weight": config.warmth.heater_weight,
                        "added_non_draughty_seats": g_nd,
                        "added_warm_seats": g_warm,
                        "tables_upgraded": upgraded,
                    },
                )
            )
            used_action_keys.add(f"portable_{best_t.id}")

    # 3. Convert a non-accessible near-aisle table to accessible
    if needs_wc:
        cand = _pick_accessible_candidate(
            eff_tables, venue, prefer_non_draughty=(wc_elder_deficit > 0), exclude_ids=set()
        )
        if cand is not None and (needs_wc_hard or cand.zone != "draughty"):
            added_slots = _wc_slots_for_table(cand, config)
            aisle_txt = "near-aisle " if cand.near_aisle else ""
            fixes.append(
                ConflictFix(
                    id=f"fix_convert_accessible_{cand.id}",
                    title=f"Convert {cand.id} to wheelchair-accessible",
                    description=(
                        f"Open aisle clearance around {aisle_txt}table {cand.id} "
                        f"({cand.capacity} seats, {cand.zone} zone)."
                    ),
                    impact=f"+{added_slots} wheelchair spots",
                    action_type="convert_accessible",
                    params={
                        "table_id": cand.id,
                        "near_aisle": cand.near_aisle,
                        "added_wheelchair_slots": added_slots,
                    },
                )
            )
            used_action_keys.add(f"accessible_{cand.id}")

    # 4. Relax draughty-table rule for lowest-priority elders
    if needs_warmth and elders:
        relax_count = max(1, elder_deficit or viol_counts.get("elder_draughty", 1))
        relax_count = min(relax_count, len(elders))
        ordered_elders = sorted(elders, key=lambda e: (e.elder_priority, e.age, e.id))
        chosen = ordered_elders[:relax_count]
        fixes.append(
            ConflictFix(
                id="fix_relax_elder_draughty",
                title=f"Relax draughty-table rule for {relax_count} lowest-priority elder(s)",
                description=(
                    f"Allow the {relax_count} lowest-priority elder(s) "
                    f"({_fmt_names([e.name for e in chosen], limit=3)}) to sit at "
                    f"the warmest available neutral/draughty seats with shawls or blankets."
                ),
                impact=f"Clears {relax_count} elder draughty seat deficit(s)",
                action_type="relax_rule",
                params={
                    "rule": "elder_draughty",
                    "elder_count": relax_count,
                    "guest_ids": [e.id for e in chosen],
                },
            )
        )
        used_action_keys.add("relax_elder_draughty")

    # 5. Add reserve table(s) (+10 seats each)
    if needs_capacity:
        needed_seats = max(1, cap_deficit or viol_counts.get("capacity", 1))
        tables_needed = max(1, math.ceil(needed_seats / 10))
        added_seats = tables_needed * 10
        tbl_word = "table" if tables_needed == 1 else "tables"
        fixes.append(
            ConflictFix(
                id="fix_add_reserve_table",
                title=f"Add {tables_needed} reserve {tbl_word} (+{added_seats} seats)",
                description=(
                    f"Set up {tables_needed} additional 10-seat {tbl_word} "
                    f"in the central warm/neutral area to absorb overflow."
                ),
                impact=f"+{added_seats} seats (covers {needed_seats}-seat deficit)",
                action_type="add_table",
                params={
                    "capacity": 10,
                    "count": tables_needed,
                    "added_seats": added_seats,
                    "accessible": needs_wc,
                    "zone_preference": "warm" if needs_warmth else "neutral",
                },
            )
        )
        used_action_keys.add("add_table")

    # 6. Split feud / relax frozen rule
    if needs_feud:
        fixes.append(
            ConflictFix(
                id="fix_split_feud",
                title="Add buffer table or waive feud constraint",
                description=(
                    f"Separate the {len(feud_edges)} feuding pair(s) by adding a table "
                    f"or confirming one pair can share opposite sides of a table."
                ),
                impact=f"Resolves {max(1, viol_counts.get('feud', 1))} feud conflict(s)",
                action_type="split_feud",
                params={
                    "pairs": [list(p) for p in feud_edges[:5]],
                    "tables_needed": 1,
                },
            )
        )

    if frozen_issue_ids or viol_counts.get("frozen_moved", 0) > 0:
        f_list = sorted(frozen_issue_ids)
        count = max(len(f_list), viol_counts.get("frozen_moved", 0))
        fixes.append(
            ConflictFix(
                id="fix_relax_frozen",
                title=f"Unfreeze {count} conflicting printed-card guest(s)",
                description=(
                    f"Temporarily allow re-seating of {count} frozen guest(s) "
                    f"whose current table conflicts with hard comfort or safety rules."
                ),
                impact=f"Frees {count} locked seat(s) for valid reassignment",
                action_type="relax_rule",
                params={
                    "rule": "frozen_moved",
                    "guest_ids": f_list,
                    "count": count,
                },
            )
        )

    # Ensure >= 2 concrete fixes whenever infeasible.
    if len(fixes) < 2:
        if "add_table" not in used_action_keys:
            fixes.append(
                ConflictFix(
                    id="fix_add_reserve_table",
                    title="Add 1 reserve table (+10 seats)",
                    description=(
                        "Add a 10-seat reserve table in the non-draughty center "
                        "to give the solver more room to separate groups."
                    ),
                    impact="+10 seats",
                    action_type="add_table",
                    params={
                        "capacity": 10,
                        "count": 1,
                        "added_seats": 10,
                        "accessible": False,
                        "zone_preference": "neutral",
                    },
                )
            )
            used_action_keys.add("add_table")
        if len(fixes) < 2:
            cand = _pick_accessible_candidate(
                eff_tables, venue, prefer_non_draughty=False, exclude_ids=set()
            )
            if cand is not None and f"accessible_{cand.id}" not in used_action_keys:
                added_slots = _wc_slots_for_table(cand, config)
                fixes.append(
                    ConflictFix(
                        id=f"fix_convert_accessible_{cand.id}",
                        title=f"Convert {cand.id} to wheelchair-accessible",
                        description=(
                            f"Make table {cand.id} ({cand.capacity} seats) "
                            f"wheelchair-accessible to widen placement flexibility."
                        ),
                        impact=f"+{added_slots} wheelchair spots",
                        action_type="convert_accessible",
                        params={
                            "table_id": cand.id,
                            "near_aisle": cand.near_aisle,
                            "added_wheelchair_slots": added_slots,
                        },
                    )
                )
            else:
                best_t, g_nd, g_warm, upgraded = _best_portable_heater_table(
                    tables, eff_tables, venue, config, non_draughty_seats, warm_seats, base_total_warmth
                )
                if best_t is not None:
                    fixes.append(
                        ConflictFix(
                            id=f"fix_portable_heater_{best_t.id}",
                            title=f"Place a portable heater near {best_t.id}",
                            description=(
                                f"Add a portable heater next to {best_t.id} "
                                f"to expand warm/non-draughty seating choices."
                            ),
                            impact=f"+{g_nd} non-draughty seats, +{g_warm} warm seats",
                            action_type="add_heater",
                            params={
                                "mode": "add_portable",
                                "near_table_id": best_t.id,
                                "x": round(best_t.x, 2),
                                "y": round(best_t.y, 2),
                                "weight": config.warmth.heater_weight,
                                "added_non_draughty_seats": g_nd,
                                "added_warm_seats": g_warm,
                                "tables_upgraded": upgraded,
                            },
                        )
                    )

    return fixes[:4]
