import type { Table } from "../types";

export const CEREMONY_NAMES: readonly string[] = [
  "Haldi",
  "Mehendi",
  "Sangeet",
  "Baraat",
  "Pheras",
  "Vidaai",
  "Reception",
  "Mandap",
  "Jaimala",
  "Saptapadi",
  "Roka",
  "Tilak",
  "Sagai",
  "Kanyadaan",
  "Mangalsutra",
  "Sindoor",
  "Shagun",
  "Grah Pravesh",
  "Chooda",
  "Kaleera",
  "Milni",
  "Sehra",
  "Ghodi",
  "Gathbandhan",
  "Aashirvaad",
  "Pangat",
  "Dhol",
  "Shehnai",
  "Genda",
  "Mogra",
  "Kesar",
  "Ittar",
  "Diya",
  "Toran",
  "Rangoli",
  "Chai Courtyard",
  "Kulfi Corner",
  "Mehfil",
  "Utsav",
  "Anand",
  "Shubh",
  "Mangal",
];

export function getCeremonyName(tableId: string): string | null {
  const match = /^T(\d+)$/i.exec(tableId.trim());
  if (!match) return null;
  const idx = Number.parseInt(match[1], 10) - 1;
  if (!Number.isFinite(idx) || idx < 0) return null;
  return CEREMONY_NAMES[idx % CEREMONY_NAMES.length];
}

export function formatTableDisplay(table: Pick<Table, "id" | "label">, useCeremonyNames: boolean): string {
  const base = table.label || table.id;
  if (!useCeremonyNames) return base;
  const ceremony = getCeremonyName(table.id);
  if (!ceremony) return base;
  if (base.toLowerCase().includes(ceremony.toLowerCase())) return base;
  return `${table.id} · ${ceremony}`;
}
