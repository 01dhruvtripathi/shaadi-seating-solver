"""Independent pure-stdlib seating plan verifier (B1-B6 oracle).

STRICTLY ZERO imports from ``solver/`` or ``backend/``.
Recomputes table warmth physics from raw (x, y) coordinates and verifies every
documented hard rule independently from scratch.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

# Documented defaults copied from solver/config.py (no import from solver/).
DEFAULT_WARMTH = {
    "heater_weight": 10.0,
    "door_weight": 6.0,
    "window_weight": 3.5,
    "warm_threshold": 0.45,
    "draughty_threshold": -0.25,
}
DEFAULT_RULES = {
    "elder_age_threshold": 70,
    "minor_age_threshold": 18,
    "max_wheelchairs_per_table": 2,
    "wheelchair_extra_seats": 1,
}


def _load_config(raw_config: dict[str, Any] | None) -> tuple[dict[str, float], dict[str, int]]:
    cfg = raw_config or {}
    warmth_raw = cfg.get("warmth") or {}
    warmth = {k: float(warmth_raw.get(k, v)) for k, v in DEFAULT_WARMTH.items()}
    rules = {
        "elder_age_threshold": int(cfg.get("elder_age_threshold", DEFAULT_RULES["elder_age_threshold"])),
        "minor_age_threshold": int(cfg.get("minor_age_threshold", DEFAULT_RULES["minor_age_threshold"])),
        "max_wheelchairs_per_table": int(
            cfg.get("max_wheelchairs_per_table", DEFAULT_RULES["max_wheelchairs_per_table"])
        ),
        "wheelchair_extra_seats": int(
            cfg.get("wheelchair_extra_seats", DEFAULT_RULES["wheelchair_extra_seats"])
        ),
    }
    return warmth, rules


def _fixture_weight(fixture: dict[str, Any], warmth_cfg: dict[str, float]) -> float:
    w = fixture.get("weight")
    if w is not None:
        return float(w)
    ftype = fixture["type"]
    if ftype == "heater":
        return warmth_cfg["heater_weight"]
    if ftype == "door":
        return warmth_cfg["door_weight"]
    if ftype == "window":
        return warmth_cfg["window_weight"]
    raise ValueError(f"Unknown fixture type: {ftype!r}")


def _compute_table_warmth(
    table: dict[str, Any],
    fixtures: list[dict[str, Any]],
    warmth_cfg: dict[str, float],
) -> tuple[float, str]:
    tx = float(table["x"])
    ty = float(table["y"])
    score = 0.0
    for fx in fixtures:
        if not fx.get("enabled", True):
            continue
        w = _fixture_weight(fx, warmth_cfg)
        dx = tx - float(fx["x"])
        dy = ty - float(fx["y"])
        contrib = w / (1.0 + dx * dx + dy * dy)
        if fx["type"] == "heater":
            score += contrib
        elif fx["type"] in ("door", "window"):
            score -= contrib
        else:
            raise ValueError(f"Unknown fixture type: {fx['type']!r}")
    if score >= warmth_cfg["warm_threshold"]:
        zone = "warm"
    elif score <= warmth_cfg["draughty_threshold"]:
        zone = "draughty"
    else:
        zone = "neutral"
    return score, zone


def _is_elder(guest: dict[str, Any], elder_age_threshold: int) -> bool:
    return bool(guest.get("is_elder", False)) or int(guest["age"]) >= elder_age_threshold


def _is_minor(guest: dict[str, Any], minor_age_threshold: int) -> bool:
    return bool(guest.get("is_minor", False)) or int(guest["age"]) < minor_age_threshold


def _can_be_guardian(guest: dict[str, Any], minor_age_threshold: int) -> bool:
    # Schema default: can_be_guardian=True, is_minor=False
    return (
        bool(guest.get("can_be_guardian", True))
        and int(guest["age"]) >= minor_age_threshold
        and not bool(guest.get("is_minor", False))
    )


def verify_plan(payload: dict[str, Any]) -> dict[str, Any]:
    venue = payload["venue"]
    fixtures: list[dict[str, Any]] = venue.get("fixtures", [])
    tables_list: list[dict[str, Any]] = payload["tables"]
    guests_list: list[dict[str, Any]] = payload["guests"]
    assignment: dict[str, str] = payload["assignment"]
    frozen_ids_in: list[str] = list(payload.get("frozen_ids") or [])
    baseline_assignment: dict[str, str] | None = payload.get("baseline_assignment")
    explicit_added_ids: list[str] | None = payload.get("added_guest_ids")

    warmth_cfg, rules = _load_config(payload.get("config"))
    elder_age = rules["elder_age_threshold"]
    minor_age = rules["minor_age_threshold"]
    max_wc = rules["max_wheelchairs_per_table"]
    wc_extra = rules["wheelchair_extra_seats"]

    violations: list[dict[str, Any]] = []

    def add_violation(kind: str, table_id: str | None, guest_ids: list[str], message: str) -> None:
        violations.append(
            {
                "kind": kind,
                "table_id": table_id,
                "guest_ids": list(guest_ids),
                "message": message,
            }
        )

    # Check duplicate table IDs / guest IDs in input
    tables: dict[str, dict[str, Any]] = {}
    dup_table_ids: list[str] = []
    for t in tables_list:
        tid = t["id"]
        if tid in tables:
            dup_table_ids.append(tid)
        tables[tid] = t
    if dup_table_ids:
        add_violation("duplicate_table_id", None, dup_table_ids, f"Duplicate table IDs: {dup_table_ids}")

    guests: dict[str, dict[str, Any]] = {}
    dup_guest_ids: list[str] = []
    for g in guests_list:
        gid = g["id"]
        if gid in guests:
            dup_guest_ids.append(gid)
        guests[gid] = g
    if dup_guest_ids:
        add_violation("duplicate_guest_id", None, dup_guest_ids, f"Duplicate guest IDs: {dup_guest_ids}")

    # Recompute warmth from raw coordinates for every table
    computed_warmth: dict[str, float] = {}
    computed_zone: dict[str, str] = {}
    warmth_mismatches: list[dict[str, Any]] = []
    for tid, t in tables.items():
        w_val, zone = _compute_table_warmth(t, fixtures, warmth_cfg)
        computed_warmth[tid] = w_val
        computed_zone[tid] = zone
        stored_w = t.get("warmth")
        stored_z = t.get("zone")
        if stored_w is not None and abs(float(stored_w) - w_val) > 1e-3:
            warmth_mismatches.append(
                {
                    "table_id": tid,
                    "computed_warmth": round(w_val, 6),
                    "stored_warmth": stored_w,
                    "computed_zone": zone,
                    "stored_zone": stored_z,
                }
            )
        elif stored_z is not None and stored_z != zone:
            warmth_mismatches.append(
                {
                    "table_id": tid,
                    "computed_warmth": round(w_val, 6),
                    "stored_warmth": stored_w,
                    "computed_zone": zone,
                    "stored_zone": stored_z,
                }
            )

    # 1. Total function check
    missing_guests = sorted(gid for gid in guests if gid not in assignment)
    extra_guests = sorted(gid for gid in assignment if gid not in guests)
    unknown_tables: list[dict[str, str]] = []
    for gid, tid in sorted(assignment.items()):
        if tid not in tables:
            unknown_tables.append({"guest_id": gid, "table_id": str(tid)})
    for gid in missing_guests:
        add_violation("missing_assignment", None, [gid], f"Guest {gid} missing from assignment")
    for gid in extra_guests:
        add_violation("extra_assignment", assignment.get(gid), [gid], f"Unknown guest {gid} in assignment")
    for item in unknown_tables:
        add_violation(
            "unknown_table",
            item["table_id"],
            [item["guest_id"]],
            f"Guest {item['guest_id']} assigned to unknown table {item['table_id']}",
        )

    # Group assigned valid guests by valid table
    table_guests: dict[str, list[dict[str, Any]]] = {tid: [] for tid in tables}
    for gid in sorted(guests):
        tid = assignment.get(gid)
        if tid is not None and tid in tables:
            table_guests[tid].append(guests[gid])

    # 2. Capacity, wheelchair, elder draughty, minor guardian checks
    per_table_wc_counts: dict[str, int] = {}
    over_limit_tables: list[dict[str, Any]] = []
    inaccessible_wc: list[dict[str, Any]] = []
    wheelchair_guests_detail: list[dict[str, Any]] = []

    for tid in sorted(tables):
        t = tables[tid]
        seated = table_guests[tid]
        wc_here = [g for g in seated if bool(g.get("wheelchair", False))]
        wc_count = len(wc_here)
        if wc_count > 0:
            per_table_wc_counts[tid] = wc_count
        cap = int(t["capacity"])
        used_seats = len(seated) + wc_count * wc_extra
        if used_seats > cap:
            overflow = used_seats - cap
            add_violation(
                "capacity",
                tid,
                [g["id"] for g in seated],
                f"Table {tid} uses {used_seats} seat-equivalents > capacity {cap} (overflow {overflow})",
            )

        accessible = bool(t.get("accessible", False))
        for g in wc_here:
            wheelchair_guests_detail.append(
                {
                    "id": g["id"],
                    "name": g["name"],
                    "table_id": tid,
                    "accessible": accessible,
                    "table_wc_count": wc_count,
                }
            )
            if not accessible:
                inaccessible_wc.append({"id": g["id"], "name": g["name"], "table_id": tid})
                add_violation(
                    "wheelchair_inaccessible",
                    tid,
                    [g["id"]],
                    f"Wheelchair guest {g['id']} ({g['name']}) at non-accessible table {tid}",
                )

        if wc_count > max_wc:
            over_limit_tables.append({"table_id": tid, "wc_count": wc_count, "max_wc": max_wc})
            add_violation(
                "wheelchair_over_limit",
                tid,
                [g["id"] for g in wc_here],
                f"Table {tid} has {wc_count} wheelchair guests > max {max_wc}",
            )

        if computed_zone[tid] == "draughty":
            for g in seated:
                if _is_elder(g, elder_age):
                    add_violation(
                        "elder_draughty",
                        tid,
                        [g["id"]],
                        f"Elder {g['id']} ({g['name']}, age {g['age']}) at draughty table {tid} (warmth={computed_warmth[tid]:.4f})",
                    )

        has_guardian = any(_can_be_guardian(g, minor_age) for g in seated)
        if not has_guardian:
            for g in seated:
                if _is_minor(g, minor_age):
                    add_violation(
                        "minor_without_guardian",
                        tid,
                        [g["id"]],
                        f"Minor {g['id']} ({g['name']}, age {g['age']}) at table {tid} with no adult guardian",
                    )

    # 3. Symmetric deduped feud pairs
    feud_pairs_set: set[tuple[str, str]] = set()
    self_feuds: list[str] = []
    for gid, g in guests.items():
        for fid in g.get("feud_ids") or []:
            if fid == gid:
                self_feuds.append(gid)
                continue
            pair = (gid, fid) if gid < fid else (fid, gid)
            feud_pairs_set.add(pair)
    for gid in sorted(set(self_feuds)):
        add_violation("self_feud", assignment.get(gid), [gid], f"Guest {gid} lists self as feud")

    all_feud_pairs_detail: list[dict[str, Any]] = []
    for a, b in sorted(feud_pairs_set):
        ta = assignment.get(a)
        tb = assignment.get(b)
        ga = guests.get(a)
        gb = guests.get(b)
        same = ta is not None and tb is not None and ta == tb
        all_feud_pairs_detail.append(
            {
                "pair": [a, b],
                "names": [
                    ga["name"] if ga else f"<missing:{a}>",
                    gb["name"] if gb else f"<missing:{b}>",
                ],
                "tables": [ta, tb],
                "same_table": same,
            }
        )
        if same:
            add_violation(
                "feud",
                ta,
                [a, b],
                f"Feuding guests {a} and {b} both at table {ta}",
            )

    # 4. Frozen/locked guests unchanged from baseline_assignment
    frozen_set = set(frozen_ids_in) | {gid for gid, g in guests.items() if bool(g.get("frozen", False))}
    frozen_moved_ids: list[str] = []
    if baseline_assignment is not None:
        for gid in sorted(frozen_set):
            if gid not in baseline_assignment:
                continue
            prev_t = baseline_assignment[gid]
            curr_t = assignment.get(gid)
            if curr_t != prev_t:
                frozen_moved_ids.append(gid)
                add_violation(
                    "frozen_moved",
                    curr_t,
                    [gid],
                    f"Frozen guest {gid} moved from {prev_t} to {curr_t}",
                )

    # Count by kind
    by_kind: dict[str, int] = defaultdict(int)
    for v in violations:
        by_kind[v["kind"]] += 1

    # B1: Guest & seat totals
    total_guests = len(guests)
    total_wc = sum(1 for g in guests.values() if bool(g.get("wheelchair", False)))
    total_seat_equiv = total_guests + total_wc * wc_extra
    total_cap = sum(int(t["capacity"]) for t in tables.values())
    b1 = {
        "guest_count": total_guests,
        "equals_400": total_guests == 400,
        "equals_405": total_guests == 405,
        "table_count": len(tables),
        "total_table_capacity": total_cap,
        "wheelchair_count": total_wc,
        "wheelchair_extra_seats": total_wc * wc_extra,
        "total_seat_equivalents": total_seat_equiv,
        "free_seat_equivalents": total_cap - total_seat_equiv,
        "missing_assignments": missing_guests,
        "extra_assignments": extra_guests,
        "unknown_tables": unknown_tables,
    }

    # B2: Grandparents / elders & warmth zones
    warm_table_ids = sorted(tid for tid, z in computed_zone.items() if z == "warm")
    neutral_table_ids = sorted(tid for tid, z in computed_zone.items() if z == "neutral")
    draughty_table_ids = sorted(tid for tid, z in computed_zone.items() if z == "draughty")
    warm_seat_capacity = sum(int(tables[tid]["capacity"]) for tid in warm_table_ids)

    elders_detail: list[dict[str, Any]] = []
    elders_warm = 0
    elders_neutral = 0
    elders_draughty = 0
    for gid in sorted(guests):
        g = guests[gid]
        if not _is_elder(g, elder_age):
            continue
        tid = assignment.get(gid)
        w_val = computed_warmth.get(tid) if tid in computed_warmth else None
        zone = computed_zone.get(tid) if tid in computed_zone else None
        if zone == "warm":
            elders_warm += 1
        elif zone == "neutral":
            elders_neutral += 1
        elif zone == "draughty":
            elders_draughty += 1
        t = tables.get(tid) if tid else None
        elders_detail.append(
            {
                "id": gid,
                "name": g["name"],
                "age": int(g["age"]),
                "family_id": g["family_id"],
                "is_late_rsvp": bool(g.get("is_late_rsvp", False)),
                "table_id": tid,
                "table_label": t.get("label", "") if t else "",
                "warmth": round(w_val, 4) if w_val is not None else None,
                "zone": zone,
                "stored_warmth": t.get("warmth") if t else None,
                "stored_zone": t.get("zone") if t else None,
            }
        )

    b2 = {
        "elders_count": len(elders_detail),
        "elders_warm_count": elders_warm,
        "elders_neutral_count": elders_neutral,
        "elders_draughty_count": elders_draughty,
        "elders_non_draughty_count": elders_warm + elders_neutral,
        "warm_tables": [
            {
                "id": tid,
                "label": tables[tid].get("label", ""),
                "x": tables[tid]["x"],
                "y": tables[tid]["y"],
                "capacity": int(tables[tid]["capacity"]),
                "warmth": round(computed_warmth[tid], 4),
                "stored_warmth": tables[tid].get("warmth"),
                "zone": computed_zone[tid],
            }
            for tid in warm_table_ids
        ],
        "warm_table_count": len(warm_table_ids),
        "warm_seat_capacity": warm_seat_capacity,
        "neutral_table_ids": neutral_table_ids,
        "draughty_table_ids": draughty_table_ids,
        "warmth_thresholds": {
            "warm_ge": warmth_cfg["warm_threshold"],
            "draughty_le": warmth_cfg["draughty_threshold"],
        },
        "warmth_mismatches_vs_stored": warmth_mismatches,
        "elders": elders_detail,
    }

    # B3: Wheelchairs
    accessible_tables = sorted(tid for tid, t in tables.items() if bool(t.get("accessible", False)))
    b3 = {
        "wheelchair_count": total_wc,
        "accessible_tables": accessible_tables,
        "accessible_seat_capacity": sum(int(tables[tid]["capacity"]) for tid in accessible_tables),
        "max_wheelchairs_per_table": max_wc,
        "per_table_wc_counts": dict(sorted(per_table_wc_counts.items())),
        "inaccessible_count": len(inaccessible_wc),
        "over_limit_tables": over_limit_tables,
        "total_guests": total_guests,
        "wheelchair_extra_seat_equivalents": total_wc * wc_extra,
        "total_seat_equivalents": total_seat_equiv,
        "total_table_capacity": total_cap,
        "seat_accounting_ok": total_seat_equiv <= total_cap
        and sum(
            len(table_guests[tid]) + sum(1 for g in table_guests[tid] if bool(g.get("wheelchair", False))) * wc_extra
            for tid in tables
        )
        == total_seat_equiv
        and len(missing_guests) == 0,
        "wheelchair_guests": sorted(wheelchair_guests_detail, key=lambda x: x["id"]),
    }

    # B4: Feuding uncles + all feud pairs
    uncle_pairs = [
        p
        for p in all_feud_pairs_detail
        if ("Chacha" in p["names"][0] or "Ramesh Sharma" in p["names"][0] or "Mama" in p["names"][1] or "Suresh Verma" in p["names"][1])
        or (p["pair"] == ["G001", "G003"])
    ]
    b4 = {
        "total_feud_pairs": len(all_feud_pairs_detail),
        "separated_count": sum(1 for p in all_feud_pairs_detail if not p["same_table"]),
        "clashing_count": sum(1 for p in all_feud_pairs_detail if p["same_table"]),
        "feuding_uncles": uncle_pairs,
        "all_feud_pairs": all_feud_pairs_detail,
    }

    # B5: Elders at warm tables vs total warm seats (scarcity ratio)
    warm_table_total_guests = sum(len(table_guests[tid]) for tid in warm_table_ids)
    warm_table_seat_equiv = sum(
        len(table_guests[tid]) + sum(1 for g in table_guests[tid] if bool(g.get("wheelchair", False))) * wc_extra
        for tid in warm_table_ids
    )
    elders_missing_warm = [e for e in elders_detail if e["zone"] != "warm"]
    b5 = {
        "elders_at_warm_tables": elders_warm,
        "elders_total": len(elders_detail),
        "warm_tables_count": len(warm_table_ids),
        "warm_seat_capacity": warm_seat_capacity,
        "scarcity_ratio_elders_to_warm_seats": (
            round(len(elders_detail) / warm_seat_capacity, 4) if warm_seat_capacity > 0 else None
        ),
        "all_elders_fit_in_warm_seats": len(elders_detail) <= warm_seat_capacity,
        "warm_table_total_guests": warm_table_total_guests,
        "warm_table_seat_equivalents": warm_table_seat_equiv,
        "warm_table_utilization_ratio": (
            round(warm_table_seat_equiv / warm_seat_capacity, 4) if warm_seat_capacity > 0 else None
        ),
        "elders_missing_warm_table": elders_missing_warm,
    }

    # B6: Repair diff (when baseline_assignment provided)
    b6: dict[str, Any] | None = None
    if baseline_assignment is not None:
        if explicit_added_ids is not None:
            added_ids = sorted(explicit_added_ids)
        else:
            added_ids = sorted(gid for gid in guests if gid not in baseline_assignment)
        added_detail = []
        for gid in added_ids:
            g = guests.get(gid)
            tid = assignment.get(gid)
            added_detail.append(
                {
                    "id": gid,
                    "name": g["name"] if g else None,
                    "age": int(g["age"]) if g else None,
                    "family_id": g["family_id"] if g else None,
                    "is_elder": _is_elder(g, elder_age) if g else None,
                    "is_minor": _is_minor(g, minor_age) if g else None,
                    "table_id": tid,
                    "warmth": round(computed_warmth[tid], 4) if tid in computed_warmth else None,
                    "zone": computed_zone.get(tid) if tid in computed_zone else None,
                }
            )
        moved_existing = []
        for gid in sorted(set(baseline_assignment) & set(guests)):
            prev_t = baseline_assignment[gid]
            curr_t = assignment.get(gid)
            if curr_t != prev_t:
                moved_existing.append(
                    {
                        "id": gid,
                        "name": guests[gid]["name"],
                        "from_table": prev_t,
                        "to_table": curr_t,
                        "is_frozen": gid in frozen_set,
                    }
                )
        b6 = {
            "added_count": len(added_ids),
            "added_guest_ids": added_ids,
            "added_guests": added_detail,
            "moved_count": len(moved_existing),
            "moved_existing_guests": moved_existing,
            "frozen_count": len(frozen_set & set(baseline_assignment)),
            "frozen_moved_count": len(frozen_moved_ids),
            "frozen_moved_ids": frozen_moved_ids,
            "total_violations": len(violations),
            "rules_broken_by_kind": dict(sorted(by_kind.items())),
        }

    return {
        "label": payload.get("label", ""),
        "ok": len(violations) == 0,
        "total_violations": len(violations),
        "by_kind": dict(sorted(by_kind.items())),
        "violations": violations,
        "summary_b1_b6": {
            "b1": b1,
            "b2": b2,
            "b3": b3,
            "b4": b4,
            "b5": b5,
            "b6": b6,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Independent pure-stdlib seating plan verifier (ZERO solver/backend imports)."
    )
    parser.add_argument("input", nargs="?", default="-", help="Input JSON path or '-' for stdin")
    parser.add_argument("--input", dest="input_opt", default=None, help="Input JSON path")
    parser.add_argument("--compact", action="store_true", help="Emit single-line JSON")
    args = parser.parse_args(argv)

    source = args.input_opt if args.input_opt is not None else args.input
    if source == "-":
        raw = sys.stdin.read()
    else:
        raw = Path(source).read_text(encoding="utf-8")
    payload = json.loads(raw)
    report = verify_plan(payload)
    if args.compact:
        print(json.dumps(report, ensure_ascii=False))
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
