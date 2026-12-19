import type { Guest, Table } from "../types";
import { countHardViolationUnits, evaluateViolations, getGuestSeatLoad, isElderGuest } from "./ruleCheck";

export interface SeatingMetrics {
  rulesBroken: number;
  eldersDraughty: number;
  eldersWarm: number;
  familiesSplit: number;
  wcMisplacements: number;
  minorsWithoutGuardian: number;
  feuds: number;
  capacityOverflow: number;
}

export interface ComparisonSummary {
  naiveAssignment: Record<string, string>;
  naive: SeatingMetrics;
  solver: SeatingMetrics;
}

/**
 * Simple human list-order baseline: fills tables sequentially in guest-list order
 * without checking feuds, warmth zones, wheelchair access, or minor guardians.
 */
export function buildNaiveAssignment(guests: Guest[], tables: Table[]): Record<string, string> {
  const assignment: Record<string, string> = {};
  if (tables.length === 0) return assignment;

  const loads = tables.map(() => 0);
  let cursor = 0;

  for (const guest of guests) {
    const need = getGuestSeatLoad(guest);
    let placedIdx = -1;

    for (let i = cursor; i < tables.length; i++) {
      if (loads[i] + need <= tables[i].capacity) {
        placedIdx = i;
        break;
      }
    }
    if (placedIdx === -1) {
      for (let i = 0; i < cursor; i++) {
        if (loads[i] + need <= tables[i].capacity) {
          placedIdx = i;
          break;
        }
      }
    }
    if (placedIdx === -1) {
      placedIdx = tables.length - 1;
    }

    assignment[guest.id] = tables[placedIdx].id;
    loads[placedIdx] += need;
    cursor = placedIdx;
  }

  return assignment;
}

export function computeSeatingMetrics(
  guests: Guest[],
  tables: Table[],
  assignment: Record<string, string>,
  frozenIds?: Iterable<string>,
): SeatingMetrics {
  const violations = evaluateViolations(guests, tables, assignment, frozenIds, undefined, "en");
  const tableById = new Map<string, Table>(tables.map((tb) => [tb.id, tb]));

  let eldersDraughty = 0;
  let wcMisplacements = 0;
  let minorsWithoutGuardian = 0;
  let feuds = 0;
  let capacityOverflow = 0;

  for (const v of violations) {
    if (v.kind === "elder_draughty") eldersDraughty += v.units;
    else if (v.kind === "wheelchair_inaccessible" || v.kind === "wheelchair_over_limit") wcMisplacements += v.units;
    else if (v.kind === "minor_without_guardian") minorsWithoutGuardian += v.units;
    else if (v.kind === "feud") feuds += v.units;
    else if (v.kind === "capacity") capacityOverflow += v.units;
  }

  let eldersWarm = 0;
  const familyTables = new Map<string, Set<string>>();
  for (const g of guests) {
    const tid = assignment[g.id];
    if (!tid) continue;
    if (isElderGuest(g) && tableById.get(tid)?.zone === "warm") {
      eldersWarm += 1;
    }
    if (g.family_id) {
      let set = familyTables.get(g.family_id);
      if (!set) {
        set = new Set();
        familyTables.set(g.family_id, set);
      }
      set.add(tid);
    }
  }

  let familiesSplit = 0;
  for (const set of familyTables.values()) {
    if (set.size > 1) familiesSplit += 1;
  }

  return {
    rulesBroken: countHardViolationUnits(violations),
    eldersDraughty,
    eldersWarm,
    familiesSplit,
    wcMisplacements,
    minorsWithoutGuardian,
    feuds,
    capacityOverflow,
  };
}

export function compareWithNaive(
  guests: Guest[],
  tables: Table[],
  solverAssignment: Record<string, string>,
  frozenIds?: Iterable<string>,
): ComparisonSummary {
  const naiveAssignment = buildNaiveAssignment(guests, tables);
  return {
    naiveAssignment,
    naive: computeSeatingMetrics(guests, tables, naiveAssignment),
    solver: computeSeatingMetrics(guests, tables, solverAssignment, frozenIds),
  };
}
