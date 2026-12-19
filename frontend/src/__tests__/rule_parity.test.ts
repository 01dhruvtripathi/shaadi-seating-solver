import { describe, expect, it } from "vitest";
import fixtureData from "../../../tests/fixtures/rule_check_vectors.json";
import type { Guest, Table } from "../types";
import {
  checkMove,
  countHardViolationUnits,
  evaluateViolations,
  type RuleViolation,
} from "../utils/ruleCheck";

interface VectorEntry {
  g: string;
  f: string;
  t: string;
  d: number;
  v: Array<[string, string | null, string[]]>;
  r?: number;
}

interface VectorFixture {
  seed: number;
  mode: string;
  tables: Table[];
  guests: Guest[];
  frozen_ids: string[];
  baseline_assignment: Record<string, string>;
  vectors: VectorEntry[];
}

function normalizeViolations(list: RuleViolation[]): string[] {
  return list
    .map((v) => `${v.kind}|${v.table_id ?? ""}|${[...v.guest_ids].sort().join(",")}`)
    .sort();
}

function normalizeExpected(list: VectorEntry["v"]): string[] {
  return list
    .map(([kind, tableId, guestIds]) => `${kind}|${tableId ?? ""}|${[...guestIds].sort().join(",")}`)
    .sort();
}

describe("ruleCheck 1,000-move parity vs Python solver/cost.py", () => {
  const fixture = fixtureData as unknown as VectorFixture;

  it("matches all 1,000 sequential/reset move checks with 0 mismatches", () => {
    expect(fixture.vectors).toHaveLength(1000);
    const frozenSet = new Set(fixture.frozen_ids);
    const baseline = fixture.baseline_assignment;
    let current: Record<string, string> = { ...baseline };
    let mismatches = 0;
    const sampleDiffs: string[] = [];

    for (let idx = 0; idx < fixture.vectors.length; idx++) {
      const vec = fixture.vectors[idx];
      if (vec.r === 1) {
        current = { ...baseline };
      }

      const beforeViolations = evaluateViolations(
        fixture.guests,
        fixture.tables,
        current,
        frozenSet,
        baseline,
      );
      const beforeUnits = countHardViolationUnits(beforeViolations);

      const moveCheck = checkMove(
        fixture.guests,
        fixture.tables,
        current,
        vec.g,
        vec.t,
        frozenSet,
        baseline,
      );

      const next: Record<string, string> = { ...current, [vec.g]: vec.t };
      const afterViolations = evaluateViolations(
        fixture.guests,
        fixture.tables,
        next,
        frozenSet,
        baseline,
      );
      const afterUnits = countHardViolationUnits(afterViolations);
      const actualDelta = afterUnits - beforeUnits;

      const actualNorm = normalizeViolations(afterViolations);
      const checkMoveNorm = normalizeViolations(moveCheck.violations);
      const expectedNorm = normalizeExpected(vec.v);

      const deltaOk = actualDelta === vec.d;
      const setOk = JSON.stringify(actualNorm) === JSON.stringify(expectedNorm);
      const checkOk = JSON.stringify(checkMoveNorm) === JSON.stringify(expectedNorm);

      if (!deltaOk || !setOk || !checkOk) {
        mismatches += 1;
        if (sampleDiffs.length < 5) {
          sampleDiffs.push(
            `vec[${idx}] g=${vec.g} ${vec.f}->${vec.t} delta=${actualDelta}(exp ${vec.d}) actual=${JSON.stringify(actualNorm)} exp=${JSON.stringify(expectedNorm)} checkMove=${JSON.stringify(checkMoveNorm)}`,
          );
        }
      }

      current = next;
    }

    if (mismatches > 0) {
      console.error(`[rule-parity] mismatches=${mismatches}`, sampleDiffs);
    }
    expect(mismatches, sampleDiffs.join("\n")).toBe(0);
  });
});
