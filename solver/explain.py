"""Human-readable explanations, ripple diffs, and plan materialization.

Pure Python stdlib only. Compatible with Python 3.10-3.12.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Iterable

from solver.config import DEFAULT_CONFIG, SolverConfig
from solver.models import (
    CompactPlanResult,
    Guest,
    GuestMove,
    PlanResult,
    RippleDiff,
    Table,
    Venue,
    Violation,
)

_DIET_LABELS: dict[str, str] = {
    "veg": "veg",
    "jain": "Jain",
    "non_veg": "non-veg",
}


def _fixture_weight(fixture, config: SolverConfig) -> float:
    if fixture.weight is not None:
        return fixture.weight
    if fixture.type == "heater":
        return config.warmth.heater_weight
    if fixture.type == "door":
        return config.warmth.door_weight
    return config.warmth.window_weight


def _fallback_compute_table_warmth(
    tables: list[Table],
    venue: Venue,
    config: SolverConfig,
) -> list[Table]:
    """Fallback warmth calculation matching solver.warmth physics exactly."""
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


def _effective_tables(
    tables: list[Table],
    venue: Venue | None,
    config: SolverConfig,
) -> list[Table]:
    if venue is None:
        return list(tables)
    try:
        from solver.warmth import compute_table_warmth  # type: ignore

        return compute_table_warmth(tables, venue, config)
    except ImportError:
        return _fallback_compute_table_warmth(tables, venue, config)


def _table_display_name(table: Table) -> str:
    if table.label and table.label != table.id:
        return table.label
    return table.id


def _fixture_display_name(fixture) -> str:
    if fixture.label and fixture.label != fixture.id:
        return f"{fixture.label}"
    return fixture.id


def _safe_display_name(name: str | None, fallback: str, max_len: int = 40) -> str:
    """Safely format unicode / very long guest names without breaking IDs."""
    text = (name or "").strip()
    if not text:
        return fallback
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


def _person_ref(guest: Guest) -> str:
    """Short warm reference combining meaningful relation_note and name."""
    note = guest.relation_note.strip()
    if note and note.lower() not in {"family member", "adult", "guest", "relative"}:
        parts = guest.name.strip().split()
        first_name = _safe_display_name(parts[0] if parts else guest.name, guest.id, max_len=24)
        if note.lower() in {"nani", "nana", "dadi", "dada", "chacha", "chachi", "mama", "mami", "bua", "fufa", "mausi", "mausa", "tau", "tai"}:
            return f"{note} ({first_name})"
        if len(note) <= 28:
            return f"{first_name} ({note})"
        return first_name
    return _safe_display_name(guest.name, guest.id, max_len=36)


def _person_short_with_relation(guest: Guest) -> str:
    """Reference for feud/guardian lines: include name and relation_note when distinct."""
    safe_name = _safe_display_name(guest.name, guest.id, max_len=36)
    note = guest.relation_note.strip()
    if note and note.lower() not in guest.name.lower():
        if len(note) > 24:
            note = note[:21].rstrip() + "..."
        return f"{safe_name} ({note})"
    return safe_name


def _family_label(members: list[Guest], max_len: int = 40) -> str:
    """Build a crisp family label such as 'Kulkarni family (5 guests)'."""
    count = len(members)
    noun = "guest" if count == 1 else "guests"
    if not members:
        return f"late RSVP ({count} {noun})"
    surnames = [m.name.strip().split()[-1] for m in members if m.name.strip()]
    if surnames:
        top_surname, top_n = Counter(surnames).most_common(1)[0]
        if top_n >= max(2, (count + 1) // 2) and len(top_surname) >= 2:
            safe_sur = _safe_display_name(top_surname, members[0].family_id, max_len=max_len)
            return f"{safe_sur} family ({count} {noun})"
    safe_fid = _safe_display_name(members[0].family_id, "late", max_len=24)
    return f"family {safe_fid} ({count} {noun})"


def _is_elder(guest: Guest, config: SolverConfig) -> bool:
    return guest.is_elder or guest.age >= config.elder_age_threshold


def _is_minor(guest: Guest, config: SolverConfig) -> bool:
    return guest.is_minor or guest.age < config.minor_age_threshold


def _is_guardian(guest: Guest, config: SolverConfig) -> bool:
    return guest.can_be_guardian and not _is_minor(guest, config)


def _build_feud_map(guests: list[Guest]) -> dict[str, list[str]]:
    """Symmetric deduplicated feud adjacency map preserving encounter order."""
    known = {g.id for g in guests}
    adj: dict[str, set[str]] = defaultdict(set)
    for g in guests:
        for fid in g.feud_ids:
            if fid == g.id or fid not in known:
                continue
            adj[g.id].add(fid)
            adj[fid].add(g.id)
    return {gid: sorted(neighbors) for gid, neighbors in adj.items()}


def _nearest_fixture(
    table: Table,
    venue: Venue | None,
    fixture_types: tuple[str, ...],
    enabled_only: bool = True,
):
    if venue is None:
        return None, None
    best = None
    best_dist = float("inf")
    for f in venue.fixtures:
        if f.type not in fixture_types:
            continue
        if enabled_only and not f.enabled:
            continue
        dist = math.hypot(table.x - f.x, table.y - f.y)
        if dist < best_dist:
            best_dist = dist
            best = f
    return best, (best_dist if best is not None else None)


def _infer_move_reason(
    guest: Guest,
    prev_table: Table | None,
    new_table: Table,
    prev_tid: str,
    family_at_new: int,
    family_at_prev_count: int,
    config: SolverConfig,
    is_frozen: bool,
    feud_separated: bool,
) -> str:
    if is_frozen:
        return f"Moved from {prev_tid} to {new_table.id} despite printed-card freeze"
    if guest.wheelchair and new_table.accessible and (prev_table is None or not prev_table.accessible):
        return f"Moved from {prev_tid} to {new_table.id} for wheelchair aisle access"
    if _is_elder(guest, config):
        if prev_table is not None and prev_table.zone == "draughty" and new_table.zone != "draughty":
            return f"Moved from {prev_tid} to {new_table.id} away from draught"
        if prev_table is not None and new_table.warmth > prev_table.warmth + 0.15:
            return f"Moved from {prev_tid} to {new_table.id} for a warmer seat"
    if feud_separated:
        return f"Moved from {prev_tid} to {new_table.id} to maintain feud separation"
    if family_at_new > family_at_prev_count and family_at_new > 0:
        return f"Moved from {prev_tid} to {new_table.id} to sit with family"
    return f"Moved from {prev_tid} to {new_table.id} to balance seating"


def build_reasons(
    guests: list[Guest],
    tables: list[Table],
    venue: Venue,
    assignment: dict[str, str],
    config: SolverConfig = DEFAULT_CONFIG,
    baseline_assignment: dict[str, str] | None = None,
    frozen_ids: Iterable[str] | None = None,
) -> dict[str, list[str]]:
    """Build warm, specific, non-empty explanation bullets for every guest."""
    eff_tables = _effective_tables(tables, venue, config)
    table_by_id: dict[str, Table] = {t.id: t for t in eff_tables}
    guest_by_id: dict[str, Guest] = {g.id: g for g in guests}
    frozen_set: set[str] = {g.id for g in guests if g.frozen}
    if frozen_ids is not None:
        frozen_set.update(frozen_ids)

    feud_map = _build_feud_map(guests)

    by_table: dict[str, list[Guest]] = defaultdict(list)
    for g in guests:
        tid = assignment.get(g.id)
        if tid is not None:
            by_table[tid].append(g)

    by_family: dict[str, list[Guest]] = defaultdict(list)
    by_friend: dict[str, list[Guest]] = defaultdict(list)
    for g in guests:
        by_family[g.family_id].append(g)
        if g.friend_group:
            by_friend[g.friend_group].append(g)

    # Precompute per-table summaries once for speed and consistency.
    table_diets: dict[str, Counter[str]] = {}
    table_wc_counts: dict[str, int] = {}
    table_guardians: dict[str, list[Guest]] = {}
    table_minors: dict[str, list[Guest]] = {}
    for tid, members in by_table.items():
        table_diets[tid] = Counter(m.diet for m in members)
        table_wc_counts[tid] = sum(1 for m in members if m.wheelchair)
        table_guardians[tid] = [m for m in members if _is_guardian(m, config)]
        table_minors[tid] = [m for m in members if _is_minor(m, config)]

    # Precompute nearest heater/draught fixture per table.
    nearest_heater: dict[str, tuple[object, float | None]] = {}
    nearest_draught: dict[str, tuple[object, float | None]] = {}
    for t in eff_tables:
        nearest_heater[t.id] = _nearest_fixture(t, venue, ("heater",), enabled_only=True)
        nearest_draught[t.id] = _nearest_fixture(t, venue, ("door", "window"), enabled_only=True)

    # Precompute baseline family-at-table counts for concise move explanations.
    baseline_family_at_table: dict[tuple[str, str], int] = Counter()
    if baseline_assignment:
        for g in guests:
            btid = baseline_assignment.get(g.id)
            if btid is not None:
                baseline_family_at_table[(g.family_id, btid)] += 1

    reasons: dict[str, list[str]] = {}
    for g in guests:
        lines: list[str] = []
        tid = assignment.get(g.id)
        if tid is None:
            reasons[g.id] = ["No table currently assigned"]
            continue

        table = table_by_id.get(tid)
        if table is None:
            reasons[g.id] = [f"Assigned to {tid} (table details unavailable)"]
            continue

        tlabel = _table_display_name(table)
        is_elder = _is_elder(g, config)
        is_frozen = g.id in frozen_set
        seated_here = by_table[tid]

        # 1. Table + warmth zone
        if table.zone == "warm":
            h_fix, h_dist = nearest_heater[tid]
            if h_fix is not None and h_dist is not None:
                lines.append(
                    f"{tlabel}: warm zone ({table.warmth:+.2f}), near {_fixture_display_name(h_fix)} ({h_dist:.1f}m)"
                )
            else:
                lines.append(f"{tlabel}: warm zone ({table.warmth:+.2f})")
        elif table.zone == "neutral":
            d_fix, _ = nearest_draught[tid]
            if d_fix is not None:
                prefix = "elder-safe neutral" if is_elder else "neutral"
                lines.append(
                    f"{tlabel}: {prefix} zone ({table.warmth:+.2f}), away from {_fixture_display_name(d_fix)}"
                )
            else:
                lines.append(f"{tlabel}: neutral zone ({table.warmth:+.2f})")
        else:
            d_fix, d_dist = nearest_draught[tid]
            near_txt = (
                f" near {_fixture_display_name(d_fix)} ({d_dist:.1f}m)"
                if (d_fix is not None and d_dist is not None)
                else ""
            )
            if is_elder:
                lines.append(
                    f"{tlabel}: draughty zone ({table.warmth:+.2f}){near_txt}; needs warmth review"
                )
            else:
                lines.append(
                    f"{tlabel}: cool zone ({table.warmth:+.2f}){near_txt}"
                )

        # 2. Family co-seated
        fam_members = [m for m in by_family[g.family_id] if m.id != g.id]
        fam_here = [m for m in fam_members if assignment.get(m.id) == tid]
        if fam_here:
            sample = ", ".join(_person_ref(m) for m in fam_here[:2])
            count_word = "member" if len(fam_here) == 1 else "members"
            if len(fam_here) == len(fam_members):
                lines.append(f"With {len(fam_here)} family {count_word} (near {sample})")
            else:
                lines.append(
                    f"With {len(fam_here)}/{len(fam_members)} family {count_word} (near {sample})"
                )
        elif fam_members:
            other_t = assignment.get(fam_members[0].id)
            other_txt = f" (nearest at {other_t})" if other_t else ""
            lines.append(f"Seated apart from {len(fam_members)} family members{other_txt}")

        # 3. Wheelchair accessible aisle info
        if g.wheelchair:
            wc_here = table_wc_counts[tid]
            if table.accessible:
                aisle_txt = "on the accessible aisle" if table.near_aisle else "accessible table"
                extra_txt = (
                    f", +{config.wheelchair_extra_seats} space"
                    if config.wheelchair_extra_seats > 0
                    else ""
                )
                lines.append(
                    f"Wheelchair {aisle_txt} ({wc_here}/{config.max_wheelchairs_per_table} wc{extra_txt})"
                )
            else:
                lines.append("Alert: table is not wheelchair-accessible")

        # 4. Feud separation
        feud_ids = feud_map.get(g.id, [])
        feud_separated = False
        for fid in feud_ids:
            other = guest_by_id[fid]
            other_tid = assignment.get(fid)
            other_ref = _person_short_with_relation(other)
            if other_tid == tid:
                lines.append(f"Conflict: shares table with {other_ref}")
            elif other_tid is not None:
                feud_separated = True
                lines.append(f"Separated from {other_ref} (at {other_tid})")
            else:
                lines.append(f"Kept note of feud with {other_ref}")

        # 5. Minor guardian
        if _is_minor(g, config):
            guardians = table_guardians[tid]
            same_fam_guardians = [m for m in guardians if m.family_id == g.family_id]
            chosen = same_fam_guardians or guardians
            if chosen:
                lines.append(f"With guardian {_person_short_with_relation(chosen[0])}")
            else:
                lines.append("Alert: no adult guardian at this table")
        elif _is_guardian(g, config):
            fam_minors_here = [
                m for m in table_minors[tid] if m.family_id == g.family_id
            ]
            if fam_minors_here:
                word = "minor" if len(fam_minors_here) == 1 else "minors"
                lines.append(f"Guardian for {len(fam_minors_here)} family {word} here")

        # 6. Dietary cluster stats at table
        diet_counts = table_diets[tid]
        total_at_table = len(seated_here)
        my_diet_count = diet_counts[g.diet]
        diet_lbl = _DIET_LABELS.get(g.diet, g.diet)
        if total_at_table > 1:
            lines.append(f"Diet: {my_diet_count}/{total_at_table} {diet_lbl} at table")
        else:
            lines.append(f"Diet: {diet_lbl} seat")

        # 7. Friend group co-seated
        if g.friend_group:
            fg_others = [m for m in by_friend[g.friend_group] if m.id != g.id]
            fg_here = [m for m in fg_others if assignment.get(m.id) == tid]
            if fg_here:
                lines.append(
                    f"With {len(fg_here)}/{len(fg_others)} '{g.friend_group}' friends"
                )
            elif fg_others:
                lines.append(f"'{g.friend_group}' group seated elsewhere")

        # 8. Frozen / printed-card status
        if is_frozen:
            lines.append("Printed card locked (frozen)")

        # 9. Baseline diff
        if baseline_assignment is not None:
            if g.id in baseline_assignment:
                prev_tid = baseline_assignment[g.id]
                if prev_tid == tid:
                    lines.append(f"Unchanged from {prev_tid}")
                else:
                    prev_table = table_by_id.get(prev_tid)
                    fam_prev = baseline_family_at_table[(g.family_id, prev_tid)] - 1
                    move_reason = _infer_move_reason(
                        guest=g,
                        prev_table=prev_table,
                        new_table=table,
                        prev_tid=prev_tid,
                        family_at_new=len(fam_here),
                        family_at_prev_count=max(0, fam_prev),
                        config=config,
                        is_frozen=is_frozen,
                        feud_separated=feud_separated,
                    )
                    lines.append(move_reason)
            else:
                tag = "Late RSVP" if g.is_late_rsvp else "New guest"
                lines.append(f"{tag} seated at {tid}")

        reasons[g.id] = [s for s in lines if s.strip()] or [f"Seated at {tlabel}"]

    return reasons


def _build_specific_move_reason(
    guest: Guest | None,
    gid: str,
    from_t: str,
    to_t: str,
    is_frozen: bool,
    arriving_at_from: list[Guest],
    incoming_moved_at_from: list[Guest],
    from_table: Table | None,
    config: SolverConfig,
    fallback_reasons: dict[str, list[str]] | None,
) -> str:
    """Build a crisp, specific GuestMove.reason explaining why this guest shifted."""
    if is_frozen:
        return f"Moved from {from_t} to {to_t} despite printed-card freeze"

    from_is_warm = from_table is not None and from_table.zone == "warm"
    from_is_accessible = from_table is not None and from_table.accessible

    def _elder_reason(person: Guest) -> str:
        pname = _safe_display_name(person.name, person.id)
        if from_is_warm:
            return f"Moved from {from_t} to {to_t} to free a warm seat for {pname} (elder)"
        return f"Moved from {from_t} to {to_t} to seat {pname} (elder)"

    def _wc_reason(person: Guest) -> str:
        pname = _safe_display_name(person.name, person.id)
        if from_is_accessible:
            return f"Moved from {from_t} to {to_t} to free an accessible seat for {pname} (wheelchair)"
        return f"Moved from {from_t} to {to_t} to make room for {pname} (wheelchair)"

    # 1. Direct displacement caused by newly arriving guest(s) at from_t.
    if arriving_at_from:
        arr_elders = sorted(
            (g for g in arriving_at_from if _is_elder(g, config)),
            key=lambda g: (-g.elder_priority, -g.age, g.id),
        )
        arr_wc = sorted(
            (g for g in arriving_at_from if g.wheelchair),
            key=lambda g: g.id,
        )
        # If the moved guest themselves is not an elder and an elder arrived at a warm table,
        # spotlight the elder comfort reason directly.
        if arr_elders and (from_is_warm or len(arriving_at_from) == 1):
            return _elder_reason(arr_elders[0])
        if arr_wc and (from_is_accessible or len(arriving_at_from) == 1):
            return _wc_reason(arr_wc[0])
        if len(arriving_at_from) >= 2:
            return f"Moved from {from_t} to {to_t} to make room for {_family_label(arriving_at_from)}"
        only = arriving_at_from[0]
        return f"Moved from {from_t} to {to_t} to make room for {_safe_display_name(only.name, only.id)}"

    # 2. Multi-hop ripple displacement caused by another relocated guest landing at from_t.
    if incoming_moved_at_from:
        inc_elders = sorted(
            (g for g in incoming_moved_at_from if _is_elder(g, config)),
            key=lambda g: (-g.elder_priority, -g.age, g.id),
        )
        inc_wc = sorted(
            (g for g in incoming_moved_at_from if g.wheelchair),
            key=lambda g: g.id,
        )
        if inc_elders and from_is_warm:
            return _elder_reason(inc_elders[0])
        if inc_wc and from_is_accessible:
            return _wc_reason(inc_wc[0])
        lead = incoming_moved_at_from[0]
        return f"Moved from {from_t} to {to_t} to make room for {_safe_display_name(lead.name, lead.id)}"

    # 3. Fallback to per-guest deterministic reason if already present.
    if fallback_reasons and gid in fallback_reasons:
        for line in fallback_reasons[gid]:
            if line.startswith("Moved from "):
                return line
        if fallback_reasons[gid]:
            return fallback_reasons[gid][0]

    _ = guest
    return f"Moved from {from_t} to {to_t} to accommodate updated seating"


def compute_ripple_diff(
    guests: list[Guest],
    current_assignment: dict[str, str],
    new_assignment: dict[str, str],
    frozen_ids: Iterable[str] | None = None,
    new_guest_ids: Iterable[str] | None = None,
    reasons: dict[str, list[str]] | None = None,
    tables: list[Table] | None = None,
    config: SolverConfig = DEFAULT_CONFIG,
) -> RippleDiff:
    """Compute repair ripple diff with added guests and ONLY moved prior guests."""
    current = current_assignment or {}
    guest_by_id = {g.id: g for g in guests}
    table_by_id = {t.id: t for t in tables} if tables else {}
    known_ids = set(guest_by_id) | set(current) | set(new_assignment)

    frozen_set: set[str] = {g.id for g in guests if g.frozen}
    if frozen_ids is not None:
        frozen_set.update(fid for fid in frozen_ids if fid in known_ids)

    explicit_new: set[str] = set(new_guest_ids or ())
    added_set: set[str] = set(explicit_new)
    for gid in new_assignment:
        if gid not in current:
            added_set.add(gid)

    # Order deterministically by guests list order, then any extra IDs sorted.
    ordered_ids = [g.id for g in guests]
    seen = set(ordered_ids)
    for gid in sorted(added_set | set(current) | set(new_assignment)):
        if gid not in seen:
            ordered_ids.append(gid)
            seen.add(gid)

    added_guests = [gid for gid in ordered_ids if gid in added_set]

    # Index arriving and incoming moved guests by destination table for causal explanations.
    arriving_by_table: dict[str, list[Guest]] = defaultdict(list)
    for gid in added_guests:
        g_obj = guest_by_id.get(gid)
        dest_t = new_assignment.get(gid)
        if g_obj is not None and dest_t is not None:
            arriving_by_table[dest_t].append(g_obj)

    incoming_moved_by_table: dict[str, list[Guest]] = defaultdict(list)
    for gid in ordered_ids:
        if gid in explicit_new or gid not in current or gid not in new_assignment:
            continue
        if current[gid] != new_assignment[gid]:
            g_obj = guest_by_id.get(gid)
            if g_obj is not None:
                incoming_moved_by_table[new_assignment[gid]].append(g_obj)

    moved_guests: list[GuestMove] = []
    frozen_moved_count = 0
    for gid in ordered_ids:
        if gid not in current or gid not in new_assignment:
            continue
        if gid in explicit_new:
            continue
        from_t = current[gid]
        to_t = new_assignment[gid]
        if from_t == to_t:
            continue

        g = guest_by_id.get(gid)
        name = _safe_display_name(g.name, gid, max_len=60) if g is not None else gid
        is_frozen = gid in frozen_set
        move_reason = _build_specific_move_reason(
            guest=g,
            gid=gid,
            from_t=from_t,
            to_t=to_t,
            is_frozen=is_frozen,
            arriving_at_from=arriving_by_table.get(from_t, []),
            incoming_moved_at_from=incoming_moved_by_table.get(from_t, []),
            from_table=table_by_id.get(from_t),
            config=config,
            fallback_reasons=reasons,
        )

        moved_guests.append(
            GuestMove(
                guest_id=gid,
                name=name,
                from_table=from_t,
                to_table=to_t,
                is_new=False,
                reason=move_reason,
            )
        )
        if is_frozen:
            frozen_moved_count += 1

    return RippleDiff(
        added_guests=added_guests,
        moved_guests=moved_guests,
        moved_count=len(moved_guests),
        frozen_moved_count=frozen_moved_count,
        frozen_count=len(frozen_set),
    )


def materialize_plan(
    compact: CompactPlanResult,
    guests: list[Guest],
    tables: list[Table],
    venue: Venue,
    config: SolverConfig = DEFAULT_CONFIG,
    current_assignment: dict[str, str] | None = None,
    frozen_ids: Iterable[str] | None = None,
    new_guest_ids: Iterable[str] | None = None,
    violations: list[Violation] | None = None,
) -> PlanResult:
    """Convert a CompactPlanResult into a full PlanResult with reasons and optional diff."""
    if len(compact.table_indices) != len(guests):
        raise ValueError(
            f"table_indices length ({len(compact.table_indices)}) != guests length ({len(guests)})"
        )
    num_tables = len(tables)
    assignment: dict[str, str] = {}
    for g, tidx in zip(guests, compact.table_indices):
        if tidx < 0 or tidx >= num_tables:
            raise ValueError(
                f"Table index {tidx} out of range [0, {num_tables}) for guest {g.id!r}"
            )
        assignment[g.id] = tables[tidx].id

    reasons = build_reasons(
        guests=guests,
        tables=tables,
        venue=venue,
        assignment=assignment,
        config=config,
        baseline_assignment=current_assignment,
        frozen_ids=frozen_ids,
    )

    diff: RippleDiff | None = None
    if current_assignment is not None or new_guest_ids is not None:
        eff_tables = _effective_tables(tables, venue, config)
        diff = compute_ripple_diff(
            guests=guests,
            current_assignment=current_assignment or {},
            new_assignment=assignment,
            frozen_ids=frozen_ids,
            new_guest_ids=new_guest_ids,
            reasons=reasons,
            tables=eff_tables,
            config=config,
        )

    if violations is not None:
        resolved_violations = list(violations)
    elif compact.hard_violations == 0:
        resolved_violations = []
    else:
        resolved_violations = _try_collect_violations(
            guests=guests,
            tables=tables,
            venue=venue,
            table_indices=compact.table_indices,
            config=config,
            frozen_ids=frozen_ids,
            current_assignment=current_assignment,
            flavor=compact.flavor,
        )

    return PlanResult(
        flavor=compact.flavor,
        flavor_label=compact.flavor_label,
        seed=compact.seed,
        assignment=assignment,
        reasons=reasons,
        violations=resolved_violations,
        hard_violations=compact.hard_violations,
        cost=compact.cost,
        elapsed_sec=compact.elapsed_sec,
        iterations=compact.iterations,
        diff=diff,
    )


def _try_collect_violations(
    guests: list[Guest],
    tables: list[Table],
    venue: Venue,
    table_indices: list[int],
    config: SolverConfig,
    frozen_ids: Iterable[str] | None,
    current_assignment: dict[str, str] | None,
    flavor: str,
) -> list[Violation]:
    try:
        from solver.cost import ProblemIndex, evaluate_full  # type: ignore
    except ImportError:
        return []
    try:
        eff_tables = _effective_tables(tables, venue, config)
        problem = ProblemIndex(
            guests=guests,
            tables=eff_tables,
            venue=venue,
            config=config,
            frozen_ids=list(frozen_ids) if frozen_ids is not None else None,
            baseline_assignment=current_assignment,
        )
        weights = config.effective_weights(flavor)
        _, _, viols = evaluate_full(problem, table_indices, weights)
        return viols
    except Exception:
        return []
