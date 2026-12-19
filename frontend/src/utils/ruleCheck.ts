import { t, type Lang } from "../i18n";
import type { Guest, Table, Violation } from "../types";

export const MAX_WHEELCHAIRS_PER_TABLE = 2;
export const WHEELCHAIR_EXTRA_SEATS = 1;
export const ELDER_AGE_THRESHOLD = 70;
export const MINOR_AGE_THRESHOLD = 18;
export const MAX_HISTORY_STEPS = 20;

export interface RuleViolation extends Violation {
  /** Solver-parity hard violation unit count for this record. */
  units: number;
  /** Warm, jargon-free explanation for hosts. */
  plainReason: string;
}

export interface MoveCheckResult {
  allowed: boolean;
  violations: RuleViolation[];
  newViolations: RuleViolation[];
  plainReasons: string[];
  movedGuestName: string;
  fromTable: string | null;
  toTable: string;
}

export interface RepairShiftHint {
  guestId: string;
  name: string;
  fromTable: string;
  reason: string;
}

export interface RepairPreviewHint {
  estimatedMoves: number;
  likelyShifts: RepairShiftHint[];
  suggestedTables: string[];
  warning: string | null;
}

export function isElderGuest(guest: Guest): boolean {
  return Boolean(guest.is_elder || guest.age >= ELDER_AGE_THRESHOLD);
}

export function isMinorGuest(guest: Guest): boolean {
  return Boolean(guest.is_minor || guest.age < MINOR_AGE_THRESHOLD);
}

export function isGuardianGuest(guest: Guest): boolean {
  // Match solver/models.py: can_be_guardian defaults to true when age >= 18
  if (isMinorGuest(guest) || guest.age < MINOR_AGE_THRESHOLD) return false;
  return guest.can_be_guardian ?? true;
}

export function getGuestSeatLoad(guest: Guest): number {
  return guest.wheelchair ? 1 + WHEELCHAIR_EXTRA_SEATS : 1;
}

function tableLabel(table: Table | undefined, fallbackId: string): string {
  if (!table) return fallbackId;
  return table.label || table.id;
}

function toSet(ids?: Iterable<string> | null): Set<string> {
  if (!ids) return new Set();
  return ids instanceof Set ? ids : new Set(ids);
}

function getFeudPairs(guests: Guest[]): Array<[number, number]> {
  const idToIdx = new Map<string, number>();
  for (let i = 0; i < guests.length; i++) {
    idToIdx.set(guests[i].id, i);
  }
  const seen = new Set<string>();
  const pairs: Array<[number, number]> = [];
  for (let i = 0; i < guests.length; i++) {
    const feuds = guests[i].feud_ids;
    if (!feuds || feuds.length === 0) continue;
    for (const otherId of feuds) {
      const j = idToIdx.get(otherId);
      if (j === undefined || j === i) continue;
      const u = i < j ? i : j;
      const v = i < j ? j : i;
      const key = `${u}:${v}`;
      if (!seen.has(key)) {
        seen.add(key);
        pairs.push([u, v]);
      }
    }
  }
  pairs.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  return pairs;
}

export function getTableSeatLoad(
  tableId: string,
  guests: Guest[],
  assignment: Record<string, string>,
): { guestCount: number; wcCount: number; seatLoad: number } {
  let guestCount = 0;
  let wcCount = 0;
  for (const g of guests) {
    if (assignment[g.id] === tableId) {
      guestCount += 1;
      if (g.wheelchair) wcCount += 1;
    }
  }
  return {
    guestCount,
    wcCount,
    seatLoad: guestCount + wcCount * WHEELCHAIR_EXTRA_SEATS,
  };
}

export function countHardViolationUnits(violations: RuleViolation[]): number {
  let total = 0;
  for (const v of violations) total += v.units;
  return total;
}

/**
 * Exact TypeScript parity port of solver/cost.py hard constraints
 * (_collect_violations_from_assignment + hard_violations_count).
 */
export function evaluateViolations(
  guests: Guest[],
  tables: Table[],
  assignment: Record<string, string>,
  frozenIds?: Iterable<string>,
  baselineAssignment?: Record<string, string>,
  lang: Lang = "en",
): RuleViolation[] {
  const frozenSet = toSet(frozenIds);
  const tableById = new Map<string, Table>();
  const atTable = new Map<string, number[]>();
  for (const tbl of tables) {
    tableById.set(tbl.id, tbl);
    atTable.set(tbl.id, []);
  }

  for (let i = 0; i < guests.length; i++) {
    const tid = assignment[guests[i].id];
    const bucket = tid !== undefined ? atTable.get(tid) : undefined;
    if (bucket) bucket.push(i);
  }

  const violations: RuleViolation[] = [];

  for (const tbl of tables) {
    const members = atTable.get(tbl.id);
    if (!members || members.length === 0) continue;
    const tLabel = tableLabel(tbl, tbl.id);

    const wcMembers: number[] = [];
    for (const gi of members) {
      if (guests[gi].wheelchair) wcMembers.push(gi);
    }

    const load = members.length + wcMembers.length * WHEELCHAIR_EXTRA_SEATS;
    if (load > tbl.capacity) {
      const overflow = load - tbl.capacity;
      violations.push({
        kind: "capacity",
        table_id: tbl.id,
        guest_ids: members.map((gi) => guests[gi].id),
        message: `Table ${tbl.id} load ${load}/${tbl.capacity} exceeds capacity by ${overflow} seat-equivalents`,
        units: overflow,
        plainReason: t(lang, "rules.capacityFull", {
          table: tLabel,
          used: Math.min(load, tbl.capacity),
          cap: tbl.capacity,
        }),
      });
    }

    if (wcMembers.length > 0 && !tbl.accessible) {
      for (const gi of wcMembers) {
        const g = guests[gi];
        violations.push({
          kind: "wheelchair_inaccessible",
          table_id: tbl.id,
          guest_ids: [g.id],
          message: `${g.name} requires an accessible table but is at ${tbl.id}`,
          units: 1,
          plainReason: t(lang, "rules.wcInaccessible", { table: tLabel }),
        });
      }
    }

    if (wcMembers.length > MAX_WHEELCHAIRS_PER_TABLE) {
      violations.push({
        kind: "wheelchair_over_limit",
        table_id: tbl.id,
        guest_ids: wcMembers.map((gi) => guests[gi].id),
        message: `Table ${tbl.id} has ${wcMembers.length} wheelchair users (max ${MAX_WHEELCHAIRS_PER_TABLE})`,
        units: wcMembers.length - MAX_WHEELCHAIRS_PER_TABLE,
        plainReason: t(lang, "rules.wcOverLimit", {
          table: tLabel,
          count: MAX_WHEELCHAIRS_PER_TABLE,
          max: MAX_WHEELCHAIRS_PER_TABLE,
        }),
      });
    }

    if (tbl.zone === "draughty") {
      for (const gi of members) {
        const g = guests[gi];
        if (isElderGuest(g)) {
          violations.push({
            kind: "elder_draughty",
            table_id: tbl.id,
            guest_ids: [g.id],
            message: `Elder ${g.name} (age ${g.age}) is seated at draughty table ${tbl.id}`,
            units: 1,
            plainReason: t(lang, "rules.elderDraughty", {
              table: tLabel,
              name: g.name,
            }),
          });
        }
      }
    }

    const minorIndices: number[] = [];
    let hasGuardian = false;
    for (const gi of members) {
      const g = guests[gi];
      if (isMinorGuest(g)) minorIndices.push(gi);
      if (isGuardianGuest(g)) hasGuardian = true;
    }
    if (minorIndices.length > 0 && !hasGuardian) {
      violations.push({
        kind: "minor_without_guardian",
        table_id: tbl.id,
        guest_ids: minorIndices.map((gi) => guests[gi].id),
        message: `${minorIndices.length} minor(s) at ${tbl.id} without an adult guardian`,
        units: minorIndices.length,
        plainReason: t(lang, "rules.minorWithoutGuardian", { table: tLabel }),
      });
    }
  }

  for (const [u, v] of getFeudPairs(guests)) {
    const tu = assignment[guests[u].id];
    const tv = assignment[guests[v].id];
    if (tu !== undefined && tu === tv && tableById.has(tu)) {
      violations.push({
        kind: "feud",
        table_id: tu,
        guest_ids: [guests[u].id, guests[v].id],
        message: `Feuding guests ${guests[u].name} and ${guests[v].name} are both at ${tu}`,
        units: 1,
        plainReason: t(lang, "rules.feud", {
          nameA: guests[u].name,
          nameB: guests[v].name,
        }),
      });
    }
  }

  if (baselineAssignment) {
    for (const g of guests) {
      const isFrozen = Boolean(g.frozen || frozenSet.has(g.id));
      if (!isFrozen) continue;
      const baseTid = baselineAssignment[g.id];
      const curTid = assignment[g.id];
      if (
        baseTid !== undefined &&
        curTid !== undefined &&
        tableById.has(baseTid) &&
        tableById.has(curTid) &&
        curTid !== baseTid
      ) {
        violations.push({
          kind: "frozen_moved",
          table_id: curTid,
          guest_ids: [g.id],
          message: `Frozen guest ${g.name} moved from ${baseTid} to ${curTid}`,
          units: 1,
          plainReason: t(lang, "rules.frozenMoved", { name: g.name }),
        });
      }
    }
  }

  return violations;
}

function violationKey(v: RuleViolation): string {
  if (
    v.kind === "capacity" ||
    v.kind === "wheelchair_over_limit" ||
    v.kind === "minor_without_guardian"
  ) {
    return `${v.kind}|${v.table_id ?? ""}`;
  }
  const sortedIds = [...v.guest_ids].sort().join(",");
  return `${v.kind}|${v.table_id ?? ""}|${sortedIds}`;
}

/**
 * Evaluate a proposed single-guest drag/move and explain any newly broken rules
 * in warm, plain language.
 */
export function checkMove(
  guests: Guest[],
  tables: Table[],
  assignment: Record<string, string>,
  guestId: string,
  targetTableId: string,
  frozenIds?: Iterable<string>,
  baselineAssignment?: Record<string, string>,
  lang: Lang = "en",
): MoveCheckResult {
  const guest = guests.find((g) => g.id === guestId);
  const fromTable = assignment[guestId] ?? null;
  if (!guest) {
    return {
      allowed: false,
      violations: [],
      newViolations: [],
      plainReasons: [t(lang, "rules.guestNotFound")],
      movedGuestName: guestId,
      fromTable,
      toTable: targetTableId,
    };
  }

  const targetTable = tables.find((tbl) => tbl.id === targetTableId);
  if (!targetTable) {
    return {
      allowed: false,
      violations: [],
      newViolations: [],
      plainReasons: [t(lang, "rules.tableNotFound")],
      movedGuestName: guest.name,
      fromTable,
      toTable: targetTableId,
    };
  }

  const effectiveBaseline =
    baselineAssignment !== undefined ? baselineAssignment : assignment;

  if (fromTable === targetTableId) {
    const cur = evaluateViolations(
      guests,
      tables,
      assignment,
      frozenIds,
      effectiveBaseline,
      lang,
    );
    return {
      allowed: true,
      violations: cur,
      newViolations: [],
      plainReasons: [],
      movedGuestName: guest.name,
      fromTable,
      toTable: targetTableId,
    };
  }

  const beforeLoad = getTableSeatLoad(targetTableId, guests, assignment);
  const before = evaluateViolations(
    guests,
    tables,
    assignment,
    frozenIds,
    effectiveBaseline,
    lang,
  );
  const nextAssignment: Record<string, string> = {
    ...assignment,
    [guestId]: targetTableId,
  };
  const after = evaluateViolations(
    guests,
    tables,
    nextAssignment,
    frozenIds,
    effectiveBaseline,
    lang,
  );

  const beforeUnits = new Map<string, number>();
  for (const v of before) {
    const k = violationKey(v);
    beforeUnits.set(k, (beforeUnits.get(k) ?? 0) + v.units);
  }

  const newViolations: RuleViolation[] = [];
  const plainReasons: string[] = [];
  const seenReasons = new Set<string>();

  for (const v of after) {
    const k = violationKey(v);
    const prev = beforeUnits.get(k) ?? 0;
    if (v.units <= prev) continue;

    let reason = v.plainReason;
    if (v.kind === "capacity" && v.table_id === targetTableId) {
      const need = getGuestSeatLoad(guest);
      const tLabel = tableLabel(targetTable, targetTable.id);
      reason =
        need > 1 && beforeLoad.seatLoad < targetTable.capacity
          ? t(lang, "rules.capacityNeedsMore", {
              table: tLabel,
              used: beforeLoad.seatLoad,
              cap: targetTable.capacity,
              need,
            })
          : t(lang, "rules.capacityFull", {
              table: tLabel,
              used: beforeLoad.seatLoad,
              cap: targetTable.capacity,
            });
    }

    newViolations.push({ ...v, plainReason: reason });
    if (!seenReasons.has(reason)) {
      seenReasons.add(reason);
      plainReasons.push(reason);
    }
  }

  // Surface lock reason first so hosts immediately know why a card-printed guest can't move.
  newViolations.sort((a, b) => {
    const rank = (k: RuleViolation["kind"]) => (k === "frozen_moved" ? 0 : 1);
    return rank(a.kind) - rank(b.kind);
  });
  plainReasons.length = 0;
  seenReasons.clear();
  for (const nv of newViolations) {
    if (!seenReasons.has(nv.plainReason)) {
      seenReasons.add(nv.plainReason);
      plainReasons.push(nv.plainReason);
    }
  }

  return {
    allowed: newViolations.length === 0,
    violations: after,
    newViolations,
    plainReasons,
    movedGuestName: guest.name,
    fromTable,
    toTable: targetTableId,
  };
}

/**
 * Instant lightweight client-side preview for Late RSVP modal showing which
 * non-locked guests would likely shift before clicking Apply.
 */
export function previewRepairHint(
  guests: Guest[],
  tables: Table[],
  assignment: Record<string, string>,
  newGuests: Guest[],
  frozenIds?: Iterable<string>,
  lang: Lang = "en",
): RepairPreviewHint {
  if (newGuests.length === 0) {
    return {
      estimatedMoves: 0,
      likelyShifts: [],
      suggestedTables: [],
      warning: null,
    };
  }

  const frozenSet = toSet(frozenIds);
  const tableById = new Map(tables.map((tbl) => [tbl.id, tbl]));
  const totalCap = tables.reduce((acc, tbl) => acc + tbl.capacity, 0);
  const currentLoad = guests.reduce((acc, g) => acc + getGuestSeatLoad(g), 0);
  const newLoad = newGuests.reduce((acc, g) => acc + getGuestSeatLoad(g), 0);
  const shortage = currentLoad + newLoad - totalCap;

  const warning =
    shortage > 0
      ? t(lang, "rules.repairPreviewShortage", { short: shortage })
      : null;

  const needsWc = newGuests.filter((g) => Boolean(g.wheelchair)).length;
  const needsWarm = newGuests.some((g) => isElderGuest(g));

  const perTable = tables.map((tbl) => {
    const members = guests.filter((g) => assignment[g.id] === tbl.id);
    const wcCount = members.filter((g) => g.wheelchair).length;
    const seatLoad = members.length + wcCount * WHEELCHAIR_EXTRA_SEATS;
    const freeSeats = tbl.capacity - seatLoad;
    return { tbl, members, wcCount, seatLoad, freeSeats };
  });

  const candidates = perTable
    .filter(({ tbl, wcCount }) => {
      if (needsWc > 0 && (!tbl.accessible || wcCount + needsWc > MAX_WHEELCHAIRS_PER_TABLE)) {
        return false;
      }
      if (needsWarm && tbl.zone === "draughty") return false;
      return true;
    })
    .sort((a, b) => {
      if (needsWarm) {
        const zScore = (z: string) => (z === "warm" ? 2 : z === "neutral" ? 1 : 0);
        const zd = zScore(b.tbl.zone) - zScore(a.tbl.zone);
        if (zd !== 0) return zd;
      }
      const fd = b.freeSeats - a.freeSeats;
      if (fd !== 0) return fd;
      return b.tbl.warmth - a.tbl.warmth;
    });

  const target = candidates[0] ?? perTable[0];
  if (!target) {
    return {
      estimatedMoves: 0,
      likelyShifts: [],
      suggestedTables: [],
      warning,
    };
  }

  const tLabel = tableLabel(target.tbl, target.tbl.id);
  const deficit = newLoad - Math.max(0, target.freeSeats);
  if (deficit <= 0) {
    return {
      estimatedMoves: 0,
      likelyShifts: [],
      suggestedTables: [target.tbl.id],
      warning,
    };
  }

  const guardiansAtTarget = target.members.filter((g) => isGuardianGuest(g)).length;
  const hasMinorsAtTarget = target.members.some((g) => isMinorGuest(g));

  // Prefer shifting non-locked, non-elder, non-wheelchair, non-sole-guardian adults
  const movable = target.members
    .filter((g) => !g.frozen && !frozenSet.has(g.id))
    .filter((g) => {
      if (hasMinorsAtTarget && isGuardianGuest(g) && guardiansAtTarget <= 1) {
        return false;
      }
      return true;
    })
    .sort((a, b) => {
      const score = (g: Guest) =>
        (isElderGuest(g) ? 100 : 0) +
        (g.wheelchair ? 80 : 0) +
        (isMinorGuest(g) ? 60 : 0);
      return score(a) - score(b);
    });

  const reasonKey = needsWc > 0
    ? "rules.reasonWcRoom"
    : needsWarm
      ? "rules.reasonWarmRoom"
      : "rules.reasonCapRoom";

  const likelyShifts: RepairShiftHint[] = [];
  let freed = 0;
  for (const g of movable) {
    if (freed >= deficit) break;
    likelyShifts.push({
      guestId: g.id,
      name: g.name,
      fromTable: target.tbl.id,
      reason: t(lang, reasonKey, { table: tLabel }),
    });
    freed += getGuestSeatLoad(g);
  }

  const alt = perTable
    .filter((p) => p.tbl.id !== target.tbl.id && p.freeSeats > 0)
    .sort((a, b) => b.freeSeats - a.freeSeats)
    .slice(0, 2)
    .map((p) => tableById.get(p.tbl.id)?.id ?? p.tbl.id);

  return {
    estimatedMoves: Math.max(likelyShifts.length, deficit > 0 ? deficit : 0),
    likelyShifts,
    suggestedTables: [target.tbl.id, ...alt],
    warning,
  };
}

/**
 * Immutable bounded undo/redo history stack (default max 20 undo steps).
 */
export class HistoryStack<T> {
  readonly past: readonly T[];
  readonly present: T;
  readonly future: readonly T[];
  readonly maxSteps: number;

  constructor(
    present: T,
    maxSteps = MAX_HISTORY_STEPS,
    past: readonly T[] = [],
    future: readonly T[] = [],
  ) {
    this.present = present;
    this.maxSteps = Math.max(1, maxSteps);
    this.past = past;
    this.future = future;
  }

  get canUndo(): boolean {
    return this.past.length > 0;
  }

  get canRedo(): boolean {
    return this.future.length > 0;
  }

  push(nextState: T): HistoryStack<T> {
    const nextPast = [...this.past, this.present];
    const trimmed =
      nextPast.length > this.maxSteps
        ? nextPast.slice(nextPast.length - this.maxSteps)
        : nextPast;
    return new HistoryStack<T>(nextState, this.maxSteps, trimmed, []);
  }

  undo(): HistoryStack<T> {
    if (!this.canUndo) return this;
    const prev = this.past[this.past.length - 1];
    const nextPast = this.past.slice(0, -1);
    const nextFuture = [this.present, ...this.future];
    return new HistoryStack<T>(prev, this.maxSteps, nextPast, nextFuture);
  }

  redo(): HistoryStack<T> {
    if (!this.canRedo) return this;
    const next = this.future[0];
    const nextFuture = this.future.slice(1);
    const nextPast = [...this.past, this.present];
    const trimmed =
      nextPast.length > this.maxSteps
        ? nextPast.slice(nextPast.length - this.maxSteps)
        : nextPast;
    return new HistoryStack<T>(next, this.maxSteps, trimmed, nextFuture);
  }

  clear(initialState: T = this.present): HistoryStack<T> {
    return new HistoryStack<T>(initialState, this.maxSteps, [], []);
  }
}
