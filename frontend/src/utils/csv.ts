import type { Guest, PlanResult, Table } from "../types";

function escapeCsvCell(value: string | number | boolean | null | undefined): string {
  let str = value === null || value === undefined ? "" : String(value);
  if (typeof value === "string" && /^(?:[=+\-@\t\r\n]|\s+[=+\-@])/.test(str)) {
    str = `'${str}`;
  }
  if (/[",\r\n]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

export function buildSeatingCsv(
  guests: Guest[],
  tables: Table[],
  plan: PlanResult | null,
  frozenIds: Set<string>,
): string {
  const tablesById = new Map<string, Table>();
  for (const t of tables) {
    tablesById.set(t.id, t);
  }

  const headers = [
    "guest_id",
    "name",
    "family_id",
    "table_id",
    "table_zone",
    "age",
    "is_elder",
    "wheelchair",
    "side",
    "diet",
    "frozen",
    "reasons",
  ];

  const rows: string[] = [headers.join(",")];
  const sorted = [...guests].sort((a, b) => {
    const ta = plan?.assignment[a.id] ?? "ZZZ";
    const tb = plan?.assignment[b.id] ?? "ZZZ";
    if (ta !== tb) return ta.localeCompare(tb);
    return a.id.localeCompare(b.id);
  });

  for (const guest of sorted) {
    const tableId = plan?.assignment[guest.id] ?? "";
    const table = tableId ? tablesById.get(tableId) : undefined;
    const isFrozen = frozenIds.has(guest.id) || Boolean(guest.frozen);
    const reasons = plan?.reasons[guest.id]?.join(" | ") ?? "";
    const row = [
      guest.id,
      guest.name,
      guest.family_id,
      tableId,
      table?.zone ?? "",
      guest.age,
      Boolean(guest.is_elder),
      Boolean(guest.wheelchair),
      guest.side ?? "both",
      guest.diet ?? "veg",
      isFrozen,
      reasons,
    ].map(escapeCsvCell);
    rows.push(row.join(","));
  }

  return rows.join("\r\n");
}

export function downloadSeatingCsv(
  guests: Guest[],
  tables: Table[],
  plan: PlanResult | null,
  frozenIds: Set<string>,
  filename = "shaadi-seating-plan.csv",
): void {
  const csv = buildSeatingCsv(guests, tables, plan, frozenIds);
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
