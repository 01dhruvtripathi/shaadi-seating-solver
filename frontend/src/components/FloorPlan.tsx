import { memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import type {
  PointerEvent as ReactPointerEvent,
} from "react";
import type {
  Fixture,
  FloorPlanProps,
  Guest,
  Table,
  WarmthGrid,
} from "../types";

const SCALE = 50; // px per meter (24m x 18m -> 1200 x 900 floor)
const PAD_X = 74;
const PAD_TOP = 64;
const PAD_BOTTOM = 60;

const TABLE_R = 27;
const TABLE_INNER_R = 23.8;
const CHIP_RING_R = 38;
const CHIP_R_STD = 7.2;

const WARM_THRESHOLD = 0.45;
const DRAUGHTY_THRESHOLD = -0.25;

const MIN_ZOOM = 1;
const MAX_ZOOM = 3;
const ZOOM_STEP = 0.45;
const DRAG_THRESHOLD_PX = 8;

const toX = (xm: number) => PAD_X + xm * SCALE;
const toY = (ym: number) => PAD_TOP + ym * SCALE;

interface DragGuestState {
  guestId: string;
  name: string;
  fromTableId: string;
  pointerId: number;
  startClientX: number;
  startClientY: number;
  curX: number;
  curY: number;
  active: boolean;
  targetTableId: string | null;
}

interface ActivePointer {
  clientX: number;
  clientY: number;
}

interface Point {
  x: number;
  y: number;
}

interface PositionedGuest {
  guest: Guest;
  x: number;
  y: number;
  tableId: string;
  chipR: number;
}

interface FeudArc {
  key: string;
  a: PositionedGuest;
  b: PositionedGuest;
  sameTable: boolean;
}

const FLOORPLAN_CSS = `
.fp-root {
  background: var(--ivory-card, #fffdf9);
  border: 1px solid rgba(92, 26, 42, 0.14);
  border-radius: 18px;
  box-shadow: 0 12px 34px rgba(62, 15, 27, 0.08), 0 2px 6px rgba(62, 15, 27, 0.04);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  font-family: var(--font-sans, "Plus Jakarta Sans", system-ui, sans-serif);
}

.fp-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px 16px;
  padding: 12px 18px;
  border-bottom: 1px solid rgba(92, 26, 42, 0.1);
  background: linear-gradient(180deg, #fffdf9 0%, #fbf5ea 100%);
}

.fp-title-group {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
}

.fp-title {
  margin: 0;
  font-family: var(--font-display, "Fraunces", "Playfair Display", Georgia, serif);
  font-size: 1.08rem;
  font-weight: 700;
  color: var(--maroon-deep, #3e0f1b);
  letter-spacing: -0.01em;
}

.fp-dim {
  font-size: 0.74rem;
  font-weight: 600;
  color: #5c4036;
  background: rgba(92, 26, 42, 0.07);
  padding: 2px 8px;
  border-radius: 999px;
}

.fp-zone-pills {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}

.fp-zone-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 0.72rem;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid transparent;
}

.fp-zone-pill--warm {
  background: rgba(217, 93, 57, 0.12);
  border-color: rgba(217, 93, 57, 0.35);
  color: #872e14;
}

.fp-zone-pill--neutral {
  background: rgba(196, 154, 72, 0.13);
  border-color: rgba(176, 132, 48, 0.38);
  color: #5f4210;
}

.fp-zone-pill--draughty {
  background: rgba(75, 114, 142, 0.13);
  border-color: rgba(75, 114, 142, 0.38);
  color: #224055;
}

.fp-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  display: inline-block;
}

.fp-controls {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.fp-zoom-group {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 2px;
  border-radius: 999px;
  background: rgba(92, 26, 42, 0.06);
  border: 1px solid rgba(92, 26, 42, 0.16);
}

.fp-zoom-btn {
  appearance: none;
  border: 1px solid transparent;
  background: #fffdf9;
  color: #4f1c29;
  font: inherit;
  font-size: 0.78rem;
  font-weight: 700;
  min-width: 34px;
  min-height: 30px;
  padding: 0 9px;
  border-radius: 999px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background 140ms ease, border-color 140ms ease, color 140ms ease;
}

.fp-zoom-btn:hover:not(:disabled) {
  background: #fbf4e8;
  border-color: rgba(92, 26, 42, 0.35);
}

.fp-zoom-btn:disabled {
  color: #7d6d68;
  background: #f4eee4;
  cursor: not-allowed;
}

.fp-zoom-btn:focus-visible {
  outline: 2.5px solid var(--maroon, #5c1a2a);
  outline-offset: 2px;
  box-shadow: 0 0 0 4px rgba(245, 184, 65, 0.55);
}

.fp-zoom-readout {
  font-size: 0.71rem;
  font-weight: 700;
  color: #4f1c29;
  min-width: 34px;
  text-align: center;
  padding: 0 2px;
}

.fp-move-banner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 8px 12px;
  padding: 7px 16px;
  border-bottom: 1px solid rgba(232, 155, 28, 0.45);
  background: #fff3d6;
  color: #4b2406;
  font-size: 0.78rem;
  font-weight: 700;
  text-align: center;
}

.fp-move-cancel {
  appearance: none;
  border: 1px solid rgba(92, 26, 42, 0.35);
  background: #fffdf9;
  color: #3e0f1b;
  font: inherit;
  font-size: 0.74rem;
  font-weight: 700;
  padding: 4px 12px;
  min-height: 30px;
  border-radius: 999px;
  cursor: pointer;
}

.fp-move-cancel:focus-visible {
  outline: 2.5px solid #5c1a2a;
  outline-offset: 2px;
}

.fp-toggle {
  appearance: none;
  border: 1px solid rgba(92, 26, 42, 0.22);
  background: #fffdf9;
  color: #4f2832;
  font: inherit;
  font-size: 0.76rem;
  font-weight: 600;
  padding: 5px 11px;
  border-radius: 999px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: background 140ms ease, border-color 140ms ease, color 140ms ease, box-shadow 140ms ease;
}

.fp-toggle:hover {
  border-color: rgba(92, 26, 42, 0.45);
  background: #fbf4e8;
}

.fp-toggle:focus-visible {
  outline: 2.5px solid var(--maroon, #5c1a2a);
  outline-offset: 2px;
  box-shadow: 0 0 0 4px rgba(245, 184, 65, 0.55);
}

.fp-toggle--active {
  background: var(--maroon, #5c1a2a);
  border-color: var(--maroon, #5c1a2a);
  color: #fffdf9;
  box-shadow: 0 2px 8px rgba(92, 26, 42, 0.22);
}

.fp-toggle--active:hover {
  background: var(--maroon-deep, #3e0f1b);
  border-color: var(--maroon-deep, #3e0f1b);
}

.fp-toggle-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: currentColor;
  opacity: 0.5;
}

.fp-toggle--active .fp-toggle-dot {
  background: var(--marigold-bright, #f5b841);
  opacity: 1;
}

.fp-canvas-wrap {
  position: relative;
  width: 100%;
  background:
    radial-gradient(circle at 14% 10%, rgba(232, 155, 28, 0.06), transparent 42%),
    radial-gradient(circle at 86% 90%, rgba(92, 26, 42, 0.05), transparent 45%),
    #f5ede0;
  padding: 8px 10px 6px;
  box-sizing: border-box;
}

.fp-svg {
  width: 100%;
  height: auto;
  display: block;
  user-select: none;
  -webkit-user-select: none;
}

.fp-svg--zoomed {
  cursor: grab;
}

.fp-svg--panning {
  cursor: grabbing;
}

.fp-svg--dragging {
  cursor: grabbing;
}

.fp-table-group {
  cursor: pointer;
}

.fp-focus-ring {
  opacity: 0;
  pointer-events: none;
}

.fp-table-group:focus-visible {
  outline: none;
}

.fp-table-group:focus-visible .fp-focus-ring {
  opacity: 1;
}

.fp-table-group:hover .fp-table-rim {
  filter: brightness(0.95);
}

.fp-guest-chip {
  cursor: pointer;
}

.fp-guest-chip:focus-visible {
  outline: none;
}

.fp-guest-chip:focus-visible .fp-focus-ring {
  opacity: 1;
}

.fp-guest-chip:hover .fp-chip-hover-halo {
  opacity: 0.9;
}

.fp-status-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 28px;
  padding: 4px 18px 6px;
  background: #f5ede0;
  border-top: 1px dashed rgba(92, 26, 42, 0.14);
  font-size: 0.74rem;
  color: #4a3029;
}

.fp-status-hint {
  color: #5c4036;
}

.fp-status-tags {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 5px;
  align-items: center;
}

.fp-mini-tag {
  padding: 1px 6px;
  border-radius: 999px;
  font-size: 0.68rem;
  font-weight: 700;
  background: rgba(92, 26, 42, 0.08);
  color: #4f1c29;
}

.fp-mini-tag--elder { background: rgba(232, 155, 28, 0.22); color: #7a4b00; }
.fp-mini-tag--wc { background: rgba(14, 138, 154, 0.18); color: #0a5864; }
.fp-mini-tag--minor { background: rgba(94, 158, 110, 0.2); color: #285735; }
.fp-mini-tag--frozen { background: rgba(62, 15, 27, 0.15); color: #3e0f1b; }
.fp-mini-tag--moved { background: rgba(217, 93, 57, 0.2); color: #8c2c12; }
.fp-mini-tag--late { background: rgba(245, 184, 65, 0.3); color: #6e4500; }
.fp-mini-tag--feud { background: rgba(122, 24, 40, 0.18); color: #6d1222; }

.fp-legend {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 14px;
  padding: 10px 18px 12px;
  border-top: 1px solid rgba(92, 26, 42, 0.1);
  background: #fbf6ee;
  font-size: 0.72rem;
  color: #543a33;
}

.fp-legend-group {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px 11px;
}

.fp-legend-divider {
  width: 1px;
  height: 14px;
  background: rgba(92, 26, 42, 0.16);
}

.fp-legend-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  white-space: nowrap;
  font-weight: 500;
}

.fp-empty-banner {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 7px 16px;
  border-bottom: 1px solid rgba(92, 26, 42, 0.1);
  background: rgba(255, 251, 243, 0.96);
  color: var(--maroon-deep, #3e0f1b);
  font-size: 0.76rem;
  font-weight: 600;
  text-align: center;
}

.fp-empty-banner--draught {
  background: rgba(232, 242, 248, 0.96);
  border-bottom-color: rgba(75, 114, 142, 0.25);
  color: #24455c;
}

@keyframes fp-heater-pulse {
  0%, 100% { opacity: 0.55; transform: scale(1); }
  50% { opacity: 0.9; transform: scale(1.12); }
}

@keyframes fp-ripple {
  0% { transform: scale(0.95); opacity: 0.92; stroke-width: 2.2px; }
  100% { transform: scale(2.05); opacity: 0; stroke-width: 0.7px; }
}

@keyframes fp-select-pulse {
  0%, 100% { transform: scale(1); opacity: 0.95; }
  50% { transform: scale(1.25); opacity: 0.55; }
}

@keyframes fp-draft-flow {
  0% { opacity: 0.25; }
  50% { opacity: 0.8; }
  100% { opacity: 0.25; }
}

@keyframes fp-search-pulse {
  0%, 100% { transform: scale(1); opacity: 0.96; }
  50% { transform: scale(1.22); opacity: 0.6; }
}

.fp-anim-heater {
  transform-box: fill-box;
  transform-origin: center;
  animation: fp-heater-pulse 3.2s ease-in-out infinite;
}

.fp-anim-ripple {
  transform-box: fill-box;
  transform-origin: center;
  animation: fp-ripple 1.9s ease-out infinite;
}

.fp-anim-select {
  transform-box: fill-box;
  transform-origin: center;
  animation: fp-select-pulse 1.5s ease-in-out infinite;
}

.fp-anim-draft {
  animation: fp-draft-flow 3.4s ease-in-out infinite;
}

.fp-anim-search {
  transform-box: fill-box;
  transform-origin: center;
  animation: fp-search-pulse 1.6s ease-in-out infinite;
}

@media (prefers-reduced-motion: reduce) {
  .fp-anim-heater,
  .fp-anim-ripple,
  .fp-anim-select,
  .fp-anim-draft,
  .fp-anim-search {
    animation: none;
  }
  .fp-toggle,
  .fp-zoom-btn {
    transition: none;
  }
}

@media (max-width: 768px) {
  .fp-toggle,
  .fp-zoom-btn,
  .fp-move-cancel {
    min-width: 44px;
    min-height: 44px;
    padding: 0 12px;
  }
  .fp-zoom-group {
    gap: 4px;
    padding: 3px;
  }
}

@media (max-width: 720px) {
  .fp-toolbar {
    padding: 10px 12px;
  }
  .fp-legend {
    padding: 9px 12px;
    gap: 6px 10px;
  }
  .fp-legend-divider {
    display: none;
  }
  .fp-status-bar {
    flex-direction: column;
    align-items: flex-start;
    padding: 6px 12px;
  }
}
`;

function clamp(v: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, v));
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

function lerpColor(
  c1: [number, number, number, number],
  c2: [number, number, number, number],
  t: number
): string {
  const k = clamp(t, 0, 1);
  const r = Math.round(lerp(c1[0], c2[0], k));
  const g = Math.round(lerp(c1[1], c2[1], k));
  const b = Math.round(lerp(c1[2], c2[2], k));
  const a = lerp(c1[3], c2[3], k).toFixed(3);
  return `rgba(${r},${g},${b},${a})`;
}

/** Smooth perceptual warmth-to-RGBA mapping aligned with solver thresholds. */
function warmthToColor(value: number): string {
  const deepCold: [number, number, number, number] = [48, 95, 130, 0.56];
  const boundaryCold: [number, number, number, number] = [94, 141, 173, 0.34];
  const neutral: [number, number, number, number] = [251, 244, 231, 0.08];
  const boundaryWarm: [number, number, number, number] = [245, 184, 65, 0.34];
  const hotPeak: [number, number, number, number] = [217, 93, 57, 0.62];

  if (value <= DRAUGHTY_THRESHOLD) {
    const t = clamp(Math.tanh((DRAUGHTY_THRESHOLD - value) / 1.45), 0, 1);
    return lerpColor(boundaryCold, deepCold, t);
  }
  if (value < 0) {
    const t = value / DRAUGHTY_THRESHOLD; // 0 at neutral -> 1 at draughty threshold
    return lerpColor(neutral, boundaryCold, t);
  }
  if (value < WARM_THRESHOLD) {
    const t = value / WARM_THRESHOLD;
    return lerpColor(neutral, boundaryWarm, t);
  }
  const t = clamp(Math.tanh((value - WARM_THRESHOLD) / 2.2), 0, 1);
  return lerpColor(boundaryWarm, hotPeak, t);
}

function isElderGuest(g: Guest): boolean {
  return Boolean(g.is_elder) || g.age >= 70;
}

function isMinorGuest(g: Guest): boolean {
  return Boolean(g.is_minor) || g.age < 18;
}

function isReserveTable(t: Table): boolean {
  return t.label.toLowerCase().includes("reserve");
}

function tableZoneStyle(zone: Table["zone"]): {
  ring: string;
  fill: string;
  tint: string;
  labelColor: string;
} {
  if (zone === "warm") {
    return {
      ring: "#D95D39",
      fill: "#FFF4E3",
      tint: "#F9D8B3",
      labelColor: "#7F2A12",
    };
  }
  if (zone === "draughty") {
    return {
      ring: "#4B728E",
      fill: "#EFF5F9",
      tint: "#CEDFE9",
      labelColor: "#26465C",
    };
  }
  return {
    ring: "#B98B3B",
    fill: "#FFFBF3",
    tint: "#EFE1C4",
    labelColor: "#4A2C22",
  };
}

function shortTableCode(table: Table): string {
  return table.id;
}

function seatOffsetAngle(index: number, total: number): number {
  const n = Math.max(total, 1);
  // Half-step offset avoids placing seats straight at 12 o'clock / 6 o'clock,
  // keeping heaters between table rows and table badges completely clear.
  return -Math.PI / 2 + Math.PI / n + (index * 2 * Math.PI) / n;
}

function fixtureWallSide(
  fixture: Fixture,
  widthM: number,
  heightM: number
): "top" | "bottom" | "left" | "right" | "interior" {
  const tol = 0.35;
  if (fixture.y <= tol) return "top";
  if (fixture.y >= heightM - tol) return "bottom";
  if (fixture.x <= tol) return "left";
  if (fixture.x >= widthM - tol) return "right";
  return "interior";
}

function WheelchairGlyph({
  x,
  y,
  size = 10,
  color = "#0E6F7D",
  strokeWidth = 1.6,
}: {
  x: number;
  y: number;
  size?: number;
  color?: string;
  strokeWidth?: number;
}) {
  const s = size / 16;
  return (
    <g
      transform={`translate(${x - size / 2}, ${y - size / 2}) scale(${s})`}
      pointerEvents="none"
    >
      <circle cx="8.2" cy="3.1" r="1.5" fill={color} />
      <path
        d="M7.6 5.4v4.7h4.2l1.8 3.6"
        fill="none"
        stroke={color}
        strokeWidth={(strokeWidth / s) * 0.85}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M7.7 7.6h3.2"
        fill="none"
        stroke={color}
        strokeWidth={(strokeWidth / s) * 0.78}
        strokeLinecap="round"
      />
      <path
        d="M6.4 8.2a3.8 3.8 0 1 0 3.7 4.7"
        fill="none"
        stroke={color}
        strokeWidth={(strokeWidth / s) * 0.82}
        strokeLinecap="round"
      />
    </g>
  );
}

function WarmFlameGlyph({
  x,
  y,
  size = 8.5,
  color = "#FFFDF5",
}: {
  x: number;
  y: number;
  size?: number;
  color?: string;
}) {
  const s = size / 12;
  return (
    <g
      transform={`translate(${x - size / 2}, ${y - size / 2}) scale(${s})`}
      pointerEvents="none"
    >
      <path
        d="M6.2 1.2C6.8 3.4 9.5 4.6 9.5 7.2a3.5 3.5 0 0 1-7 0c0-1.6.9-2.8 1.8-3.6-.1 1 .4 1.6 1 1.8-.3-1.4.1-3 .9-4.2z"
        fill={color}
      />
    </g>
  );
}

function ColdSnowGlyph({
  x,
  y,
  size = 8.5,
  color = "#FFFFFF",
}: {
  x: number;
  y: number;
  size?: number;
  color?: string;
}) {
  const r = size * 0.44;
  return (
    <g transform={`translate(${x}, ${y})`} pointerEvents="none">
      <line x1={0} y1={-r} x2={0} y2={r} stroke={color} strokeWidth={1.3} strokeLinecap="round" />
      <line
        x1={-r * 0.86}
        y1={-r * 0.5}
        x2={r * 0.86}
        y2={r * 0.5}
        stroke={color}
        strokeWidth={1.3}
        strokeLinecap="round"
      />
      <line
        x1={-r * 0.86}
        y1={r * 0.5}
        x2={r * 0.86}
        y2={-r * 0.5}
        stroke={color}
        strokeWidth={1.3}
        strokeLinecap="round"
      />
      <circle cx={0} cy={0} r={1.1} fill={color} />
    </g>
  );
}

function PadlockGlyph({
  x,
  y,
  size = 5.4,
  bodyColor = "#F5B841",
  shackleColor = "#FFFDF9",
}: {
  x: number;
  y: number;
  size?: number;
  bodyColor?: string;
  shackleColor?: string;
}) {
  const s = size / 10;
  return (
    <g
      transform={`translate(${x - size / 2}, ${y - size / 2}) scale(${s})`}
      pointerEvents="none"
    >
      <path
        d="M3 4.6V3.2a2 2 0 0 1 4 0v1.4"
        fill="none"
        stroke={shackleColor}
        strokeWidth={1.55}
        strokeLinecap="round"
      />
      <rect x={1.8} y={4.4} width={6.4} height={4.8} rx={1.1} fill={bodyColor} />
    </g>
  );
}

function sortGuestsForRing(list: Guest[]): Guest[] {
  return [...list].sort((a, b) => {
    const famCmp = a.family_id.localeCompare(b.family_id);
    if (famCmp !== 0) return famCmp;
    const rank = (g: Guest) =>
      g.wheelchair ? 0 : isElderGuest(g) ? 1 : isMinorGuest(g) ? 3 : 2;
    const rCmp = rank(a) - rank(b);
    if (rCmp !== 0) return rCmp;
    return a.id.localeCompare(b.id);
  });
}

function buildHeatmapRects(
  warmthGrid: WarmthGrid | null,
  widthM: number,
  heightM: number,
  toX: (xm: number) => number,
  toY: (ym: number) => number
) {
  if (
    !warmthGrid ||
    warmthGrid.values.length === 0 ||
    warmthGrid.x_coords.length === 0 ||
    warmthGrid.y_coords.length === 0
  ) {
    return [];
  }
  const nx = warmthGrid.x_coords.length;
  const ny = warmthGrid.y_coords.length;
  const cellW = (widthM / nx) * SCALE;
  const cellH = (heightM / ny) * SCALE;
  // Slightly expand rectangles so Gaussian blur produces seamless gradients.
  const pad = 4;
  const rects: Array<{
    key: string;
    x: number;
    y: number;
    w: number;
    h: number;
    fill: string;
  }> = [];

  for (let yi = 0; yi < ny; yi++) {
    const row = warmthGrid.values[yi];
    const yc = warmthGrid.y_coords[yi];
    if (!row || yc === undefined) continue;
    for (let xi = 0; xi < nx; xi++) {
      const val = row[xi];
      const xc = warmthGrid.x_coords[xi];
      if (val === undefined || xc === undefined) continue;
      rects.push({
        key: `${yi}-${xi}`,
        x: toX(xc) - cellW / 2 - pad,
        y: toY(yc) - cellH / 2 - pad,
        w: cellW + pad * 2,
        h: cellH + pad * 2,
        fill: warmthToColor(val),
      });
    }
  }
  return rects;
}

export const FloorPlan = memo(function FloorPlan({
  venue,
  tables,
  guests,
  warmthGrid,
  assignment,
  selectedGuestId,
  frozenIds,
  movedGuestIds,
  newGuestIds,
  highlightTableId,
  searchMatchIds,
  onSelectGuest,
  onSelectTable,
  onMoveGuest,
  moveModeGuestId = null,
  onHoverTable,
  onCancelMoveMode,
}: FloorPlanProps) {
  const [showHeatmap, setShowHeatmap] = useState(true);
  const [showAllFeuds, setShowAllFeuds] = useState(false);
  const [hoveredGuestId, setHoveredGuestId] = useState<string | null>(null);
  const [hoveredTableId, setHoveredTableId] = useState<string | null>(null);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [isPanning, setIsPanning] = useState(false);
  const [dragGuest, setDragGuest] = useState<DragGuestState | null>(null);

  const svgRef = useRef<SVGSVGElement | null>(null);
  const pointersRef = useRef<Map<number, ActivePointer>>(new Map());
  const pinchRef = useRef<{
    startDist: number;
    startZoom: number;
    anchorSvgX: number;
    anchorSvgY: number;
  } | null>(null);
  const panRef = useRef<{
    pointerId: number;
    startClientX: number;
    startClientY: number;
    startPanX: number;
    startPanY: number;
  } | null>(null);
  const suppressClickRef = useRef(false);
  const dragRef = useRef<DragGuestState | null>(null);
  dragRef.current = dragGuest;

  const widthM = venue.width_m > 0 ? venue.width_m : 24;
  const heightM = venue.height_m > 0 ? venue.height_m : 18;
  const floorW = widthM * SCALE;
  const floorH = heightM * SCALE;
  const vbW = floorW + PAD_X * 2;
  const vbH = floorH + PAD_TOP + PAD_BOTTOM;

  const clampPan = useCallback(
    (px: number, py: number, nextZoom: number) => {
      if (nextZoom <= 1.001) return { x: 0, y: 0 };
      const visW = vbW / nextZoom;
      const visH = vbH / nextZoom;
      return {
        x: clamp(px, 0, Math.max(0, vbW - visW)),
        y: clamp(py, 0, Math.max(0, vbH - visH)),
      };
    },
    [vbW, vbH]
  );

  const viewBoxX = zoom <= 1.001 ? 0 : pan.x;
  const viewBoxY = zoom <= 1.001 ? 0 : pan.y;
  const viewBoxW = vbW / zoom;
  const viewBoxH = vbH / zoom;

  const clientToSvg = useCallback(
    (clientX: number, clientY: number): Point => {
      const svg = svgRef.current;
      if (!svg) return { x: vbW / 2, y: vbH / 2 };
      const rect = svg.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return { x: vbW / 2, y: vbH / 2 };
      return {
        x: viewBoxX + ((clientX - rect.left) / rect.width) * viewBoxW,
        y: viewBoxY + ((clientY - rect.top) / rect.height) * viewBoxH,
      };
    },
    [vbW, vbH, viewBoxX, viewBoxY, viewBoxW, viewBoxH]
  );

  const findNearestTableId = useCallback(
    (svgX: number, svgY: number, maxDist = CHIP_RING_R + 22): string | null => {
      let bestId: string | null = null;
      let bestD = maxDist;
      for (const t of tables) {
        const d = Math.hypot(svgX - toX(t.x), svgY - toY(t.y));
        if (d <= bestD) {
          bestD = d;
          bestId = t.id;
        }
      }
      return bestId;
    },
    [tables]
  );

  const applyZoom = useCallback(
    (nextRaw: number, anchorX?: number, anchorY?: number) => {
      const nextZoom = clamp(Math.round(nextRaw * 100) / 100, MIN_ZOOM, MAX_ZOOM);
      if (nextZoom <= 1.001) {
        setZoom(1);
        setPan({ x: 0, y: 0 });
        return;
      }
      const ax = anchorX ?? viewBoxX + viewBoxW / 2;
      const ay = anchorY ?? viewBoxY + viewBoxH / 2;
      const relX = (ax - viewBoxX) / viewBoxW;
      const relY = (ay - viewBoxY) / viewBoxH;
      const nextVisW = vbW / nextZoom;
      const nextVisH = vbH / nextZoom;
      setZoom(nextZoom);
      setPan(clampPan(ax - relX * nextVisW, ay - relY * nextVisH, nextZoom));
    },
    [viewBoxX, viewBoxY, viewBoxW, viewBoxH, vbW, vbH, clampPan]
  );

  const handleResetZoom = useCallback(() => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  }, []);

  useEffect(() => {
    if (!moveModeGuestId && !dragGuest) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        if (dragRef.current) {
          setDragGuest(null);
          suppressClickRef.current = false;
        }
        onCancelMoveMode?.();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [moveModeGuestId, dragGuest, onCancelMoveMode]);

  const setHoveredTable = useCallback(
    (tid: string | null) => {
      setHoveredTableId(tid);
      onHoverTable?.(tid);
    },
    [onHoverTable]
  );

  const aisleLeft = toX(venue.aisle_x_min);
  const aisleRight = toX(venue.aisle_x_max);
  const aisleW = Math.max(0, aisleRight - aisleLeft);
  const aisleMidX = aisleLeft + aisleW / 2;

  const guestsById = useMemo(() => {
    const map: Record<string, Guest> = {};
    for (const g of guests) {
      map[g.id] = g;
    }
    return map;
  }, [guests]);

  const tablesById = useMemo(() => {
    const map: Record<string, Table> = {};
    for (const t of tables) {
      map[t.id] = t;
    }
    return map;
  }, [tables]);

  const zoneCounts = useMemo(() => {
    let warm = 0;
    let neutral = 0;
    let draughty = 0;
    for (const t of tables) {
      if (t.zone === "warm") warm++;
      else if (t.zone === "draughty") draughty++;
      else neutral++;
    }
    return { warm, neutral, draughty };
  }, [tables]);

  const { doorWindowFixtures, heaterFixtures, activeHeaterCount, hasOfflineHeater } =
    useMemo(() => {
      const nonHeaters: Fixture[] = [];
      const heaters: Fixture[] = [];
      let activeHeaters = 0;
      let offlineHeater = false;
      for (const f of venue.fixtures) {
        if (f.type === "heater") {
          heaters.push(f);
          if (f.enabled) activeHeaters++;
          else offlineHeater = true;
        } else {
          nonHeaters.push(f);
        }
      }
      return {
        doorWindowFixtures: nonHeaters,
        heaterFixtures: heaters,
        activeHeaterCount: activeHeaters,
        hasOfflineHeater: offlineHeater,
      };
    }, [venue.fixtures]);

  const hasSearchFilter = Boolean(searchMatchIds && searchMatchIds.size > 0);
  const searchMatchCount = searchMatchIds ? searchMatchIds.size : 0;

  const {
    guestsByTable,
    seatLoadByTable,
    tableStatsById,
    positionedGuests,
    positionedById,
    assignedCount,
  } = useMemo(() => {
    const grouped: Record<string, Guest[]> = {};
    for (const t of tables) {
      grouped[t.id] = [];
    }
    let assigned = 0;
    for (const g of guests) {
      const tid = assignment[g.id];
      if (tid && grouped[tid]) {
        grouped[tid].push(g);
        assigned++;
      }
    }
    const loads: Record<string, number> = {};
    const stats: Record<
      string,
      { wcCount: number; elderCount: number; hasSearchMatch: boolean }
    > = {};
    const posList: PositionedGuest[] = [];
    const posMap: Record<string, PositionedGuest> = {};

    for (const t of tables) {
      const list = sortGuestsForRing(grouped[t.id] ?? []);
      grouped[t.id] = list;
      let load = 0;
      let wcCount = 0;
      let elderCount = 0;
      let hasMatch = false;
      for (const g of list) {
        if (g.wheelchair) {
          load += 2;
          wcCount++;
        } else {
          load += 1;
        }
        if (isElderGuest(g)) elderCount++;
        if (searchMatchIds && searchMatchIds.has(g.id)) hasMatch = true;
      }
      loads[t.id] = load;
      stats[t.id] = { wcCount, elderCount, hasSearchMatch: hasMatch };

      const cx = toX(t.x);
      const cy = toY(t.y);
      const slotCount = Math.max(t.capacity, list.length, 1);
      const chipR =
        slotCount > 12 ? 5.2 : slotCount > 10 ? 6.1 : CHIP_R_STD;

      list.forEach((g, idx) => {
        const angle = seatOffsetAngle(idx, slotCount);
        const gx = cx + Math.cos(angle) * CHIP_RING_R;
        const gy = cy + Math.sin(angle) * CHIP_RING_R;
        const pg: PositionedGuest = { guest: g, x: gx, y: gy, tableId: t.id, chipR };
        posMap[g.id] = pg;
        posList.push(pg);
      });
    }

    return {
      guestsByTable: grouped,
      seatLoadByTable: loads,
      tableStatsById: stats,
      positionedGuests: posList,
      positionedById: posMap,
      assignedCount: assigned,
    };
  }, [tables, guests, assignment, searchMatchIds]);

  const feudArcs = useMemo<FeudArc[]>(() => {
    const seen = new Set<string>();
    const arcs: FeudArc[] = [];
    for (const g of guests) {
      const feuds = g.feud_ids ?? [];
      if (feuds.length === 0) continue;
      const posA = positionedById[g.id];
      if (!posA) continue;
      for (const rivalId of feuds) {
        if (rivalId === g.id) continue;
        const key =
          g.id < rivalId ? `${g.id}__${rivalId}` : `${rivalId}__${g.id}`;
        if (seen.has(key)) continue;
        seen.add(key);
        const posB = positionedById[rivalId];
        if (!posB) continue;
        arcs.push({
          key,
          a: posA,
          b: posB,
          sameTable: posA.tableId === posB.tableId,
        });
      }
    }
    return arcs;
  }, [guests, positionedById]);

  const selectedGuest = selectedGuestId ? guestsById[selectedGuestId] ?? null : null;
  const focusGuestId = hoveredGuestId ?? selectedGuestId;
  const focusGuest = focusGuestId ? guestsById[focusGuestId] ?? null : null;

  const focusRivalIds = useMemo(() => {
    const s = new Set<string>();
    if (!focusGuest) return s;
    for (const rid of focusGuest.feud_ids ?? []) {
      s.add(rid);
    }
    return s;
  }, [focusGuest]);

  const visibleFeudArcs = useMemo(() => {
    if (showAllFeuds) return feudArcs;
    if (!focusGuestId) return [];
    return feudArcs.filter(
      (arc) => arc.a.guest.id === focusGuestId || arc.b.guest.id === focusGuestId
    );
  }, [feudArcs, showAllFeuds, focusGuestId]);

  const heatmapRects = useMemo(
    () => buildHeatmapRects(warmthGrid, widthM, heightM, toX, toY),
    [warmthGrid, widthM, heightM]
  );

  const selectedTableId =
    selectedGuestId && assignment[selectedGuestId]
      ? assignment[selectedGuestId]
      : null;

  const hoveredTable = hoveredTableId ? tablesById[hoveredTableId] ?? null : null;

  const gridLinesX = useMemo(() => {
    const arr: number[] = [];
    for (let x = 3; x < widthM; x += 3) arr.push(x);
    return arr;
  }, [widthM]);

  const gridLinesY = useMemo(() => {
    const arr: number[] = [];
    for (let y = 3; y < heightM; y += 3) arr.push(y);
    return arr;
  }, [heightM]);

  const renderFixture = (fixture: Fixture) => {
    const fx = toX(fixture.x);
    const fy = toY(fixture.y);
    const side = fixtureWallSide(fixture, widthM, heightM);

    if (fixture.type === "heater") {
      const enabled = fixture.enabled;
      return (
        <g key={fixture.id} className="fp-fixture">
          <title>
            {fixture.id} · {fixture.label || "Patio Heater"} —{" "}
            {enabled ? "ON (radiating warmth)" : "OFF (no heat output)"}
          </title>

          {enabled ? (
            <>
              <circle
                cx={fx}
                cy={fy}
                r={36}
                fill="url(#fp-heater-glow)"
                className="fp-anim-heater"
                pointerEvents="none"
              />
              <circle
                cx={fx}
                cy={fy}
                r={12.5}
                fill="url(#fp-heater-core)"
                stroke="#8F2811"
                strokeWidth={1.6}
              />
              {/* Radiant flame petals */}
              {[0, 45, 90, 135, 180, 225, 270, 315].map((deg) => {
                const rad = (deg * Math.PI) / 180;
                return (
                  <line
                    key={deg}
                    x1={fx + Math.cos(rad) * 14.5}
                    y1={fy + Math.sin(rad) * 14.5}
                    x2={fx + Math.cos(rad) * 18.2}
                    y2={fy + Math.sin(rad) * 18.2}
                    stroke="#D95D39"
                    strokeWidth={1.7}
                    strokeLinecap="round"
                    opacity={0.85}
                    pointerEvents="none"
                  />
                );
              })}
              <circle cx={fx} cy={fy} r={4.8} fill="#FFF3C4" opacity={0.95} />
              <text
                x={fx}
                y={fy + 3.2}
                textAnchor="middle"
                fontSize="7.4"
                fontWeight="800"
                fill="#6B1B0B"
                pointerEvents="none"
              >
                {fixture.id}
              </text>
            </>
          ) : (
            <>
              <circle
                cx={fx}
                cy={fy}
                r={12.5}
                fill="#E3E8EC"
                stroke="#6E7A84"
                strokeWidth={1.6}
                strokeDasharray="3.5 2.5"
              />
              <line
                x1={fx - 8.5}
                y1={fy - 8.5}
                x2={fx + 8.5}
                y2={fy + 8.5}
                stroke="#525E66"
                strokeWidth={2}
                strokeLinecap="round"
              />
              <line
                x1={fx + 8.5}
                y1={fy - 8.5}
                x2={fx - 8.5}
                y2={fy + 8.5}
                stroke="#525E66"
                strokeWidth={1.4}
                strokeLinecap="round"
                opacity={0.5}
              />
              <g
                transform={`translate(${fx + (fixture.x <= (venue.aisle_x_min + venue.aisle_x_max) / 2 ? 39 : -39)}, ${fy})`}
                pointerEvents="none"
              >
                <rect
                  x={-24}
                  y={-7.5}
                  width={48}
                  height={15}
                  rx={7.5}
                  fill="#445058"
                  stroke="#FFFDF9"
                  strokeWidth={1.1}
                />
                <text
                  x={0}
                  y={3.3}
                  textAnchor="middle"
                  fontSize="8.6"
                  fontWeight="800"
                  fill="#F4F7F9"
                  letterSpacing="0.03em"
                >
                  {fixture.id} · OFF
                </text>
              </g>
            </>
          )}
        </g>
      );
    }

    if (fixture.type === "door") {
      // Orientation: inward vector points inside the pavilion
      const angle =
        side === "top"
          ? 0
          : side === "bottom"
          ? 180
          : side === "left"
          ? 270
          : 90;
      const labelOffsetY = side === "top" ? -22 : side === "bottom" ? 25 : 0;
      const labelOffsetX = side === "left" ? -34 : side === "right" ? 34 : 0;
      const shortLbl = fixture.label
        ? `${fixture.id} · ${fixture.label}`
        : fixture.id;
      return (
        <g key={fixture.id} className="fp-fixture">
          <title>
            {shortLbl} (cold-air entry)
          </title>
          <g transform={`translate(${fx}, ${fy}) rotate(${angle})`}>
            {/* Wall opening */}
            <rect
              x={-28}
              y={-5}
              width={56}
              height={10}
              fill="#FBF6EE"
              stroke="none"
            />
            {/* Jamb posts */}
            <rect x={-30} y={-6} width={4} height={12} rx={1} fill="#5C1A2A" />
            <rect x={26} y={-6} width={4} height={12} rx={1} fill="#5C1A2A" />
            {/* Double swinging door leaves + architectural arcs */}
            <line
              x1={-26}
              y1={0}
              x2={-8}
              y2={18}
              stroke="#5C1A2A"
              strokeWidth={2}
              strokeLinecap="round"
            />
            <path
              d="M -26 0 A 25 25 0 0 1 -8 18"
              fill="none"
              stroke="#B98B3B"
              strokeWidth={1.1}
              strokeDasharray="3 2.5"
            />
            <line
              x1={26}
              y1={0}
              x2={8}
              y2={18}
              stroke="#5C1A2A"
              strokeWidth={2}
              strokeLinecap="round"
            />
            <path
              d="M 26 0 A 25 25 0 0 0 8 18"
              fill="none"
              stroke="#B98B3B"
              strokeWidth={1.1}
              strokeDasharray="3 2.5"
            />
            {/* Inward cold-air chevrons */}
            <g className="fp-anim-draft" pointerEvents="none">
              <path
                d="M -8 24 L 0 32 L 8 24"
                fill="none"
                stroke="#3A6B8C"
                strokeWidth={2}
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <path
                d="M -6 33 L 0 39 L 6 33"
                fill="none"
                stroke="#5D8EB0"
                strokeWidth={1.6}
                strokeLinecap="round"
                strokeLinejoin="round"
                opacity={0.75}
              />
            </g>
          </g>
          <text
            x={fx + labelOffsetX}
            y={fy + labelOffsetY}
            textAnchor="middle"
            fontSize="12.2"
            fontWeight="700"
            fill="#2E536B"
            letterSpacing="0.02em"
            pointerEvents="none"
          >
            {fixture.id}
            {fixture.label ? ` · ${fixture.label}` : ""}
          </text>
        </g>
      );
    }

    // Window fixture
    const wAngle =
      side === "left"
        ? 270
        : side === "right"
        ? 90
        : side === "bottom"
        ? 180
        : 0;
    const labelX =
      side === "left" ? fx - 34 : side === "right" ? fx + 34 : fx;
    const labelY =
      side === "top" ? fy - 20 : side === "bottom" ? fy + 24 : fy + 3.5;

    return (
      <g key={fixture.id} className="fp-fixture">
        <title>
          {fixture.id} · {fixture.label || "Window"} (cold draught)
        </title>
        <g transform={`translate(${fx}, ${fy}) rotate(${wAngle})`}>
          {/* Glass frame seated along the wall */}
          <rect
            x={-30}
            y={-5.5}
            width={60}
            height={11}
            rx={2}
            fill="#D8EAF3"
            stroke="#4B728E"
            strokeWidth={1.6}
          />
          <line
            x1={-10}
            y1={-5.5}
            x2={-10}
            y2={5.5}
            stroke="#4B728E"
            strokeWidth={1.2}
          />
          <line
            x1={10}
            y1={-5.5}
            x2={10}
            y2={5.5}
            stroke="#4B728E"
            strokeWidth={1.2}
          />
          <line
            x1={-30}
            y1={0}
            x2={30}
            y2={0}
            stroke="#FFFFFF"
            strokeWidth={1.1}
            opacity={0.85}
          />
          {/* Subtle cold-draft waves entering pavilion */}
          <g className="fp-anim-draft" pointerEvents="none">
            <path
              d="M -16 12 Q -12 17 -16 22 T -16 32"
              fill="none"
              stroke="#4B728E"
              strokeWidth={1.4}
              strokeLinecap="round"
            />
            <path
              d="M 0 12 Q 4 17 0 22 T 0 34"
              fill="none"
              stroke="#4B728E"
              strokeWidth={1.4}
              strokeLinecap="round"
            />
            <path
              d="M 16 12 Q 20 17 16 22 T 16 32"
              fill="none"
              stroke="#4B728E"
              strokeWidth={1.4}
              strokeLinecap="round"
            />
          </g>
        </g>
        <g transform={`translate(${labelX}, ${labelY})`} pointerEvents="none">
          <rect
            x={-18}
            y={-9.5}
            width={36}
            height={19}
            rx={5}
            fill="rgba(235, 244, 249, 0.96)"
            stroke="rgba(75, 114, 142, 0.5)"
            strokeWidth={1.1}
          />
          <text
            x={0}
            y={3.8}
            textAnchor="middle"
            fontSize="10.8"
            fontWeight="700"
            fill="#2E536B"
          >
            {fixture.id}
          </text>
        </g>
      </g>
    );
  };

  const renderTable = (table: Table) => {
    const cx = toX(table.x);
    const cy = toY(table.y);
    const zStyle = tableZoneStyle(table.zone);
    const seated = guestsByTable[table.id] ?? [];
    const seatLoad = seatLoadByTable[table.id] ?? 0;
    const isOverCap = seatLoad > table.capacity;
    const isReserve = isReserveTable(table);
    const stats = tableStatsById[table.id] ?? {
      wcCount: 0,
      elderCount: 0,
      hasSearchMatch: false,
    };
    const isHighlighted =
      highlightTableId === table.id ||
      selectedTableId === table.id ||
      hoveredTableId === table.id;
    const slotCount = Math.max(table.capacity, seated.length, 1);
    const { wcCount, elderCount, hasSearchMatch } = stats;
    const isDropTarget =
      (dragGuest?.active && dragGuest.targetTableId === table.id) ||
      Boolean(moveModeGuestId);
    const isActiveDropHover =
      dragGuest?.active && dragGuest.targetTableId === table.id;
    const tableDimmed =
      hasSearchFilter &&
      !hasSearchMatch &&
      !isHighlighted &&
      !isOverCap &&
      !isDropTarget;

    // Place zone shape glyph at 12 o'clock, or at -126° when Reserve badge owns 12 o'clock
    const zoneGlyphAngle = (-126 * Math.PI) / 180;
    const zoneGlyphX = isReserve
      ? cx + Math.cos(zoneGlyphAngle) * (TABLE_R - 1.5)
      : cx;
    const zoneGlyphY = isReserve
      ? cy + Math.sin(zoneGlyphAngle) * (TABLE_R - 1.5)
      : cy - TABLE_R + 2.2;

    return (
      <g
        key={table.id}
        className="fp-table-group"
        role="button"
        tabIndex={0}
        opacity={tableDimmed ? 0.72 : 1}
        aria-label={`Table ${table.id} ${seatLoad}/${table.capacity}${isReserve ? " R" : ""} seats, ${table.zone} zone${table.accessible ? ", accessible aisle table" : ""}${isReserve ? ", reserve table" : ""}${seated.length > 0 ? `, ${seated.length} guests seated` : ""}`}
        onClick={() => {
          if (suppressClickRef.current) {
            suppressClickRef.current = false;
            return;
          }
          if (moveModeGuestId && onMoveGuest) {
            onMoveGuest(moveModeGuestId, table.id);
            return;
          }
          onSelectTable(table.id);
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            if (moveModeGuestId && onMoveGuest) {
              onMoveGuest(moveModeGuestId, table.id);
              return;
            }
            onSelectTable(table.id);
          }
        }}
        onMouseEnter={() => setHoveredTable(table.id)}
        onMouseLeave={() => setHoveredTable(null)}
      >
        <title>
          {table.label || table.id} · {table.zone.toUpperCase()} (
          {table.warmth >= 0 ? `+${table.warmth.toFixed(2)}` : table.warmth.toFixed(2)}
          ) · {seatLoad}/{table.capacity} seat-equiv ({seated.length} guests
          {wcCount > 0 ? `, ${wcCount} wheelchair` : ""}
          {elderCount > 0 ? `, ${elderCount} elder` : ""})
          {table.accessible ? " · Accessible" : ""}
        </title>

        {/* Keyboard focus-visible ring */}
        <circle
          cx={cx}
          cy={cy}
          r={TABLE_R + 7}
          fill="none"
          stroke="#3E0F1B"
          strokeWidth={2.4}
          className="fp-focus-ring"
        />
        <circle
          cx={cx}
          cy={cy}
          r={TABLE_R + 9.4}
          fill="none"
          stroke="#F5B841"
          strokeWidth={1.8}
          className="fp-focus-ring"
        />

        {/* Drop target ring for move mode / active pointer drag */}
        {(moveModeGuestId || isActiveDropHover) && (
          <circle
            cx={cx}
            cy={cy}
            r={CHIP_RING_R + 12}
            fill={
              isActiveDropHover
                ? "rgba(232, 155, 28, 0.24)"
                : "rgba(92, 26, 42, 0.05)"
            }
            stroke={isActiveDropHover ? "#5C1A2A" : "#C97C00"}
            strokeWidth={isActiveDropHover ? 2.8 : 1.7}
            strokeDasharray={isActiveDropHover ? undefined : "5 3.5"}
            pointerEvents="none"
          />
        )}

        {/* Search match aura */}
        {hasSearchFilter && hasSearchMatch && (
          <circle
            cx={cx}
            cy={cy}
            r={CHIP_RING_R + 10.5}
            fill="rgba(245, 184, 65, 0.14)"
            stroke="#C97C00"
            strokeWidth={1.8}
            strokeDasharray="4 3"
            pointerEvents="none"
          />
        )}

        {/* Soft selection/highlight aura */}
        {isHighlighted && (
          <circle
            cx={cx}
            cy={cy}
            r={CHIP_RING_R + 10.5}
            fill={
              highlightTableId === table.id || selectedTableId === table.id
                ? "rgba(232, 155, 28, 0.16)"
                : "rgba(92, 26, 42, 0.06)"
            }
            stroke={
              highlightTableId === table.id || selectedTableId === table.id
                ? "#E89B1C"
                : "rgba(92, 26, 42, 0.25)"
            }
            strokeWidth={
              highlightTableId === table.id || selectedTableId === table.id
                ? 1.8
                : 1.1
            }
            strokeDasharray={
              highlightTableId === table.id || selectedTableId === table.id
                ? "5 3"
                : undefined
            }
            pointerEvents="none"
          />
        )}

        {/* Over-capacity danger pulse */}
        {isOverCap && (
          <circle
            cx={cx}
            cy={cy}
            r={TABLE_R + 6}
            fill="none"
            stroke="#B42318"
            strokeWidth={2}
            strokeDasharray="4 2"
            pointerEvents="none"
          />
        )}

        {/* Empty / ghost chair slots around the table */}
        {Array.from({ length: slotCount }).map((_, idx) => {
          const angle = seatOffsetAngle(idx, slotCount);
          const sx = cx + Math.cos(angle) * CHIP_RING_R;
          const sy = cy + Math.sin(angle) * CHIP_RING_R;
          return (
            <circle
              key={`slot-${table.id}-${idx}`}
              cx={sx}
              cy={sy}
              r={5.1}
              fill="rgba(255, 253, 249, 0.45)"
              stroke={
                idx < seated.length
                  ? "rgba(92, 26, 42, 0.08)"
                  : "rgba(92, 26, 42, 0.24)"
              }
              strokeWidth={1}
              strokeDasharray={idx < seated.length ? undefined : "2 1.8"}
              pointerEvents="none"
            />
          );
        })}

        {/* Outer warmth-zone ring */}
        <circle
          cx={cx}
          cy={cy}
          r={TABLE_R + 1.2}
          fill={zStyle.fill}
          stroke={zStyle.ring}
          strokeWidth={isReserve ? 2.4 : 3.2}
          strokeDasharray={isReserve ? "5.5 3.2" : undefined}
          className="fp-table-rim"
          filter="url(#fp-table-shadow)"
        />

        {/* Inner ivory/tinted tablecloth */}
        <circle
          cx={cx}
          cy={cy}
          r={TABLE_INNER_R}
          fill={`url(#fp-tbl-${table.zone})`}
          stroke={zStyle.tint}
          strokeWidth={1}
        />

        {/* Non-color texture overlay: subtle hatch on draughty, dotted ring on warm */}
        {table.zone === "draughty" && (
          <circle
            cx={cx}
            cy={cy}
            r={TABLE_INNER_R - 0.5}
            fill="url(#fp-draught-hatch)"
            pointerEvents="none"
          />
        )}
        {table.zone === "warm" && (
          <circle
            cx={cx}
            cy={cy}
            r={TABLE_INNER_R - 3}
            fill="none"
            stroke="#D95D39"
            strokeWidth={0.9}
            strokeDasharray="2 3"
            opacity={0.45}
            pointerEvents="none"
          />
        )}

        {/* Table ID + seat-equivalent load */}
        <text
          x={cx}
          y={cy - 1.8}
          textAnchor="middle"
          fontSize="13.5"
          fontWeight="800"
          fill={zStyle.labelColor}
          fontFamily='var(--font-display, "Fraunces", Georgia, serif)'
          pointerEvents="none"
        >
          {shortTableCode(table)}{" "}
        </text>
        <text
          x={cx}
          y={cy + 10.6}
          textAnchor="middle"
          fontSize="10.2"
          fontWeight="700"
          fill={isOverCap ? "#B42318" : "#4E372E"}
          pointerEvents="none"
        >
          {seatLoad}/{table.capacity}{isReserve ? " " : ""}
        </text>

        {/* Non-color zone indicator badge (flame = warm, snowflake = draughty) */}
        {table.zone === "warm" && (
          <g transform={`translate(${zoneGlyphX}, ${zoneGlyphY})`} pointerEvents="none">
            <circle
              cx={0}
              cy={0}
              r={6.4}
              fill="#C74722"
              stroke="#FFFDF9"
              strokeWidth={1.2}
            />
            <WarmFlameGlyph x={0} y={0} size={8.4} color="#FFFDF5" />
          </g>
        )}
        {table.zone === "draughty" && (
          <g transform={`translate(${zoneGlyphX}, ${zoneGlyphY})`} pointerEvents="none">
            <circle
              cx={0}
              cy={0}
              r={6.4}
              fill="#355F7D"
              stroke="#FFFDF9"
              strokeWidth={1.2}
            />
            <ColdSnowGlyph x={0} y={0} size={8.2} color="#FFFFFF" />
          </g>
        )}

        {/* Reserve "R" micro-badge */}
        {isReserve && (
          <g transform={`translate(${cx}, ${cy - TABLE_R + 2.2})`} pointerEvents="none" aria-hidden="true">
            <circle
              cx={0}
              cy={0}
              r={7.2}
              fill="#5C1A2A"
              stroke="#FFFDF9"
              strokeWidth={1.3}
            />
            <text
              x={0}
              y={3}
              textAnchor="middle"
              fontSize="8.4"
              fontWeight="800"
              fill="#F5B841"
              aria-hidden="true"
            >
              R
            </text>
          </g>
        )}

        {/* Accessible wheelchair micro-badge */}
        {table.accessible && (
          <g transform={`translate(${cx}, ${cy + TABLE_R - 2.5})`} pointerEvents="none" aria-hidden="true">
            <circle
              cx={0}
              cy={0}
              r={7.1}
              fill="#0E7C8B"
              stroke="#FFFDF9"
              strokeWidth={1.3}
            />
            <WheelchairGlyph x={0} y={0.1} size={10} color="#FFFFFF" strokeWidth={1.8} />
          </g>
        )}
      </g>
    );
  };

  const renderGuestChip = (pg: PositionedGuest) => {
    const { guest: g, x, y, chipR } = pg;
    const isElder = isElderGuest(g);
    const isMinor = isMinorGuest(g);
    const isWc = Boolean(g.wheelchair);
    const isFrozen = frozenIds.has(g.id);
    const isMoved = movedGuestIds.has(g.id);
    const isLate = newGuestIds.has(g.id) || Boolean(g.is_late_rsvp);
    const isSelected = selectedGuestId === g.id;
    const isHovered = hoveredGuestId === g.id;
    const isRivalFocused = focusRivalIds.has(g.id);
    const hasFeud = (g.feud_ids?.length ?? 0) > 0;
    const showFeudBorder =
      hasFeud && (isSelected || isHovered || isRivalFocused || showAllFeuds);

    const isSearchMatch = Boolean(searchMatchIds && searchMatchIds.has(g.id));
    const isDimmed =
      hasSearchFilter &&
      !isSearchMatch &&
      !isSelected &&
      !isHovered &&
      !isRivalFocused;

    // Distinct shape + color encoding (WCAG 1.4.1 no color-only meaning):
    // - Elder: diamond gold outer halo + amber circle
    // - Wheelchair: rounded-square teal frame + inner cross
    // - Minor: compact sage circle + sprout core dot
    // - Frozen: miniature padlock badge
    let fill = "#8B695E"; // Warm taupe-umber regular adult
    let stroke = "#FFFDF9";
    let strokeW = 1.4;
    let drawR = chipR;

    if (isMinor) {
      fill = "#4F8F5C"; // Sprout sage
      drawR = Math.max(4.8, chipR - 1.2);
      stroke = "#265931";
      strokeW = 1.2;
    }
    if (isWc) {
      fill = "#137D8C"; // Accessible teal-cyan
      stroke = "#0A4C56";
      strokeW = 1.9;
    }
    if (isElder) {
      fill = "#E09214"; // Rich gold
      stroke = isWc ? "#0A6D7A" : "#8F5300";
      strokeW = isWc ? 2.2 : 1.7;
    }
    if (showFeudBorder) {
      stroke = "#7A1828";
      strokeW = 2.3;
    }

    const elderDiamondR = drawR + 2.8;
    const wcBoxSize = drawR * 2 + 1.6;

    return (
      <g
        key={g.id}
        className="fp-guest-chip"
        role="button"
        tabIndex={0}
        opacity={isDimmed ? 0.22 : 1}
        aria-label={`${g.name}, table ${pg.tableId}${isElder ? ", elder" : ""}${isWc ? ", wheelchair" : ""}${isMinor ? ", minor" : ""}${isFrozen ? ", frozen" : ""}${isLate ? ", late RSVP" : ""}${isMoved ? ", moved" : ""}${isSearchMatch ? ", search match" : ""}`}
        onPointerDown={(e) => {
          if (!onMoveGuest || e.button !== 0 || e.pointerType === "touch") return;
          const pt = clientToSvg(e.clientX, e.clientY);
          setDragGuest({
            guestId: g.id,
            name: g.name,
            fromTableId: pg.tableId,
            pointerId: e.pointerId,
            startClientX: e.clientX,
            startClientY: e.clientY,
            curX: pt.x,
            curY: pt.y,
            active: false,
            targetTableId: null,
          });
        }}
        onClick={(e) => {
          e.stopPropagation();
          if (suppressClickRef.current) {
            suppressClickRef.current = false;
            return;
          }
          onSelectGuest(g.id);
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            e.stopPropagation();
            onSelectGuest(g.id);
          }
        }}
        onMouseEnter={() => setHoveredGuestId(g.id)}
        onMouseLeave={() => setHoveredGuestId(null)}
      >
        <title>
          {g.name}
          {g.relation_note ? ` (${g.relation_note})` : ""} · {pg.tableId} · Age{" "}
          {g.age}
          {isElder ? " · Elder" : ""}
          {isWc ? " · Wheelchair" : ""}
          {isMinor ? " · Minor" : ""}
          {isFrozen ? " · Frozen" : ""}
          {isLate ? " · Late RSVP" : ""}
          {isMoved ? " · Moved" : ""}
          {hasFeud ? ` · Feud (${g.feud_ids!.length})` : ""}
        </title>

        {/* Keyboard focus-visible ring */}
        <circle
          cx={x}
          cy={y}
          r={drawR + 5.2}
          fill="none"
          stroke="#3E0F1B"
          strokeWidth={2.2}
          className="fp-focus-ring"
        />
        <circle
          cx={x}
          cy={y}
          r={drawR + 7.2}
          fill="none"
          stroke="#F5B841"
          strokeWidth={1.6}
          className="fp-focus-ring"
        />

        {/* Search match glowing maroon + marigold ring */}
        {isSearchMatch && !isSelected && (
          <>
            <circle
              cx={x}
              cy={y}
              r={drawR + 5.2}
              fill="rgba(245, 184, 65, 0.25)"
              stroke="#E89B1C"
              strokeWidth={2.2}
              className="fp-anim-search"
              pointerEvents="none"
            />
            <circle
              cx={x}
              cy={y}
              r={drawR + 3.1}
              fill="none"
              stroke="#5C1A2A"
              strokeWidth={1.8}
              pointerEvents="none"
            />
          </>
        )}

        {/* Moved ripple ring */}
        {isMoved && (
          <circle
            cx={x}
            cy={y}
            r={drawR + 2.5}
            fill="none"
            stroke="#D95D39"
            className="fp-anim-ripple"
            pointerEvents="none"
          />
        )}

        {/* Selected animated double ring */}
        {isSelected && (
          <>
            <circle
              cx={x}
              cy={y}
              r={drawR + 4.8}
              fill="rgba(245, 184, 65, 0.22)"
              stroke="#E89B1C"
              strokeWidth={2}
              className="fp-anim-select"
              pointerEvents="none"
            />
            <circle
              cx={x}
              cy={y}
              r={drawR + 2.8}
              fill="none"
              stroke="#3E0F1B"
              strokeWidth={2}
              pointerEvents="none"
            />
          </>
        )}

        {/* Rival highlight ring when a feuding guest is focused */}
        {isRivalFocused && !isSelected && (
          <circle
            cx={x}
            cy={y}
            r={drawR + 4.2}
            fill="rgba(122, 24, 40, 0.14)"
            stroke="#7A1828"
            strokeWidth={1.8}
            strokeDasharray="2.5 2"
            pointerEvents="none"
          />
        )}

        {/* Hover crisp halo */}
        <circle
          cx={x}
          cy={y}
          r={drawR + 3.1}
          fill="rgba(255, 253, 249, 0.8)"
          stroke="#5C1A2A"
          strokeWidth={1.4}
          opacity={isHovered ? 0.9 : 0}
          className="fp-chip-hover-halo"
          pointerEvents="none"
        />

        {/* Late RSVP bright marigold ring */}
        {isLate && (
          <circle
            cx={x}
            cy={y}
            r={drawR + 2.4}
            fill="none"
            stroke="#FFB703"
            strokeWidth={2.2}
            pointerEvents="none"
          />
        )}

        {/* Elder distinct diamond outer frame */}
        {isElder && (
          <polygon
            points={`${x},${y - elderDiamondR} ${x + elderDiamondR},${y} ${x},${y + elderDiamondR} ${x - elderDiamondR},${y}`}
            fill="none"
            stroke="#B87300"
            strokeWidth={1.7}
            strokeLinejoin="round"
            pointerEvents="none"
          />
        )}

        {/* Main chip body: rounded-square for wheelchair users, circle otherwise */}
        {isWc ? (
          <rect
            x={x - wcBoxSize / 2}
            y={y - wcBoxSize / 2}
            width={wcBoxSize}
            height={wcBoxSize}
            rx={3}
            fill={fill}
            stroke={showFeudBorder ? "#7A1828" : "#084952"}
            strokeWidth={showFeudBorder ? 2.2 : 1.7}
          />
        ) : (
          <circle
            cx={x}
            cy={y}
            r={drawR}
            fill={fill}
            stroke={stroke}
            strokeWidth={strokeW}
          />
        )}

        {/* Minor inner sprout dot highlight */}
        {isMinor && !isElder && !isWc && (
          <circle
            cx={x}
            cy={y}
            r={1.8}
            fill="#EDF9F0"
            pointerEvents="none"
          />
        )}

        {/* Elder warm core gleam */}
        {isElder && !isWc && (
          <circle
            cx={x - 1.5}
            cy={y - 1.5}
            r={1.6}
            fill="#FFF7DC"
            opacity={0.9}
            pointerEvents="none"
          />
        )}

        {/* Wheelchair bold inner white cross (non-color marker) */}
        {isWc && (
          <g pointerEvents="none">
            <line
              x1={x}
              y1={y - 3}
              x2={x}
              y2={y + 3}
              stroke="#FFFFFF"
              strokeWidth={1.5}
              strokeLinecap="round"
            />
            <line
              x1={x - 3}
              y1={y}
              x2={x + 3}
              y2={y}
              stroke="#FFFFFF"
              strokeWidth={1.5}
              strokeLinecap="round"
            />
          </g>
        )}

        {/* Frozen printed-card tiny padlock badge at top-right */}
        {isFrozen && (
          <g transform={`translate(${x + drawR * 0.72}, ${y - drawR * 0.72})`} pointerEvents="none">
            <circle
              cx={0}
              cy={0}
              r={4.2}
              fill="#3E0F1B"
              stroke="#FFFDF9"
              strokeWidth={1}
            />
            <PadlockGlyph x={0} y={0.1} size={5.8} />
          </g>
        )}

        {/* Generous invisible hit target for easy clicking */}
        <circle cx={x} cy={y} r={9.2} fill="transparent" />
      </g>
    );
  };

  const renderFeudArc = (arc: FeudArc) => {
    const { a, b, sameTable, key } = arc;
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const dist = Math.hypot(dx, dy) || 1;
    const mx = (a.x + b.x) / 2;
    const my = (a.y + b.y) / 2;
    // Gentle perpendicular bow so horizontal/vertical lines stay legible.
    const bend = clamp(dist * 0.14, 18, 68);
    const cx = mx - (dy / dist) * bend;
    const cy = my + (dx / dist) * bend;
    // Midpoint of quadratic Bézier at t=0.5
    const lx = 0.25 * a.x + 0.5 * cx + 0.25 * b.x;
    const ly = 0.25 * a.y + 0.5 * cy + 0.25 * b.y;
    const isFocused =
      focusGuestId === a.guest.id || focusGuestId === b.guest.id;
    const pillText = sameTable
      ? `CONFLICT · ${a.tableId}`
      : `${a.tableId} ↔ ${b.tableId} separated`;
    const pillW = sameTable ? 124 : 144;

    return (
      <g key={key} pointerEvents="none">
        <path
          d={`M ${a.x} ${a.y} Q ${cx} ${cy} ${b.x} ${b.y}`}
          fill="none"
          stroke={sameTable ? "#B42318" : "#7A1828"}
          strokeWidth={isFocused ? 2.4 : 1.5}
          strokeDasharray={sameTable ? "4 3" : "6 4.5"}
          opacity={isFocused ? 0.94 : 0.48}
        />
        <circle cx={a.x} cy={a.y} r={3.2} fill="#7A1828" opacity={0.92} />
        <circle cx={b.x} cy={b.y} r={3.2} fill="#7A1828" opacity={0.92} />
        {isFocused && (
          <g transform={`translate(${lx}, ${ly})`}>
            <rect
              x={-pillW / 2}
              y={-11.5}
              width={pillW}
              height={23}
              rx={11.5}
              fill={sameTable ? "#B42318" : "#5C1A2A"}
              stroke="#FFFDF9"
              strokeWidth={1.4}
              opacity={0.96}
            />
            <text
              x={0}
              y={4}
              textAnchor="middle"
              fontSize="10.8"
              fontWeight="700"
              fill="#FFFDF9"
              letterSpacing="0.02em"
            >
              {pillText}
            </text>
          </g>
        )}
      </g>
    );
  };

  const statusGuest = focusGuest ?? selectedGuest;
  const statusTable = statusGuest
    ? assignment[statusGuest.id]
      ? tablesById[assignment[statusGuest.id]] ?? null
      : null
    : hoveredTable;

  return (
    <section className="fp-root" aria-label="Venue seating floor plan">
      <style>{FLOORPLAN_CSS}</style>

      {/* Toolbar */}
      <div className="fp-toolbar">
        <div className="fp-title-group">
          <h2 className="fp-title">
            {venue.name || "Winter Shaadi Pavilion"}
          </h2>
          <span className="fp-dim">
            {widthM}m × {heightM}m · {tables.length} tables
          </span>
          <div className="fp-zone-pills" aria-label="Table warmth zone summary">
            <span className="fp-zone-pill fp-zone-pill--warm">
              <span className="fp-dot" style={{ background: "#D95D39" }} />
              {zoneCounts.warm} warm
            </span>
            <span className="fp-zone-pill fp-zone-pill--neutral">
              <span className="fp-dot" style={{ background: "#B98B3B" }} />
              {zoneCounts.neutral} neutral
            </span>
            <span className="fp-zone-pill fp-zone-pill--draughty">
              <span className="fp-dot" style={{ background: "#4B728E" }} />
              {zoneCounts.draughty} draughty
            </span>
          </div>
        </div>

        <div className="fp-controls">
          <div className="fp-zoom-group" role="group" aria-label="Floor plan zoom controls">
            <button
              type="button"
              className="fp-zoom-btn"
              aria-label="Zoom out floor plan"
              disabled={zoom <= MIN_ZOOM + 0.01}
              onClick={() => applyZoom(zoom - ZOOM_STEP)}
            >
              −
            </button>
            <span className="fp-zoom-readout" aria-live="polite">
              {Math.round(zoom * 100)}%
            </span>
            <button
              type="button"
              className="fp-zoom-btn"
              aria-label="Zoom in floor plan"
              disabled={zoom >= MAX_ZOOM - 0.01}
              onClick={() => applyZoom(zoom + ZOOM_STEP)}
            >
              +
            </button>
            {zoom > MIN_ZOOM + 0.01 && (
              <button
                type="button"
                className="fp-zoom-btn"
                aria-label="Reset floor plan zoom"
                onClick={handleResetZoom}
              >
                Reset
              </button>
            )}
          </div>
          <button
            type="button"
            className={`fp-toggle ${showHeatmap ? "fp-toggle--active" : ""}`}
            aria-pressed={showHeatmap}
            onClick={() => setShowHeatmap((v) => !v)}
          >
            <span className="fp-toggle-dot" />
            Heatmap
          </button>
          {feudArcs.length > 0 && (
            <button
              type="button"
              className={`fp-toggle ${showAllFeuds ? "fp-toggle--active" : ""}`}
              aria-pressed={showAllFeuds}
              onClick={() => setShowAllFeuds((v) => !v)}
            >
              <span className="fp-toggle-dot" />
              Feud Pairs ({feudArcs.length})
            </button>
          )}
        </div>
      </div>

      {/* Move-mode prompt strip */}
      {moveModeGuestId && guestsById[moveModeGuestId] && (
        <div className="fp-move-banner" role="status" aria-live="polite">
          <span>
            Tap or click any table to move{" "}
            <strong>{guestsById[moveModeGuestId].name}</strong> (or press Esc)
          </span>
          {onCancelMoveMode && (
            <button
              type="button"
              className="fp-move-cancel"
              onClick={onCancelMoveMode}
            >
              Cancel move
            </button>
          )}
        </div>
      )}

      {/* Non-overlapping pre-solve status strip */}
      {assignedCount === 0 && (
        <div
          className={`fp-empty-banner ${hasOfflineHeater ? "fp-empty-banner--draught" : ""}`}
          role="status"
        >
          {hasOfflineHeater ? (
            <>
              <span
                className="fp-dot"
                style={{ background: "#4B728E", flexShrink: 0 }}
              />
              <span>
                Heaters offline · Click “Solve Seating” to diagnose draught
                conflicts &amp; see ranked fixes
              </span>
            </>
          ) : (
            <>
              <span
                className="fp-dot"
                style={{ background: "#E89B1C", flexShrink: 0 }}
              />
              <span>
                Hall layout ready · Click “Solve Seating” to seat{" "}
                {guests.length} guests
              </span>
            </>
          )}
        </div>
      )}

      {/* SVG Canvas */}
      <div className="fp-canvas-wrap" data-tour="warmth">
        <svg
          ref={svgRef}
          className={`fp-svg${zoom > 1.001 ? " fp-svg--zoomed" : ""}${isPanning ? " fp-svg--panning" : ""}${dragGuest?.active ? " fp-svg--dragging" : ""}`}
          style={{ touchAction: zoom > 1.001 ? "none" : "pan-y" }}
          viewBox={`${viewBoxX} ${viewBoxY} ${viewBoxW} ${viewBoxH}`}
          role="group"
          aria-label={`${venue.name || "Winter Shaadi Pavilion"} seating floor plan (${widthM} by ${heightM} meters): ${tables.length} tables (${zoneCounts.warm} warm, ${zoneCounts.neutral} neutral, ${zoneCounts.draughty} draughty), ${assignedCount} of ${guests.length} guests seated, ${activeHeaterCount} active heaters, central accessible aisle${hasSearchFilter ? `, ${searchMatchCount} search matches highlighted` : ""}`}
          onMouseLeave={() => {
            setHoveredGuestId(null);
            setHoveredTable(null);
          }}
          onPointerDown={(e: ReactPointerEvent<SVGSVGElement>) => {
            pointersRef.current.set(e.pointerId, {
              clientX: e.clientX,
              clientY: e.clientY,
            });
            if (pointersRef.current.size === 2) {
              const pts = Array.from(pointersRef.current.values());
              const dist = Math.hypot(
                pts[1].clientX - pts[0].clientX,
                pts[1].clientY - pts[0].clientY
              );
              const mid = clientToSvg(
                (pts[0].clientX + pts[1].clientX) / 2,
                (pts[0].clientY + pts[1].clientY) / 2
              );
              pinchRef.current = {
                startDist: Math.max(dist, 10),
                startZoom: zoom,
                anchorSvgX: mid.x,
                anchorSvgY: mid.y,
              };
              panRef.current = null;
              setIsPanning(false);
              setDragGuest(null);
              return;
            }
            if (
              zoom > 1.001 &&
              !dragRef.current &&
              e.pointerType !== "mouse"
            ) {
              panRef.current = {
                pointerId: e.pointerId,
                startClientX: e.clientX,
                startClientY: e.clientY,
                startPanX: pan.x,
                startPanY: pan.y,
              };
              setIsPanning(true);
            } else if (
              zoom > 1.001 &&
              !dragRef.current &&
              e.button === 0 &&
              e.target === e.currentTarget
            ) {
              panRef.current = {
                pointerId: e.pointerId,
                startClientX: e.clientX,
                startClientY: e.clientY,
                startPanX: pan.x,
                startPanY: pan.y,
              };
              setIsPanning(true);
            }
          }}
          onPointerMove={(e: ReactPointerEvent<SVGSVGElement>) => {
            if (pointersRef.current.has(e.pointerId)) {
              pointersRef.current.set(e.pointerId, {
                clientX: e.clientX,
                clientY: e.clientY,
              });
            }
            if (pointersRef.current.size === 2 && pinchRef.current) {
              const pts = Array.from(pointersRef.current.values());
              const dist = Math.hypot(
                pts[1].clientX - pts[0].clientX,
                pts[1].clientY - pts[0].clientY
              );
              const nextZoom =
                pinchRef.current.startZoom *
                (dist / pinchRef.current.startDist);
              applyZoom(
                nextZoom,
                pinchRef.current.anchorSvgX,
                pinchRef.current.anchorSvgY
              );
              return;
            }
            const activeDrag = dragRef.current;
            if (activeDrag && activeDrag.pointerId === e.pointerId) {
              const dist = Math.hypot(
                e.clientX - activeDrag.startClientX,
                e.clientY - activeDrag.startClientY
              );
              const isNowActive = activeDrag.active || dist > DRAG_THRESHOLD_PX;
              if (isNowActive) {
                if (!activeDrag.active) {
                  try {
                    e.currentTarget.setPointerCapture(e.pointerId);
                  } catch {
                    // Ignore synthetic pointer events without active capture target
                  }
                }
                const pt = clientToSvg(e.clientX, e.clientY);
                const targetId = findNearestTableId(pt.x, pt.y);
                setDragGuest({
                  ...activeDrag,
                  active: true,
                  curX: pt.x,
                  curY: pt.y,
                  targetTableId: targetId,
                });
              }
              return;
            }
            const pState = panRef.current;
            if (pState && pState.pointerId === e.pointerId && svgRef.current) {
              const rect = svgRef.current.getBoundingClientRect();
              if (rect.width > 0 && rect.height > 0) {
                const dxSvg =
                  ((e.clientX - pState.startClientX) / rect.width) * viewBoxW;
                const dySvg =
                  ((e.clientY - pState.startClientY) / rect.height) * viewBoxH;
                setPan(
                  clampPan(
                    pState.startPanX - dxSvg,
                    pState.startPanY - dySvg,
                    zoom
                  )
                );
              }
            }
          }}
          onPointerUp={(e: ReactPointerEvent<SVGSVGElement>) => {
            pointersRef.current.delete(e.pointerId);
            if (pointersRef.current.size < 2) {
              pinchRef.current = null;
            }
            const activeDrag = dragRef.current;
            if (activeDrag && activeDrag.pointerId === e.pointerId) {
              if (activeDrag.active) {
                suppressClickRef.current = true;
                if (
                  onMoveGuest &&
                  activeDrag.targetTableId &&
                  activeDrag.targetTableId !== activeDrag.fromTableId
                ) {
                  onMoveGuest(activeDrag.guestId, activeDrag.targetTableId);
                }
              }
              setDragGuest(null);
            }
            if (panRef.current?.pointerId === e.pointerId) {
              panRef.current = null;
              setIsPanning(false);
            }
          }}
          onPointerCancel={(e: ReactPointerEvent<SVGSVGElement>) => {
            pointersRef.current.delete(e.pointerId);
            if (pointersRef.current.size < 2) pinchRef.current = null;
            if (dragRef.current?.pointerId === e.pointerId) setDragGuest(null);
            if (panRef.current?.pointerId === e.pointerId) {
              panRef.current = null;
              setIsPanning(false);
            }
          }}
        >
          <defs>
            <clipPath id="fp-floor-clip">
              <rect
                x={PAD_X}
                y={PAD_TOP}
                width={floorW}
                height={floorH}
                rx={10}
              />
            </clipPath>

            <filter
              id="fp-heat-blur"
              filterUnits="userSpaceOnUse"
              x={PAD_X - 40}
              y={PAD_TOP - 40}
              width={floorW + 80}
              height={floorH + 80}
            >
              <feGaussianBlur stdDeviation="24" />
            </filter>

            <filter id="fp-table-shadow" x="-30%" y="-30%" width="160%" height="160%">
              <feDropShadow
                dx="0"
                dy="2"
                stdDeviation="2.5"
                floodColor="#3E0F1B"
                floodOpacity="0.14"
              />
            </filter>

            <radialGradient id="fp-heater-glow" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="#F5B841" stopOpacity="0.62" />
              <stop offset="52%" stopColor="#D95D39" stopOpacity="0.28" />
              <stop offset="100%" stopColor="#D95D39" stopOpacity="0" />
            </radialGradient>

            <radialGradient id="fp-heater-core" cx="38%" cy="34%" r="65%">
              <stop offset="0%" stopColor="#FFD76A" />
              <stop offset="55%" stopColor="#E89B1C" />
              <stop offset="100%" stopColor="#C94B27" />
            </radialGradient>

            <radialGradient id="fp-tbl-warm" cx="40%" cy="35%" r="70%">
              <stop offset="0%" stopColor="#FFFDF8" />
              <stop offset="100%" stopColor="#FDEBD0" />
            </radialGradient>

            <radialGradient id="fp-tbl-neutral" cx="40%" cy="35%" r="70%">
              <stop offset="0%" stopColor="#FFFDF9" />
              <stop offset="100%" stopColor="#F4EBDA" />
            </radialGradient>

            <radialGradient id="fp-tbl-draughty" cx="40%" cy="35%" r="70%">
              <stop offset="0%" stopColor="#F8FBFD" />
              <stop offset="100%" stopColor="#DEECF4" />
            </radialGradient>

            <linearGradient id="fp-aisle-grad" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#E8D8BC" stopOpacity="0.32" />
              <stop offset="50%" stopColor="#F7EFE0" stopOpacity="0.58" />
              <stop offset="100%" stopColor="#E8D8BC" stopOpacity="0.32" />
            </linearGradient>

            <pattern
              id="fp-aisle-motif"
              width="36"
              height="36"
              patternUnits="userSpaceOnUse"
            >
              <path
                d="M 18 4 L 24 18 L 18 32 L 12 18 Z"
                fill="none"
                stroke="#C19A4B"
                strokeWidth="0.7"
                opacity="0.22"
              />
            </pattern>

            <pattern
              id="fp-draught-hatch"
              width="8"
              height="8"
              patternUnits="userSpaceOnUse"
              patternTransform="rotate(45)"
            >
              <line
                x1="0"
                y1="0"
                x2="0"
                y2="8"
                stroke="#3E6E91"
                strokeWidth="1.4"
                opacity="0.22"
              />
            </pattern>
          </defs>

          {/* Subtle pavilion exterior margin label */}
          <text
            x={PAD_X}
            y={22}
            fontSize="12"
            fontWeight="700"
            fill="#5E4237"
            letterSpacing="0.12em"
          >
            {activeHeaterCount > 0
              ? `HEATED MARQUEE · ${activeHeaterCount} HEATER${activeHeaterCount === 1 ? "" : "S"} ON`
              : "HEATERS OFFLINE · WINTER DRAUGHT ACTIVE"}
          </text>
          <text
            x={PAD_X + floorW}
            y={22}
            textAnchor="end"
            fontSize="11.5"
            fontWeight="600"
            fill="#5E4237"
            letterSpacing="0.04em"
          >
            {assignedCount}/{guests.length} seated · 1m scale grid
          </text>

          {/* Outer royal marquee wall shadow & base floor */}
          <rect
            x={PAD_X - 8}
            y={PAD_TOP - 8}
            width={floorW + 16}
            height={floorH + 16}
            rx={15}
            fill="#FBF6EE"
            stroke="#3E0F1B"
            strokeWidth={3.5}
          />
          <rect
            x={PAD_X}
            y={PAD_TOP}
            width={floorW}
            height={floorH}
            rx={10}
            fill={activeHeaterCount === 0 ? "#ECF2F6" : "#FBF6EE"}
          />

          {/* Smooth blurred warmth heatmap clipped to floor */}
          {showHeatmap && heatmapRects.length > 0 && (
            <g clipPath="url(#fp-floor-clip)" pointerEvents="none">
              <g filter="url(#fp-heat-blur)">
                {heatmapRects.map((cell) => (
                  <rect
                    key={cell.key}
                    x={cell.x}
                    y={cell.y}
                    width={cell.w}
                    height={cell.h}
                    fill={cell.fill}
                  />
                ))}
              </g>
            </g>
          )}

          {/* Subtle fallback heater warmth halos if grid not loaded */}
          {showHeatmap && heatmapRects.length === 0 && (
            <g clipPath="url(#fp-floor-clip)" pointerEvents="none">
              {venue.fixtures
                .filter((f) => f.type === "heater" && f.enabled)
                .map((h) => (
                  <circle
                    key={`hg-${h.id}`}
                    cx={toX(h.x)}
                    cy={toY(h.y)}
                    r={190}
                    fill="url(#fp-heater-glow)"
                  />
                ))}
            </g>
          )}

          {/* Subtle meter reference grid */}
          <g clipPath="url(#fp-floor-clip)" opacity={0.18} pointerEvents="none">
            {gridLinesX.map((xm) => (
              <line
                key={`gx-${xm}`}
                x1={toX(xm)}
                y1={PAD_TOP}
                x2={toX(xm)}
                y2={PAD_TOP + floorH}
                stroke="#7A5B47"
                strokeWidth={0.9}
                strokeDasharray="3 5"
              />
            ))}
            {gridLinesY.map((ym) => (
              <line
                key={`gy-${ym}`}
                x1={PAD_X}
                y1={toY(ym)}
                x2={PAD_X + floorW}
                y2={toY(ym)}
                stroke="#7A5B47"
                strokeWidth={0.9}
                strokeDasharray="3 5"
              />
            ))}
          </g>

          {/* Central accessible aisle band */}
          {aisleW > 0 && (
            <g clipPath="url(#fp-floor-clip)" pointerEvents="none">
              <rect
                x={aisleLeft}
                y={PAD_TOP}
                width={aisleW}
                height={floorH}
                fill="url(#fp-aisle-grad)"
              />
              <rect
                x={aisleLeft}
                y={PAD_TOP}
                width={aisleW}
                height={floorH}
                fill="url(#fp-aisle-motif)"
              />
              <line
                x1={aisleLeft}
                y1={PAD_TOP}
                x2={aisleLeft}
                y2={PAD_TOP + floorH}
                stroke="#B88732"
                strokeWidth={1.6}
                strokeDasharray="8 6"
                opacity={0.75}
              />
              <line
                x1={aisleRight}
                y1={PAD_TOP}
                x2={aisleRight}
                y2={PAD_TOP + floorH}
                stroke="#B88732"
                strokeWidth={1.6}
                strokeDasharray="8 6"
                opacity={0.75}
              />

              {/* Top & bottom wheelchair markers on aisle runner */}
              <g transform={`translate(${aisleMidX}, ${PAD_TOP + 92})`}>
                <circle
                  cx={0}
                  cy={0}
                  r={15}
                  fill="rgba(14, 124, 139, 0.12)"
                  stroke="#0E7C8B"
                  strokeWidth={1.4}
                />
                <WheelchairGlyph x={0} y={0} size={17} color="#0E6F7D" strokeWidth={1.9} />
              </g>

              <g transform={`translate(${aisleMidX}, ${PAD_TOP + floorH - 92})`}>
                <circle
                  cx={0}
                  cy={0}
                  r={15}
                  fill="rgba(14, 124, 139, 0.12)"
                  stroke="#0E7C8B"
                  strokeWidth={1.4}
                />
                <WheelchairGlyph x={0} y={0} size={17} color="#0E6F7D" strokeWidth={1.9} />
              </g>

              {/* Rotated crisp aisle caption */}
              <g
                transform={`translate(${aisleMidX}, ${PAD_TOP + floorH / 2}) rotate(-90)`}
              >
                <text
                  x={0}
                  y={5.5}
                  textAnchor="middle"
                  fontSize="15.5"
                  fontWeight="700"
                  fill="#6B4914"
                  letterSpacing="0.32em"
                  opacity={0.9}
                >
                  ACCESSIBLE AISLE
                </text>
              </g>

              {/* Ornamental diamonds flanking aisle label */}
              <polygon
                points={`${aisleMidX},${PAD_TOP + 148} ${aisleMidX + 5},${PAD_TOP + 155} ${aisleMidX},${PAD_TOP + 162} ${aisleMidX - 5},${PAD_TOP + 155}`}
                fill="#C19A4B"
                opacity={0.6}
              />
              <polygon
                points={`${aisleMidX},${PAD_TOP + floorH - 162} ${aisleMidX + 5},${PAD_TOP + floorH - 155} ${aisleMidX},${PAD_TOP + floorH - 148} ${aisleMidX - 5},${PAD_TOP + floorH - 155}`}
                fill="#C19A4B"
                opacity={0.6}
              />
            </g>
          )}

          {/* Inner brass pavilion trim line + corner filigree */}
          <rect
            x={PAD_X}
            y={PAD_TOP}
            width={floorW}
            height={floorH}
            rx={10}
            fill="none"
            stroke="#C19A4B"
            strokeWidth={1.4}
            opacity={0.85}
            pointerEvents="none"
          />
          {(
            [
              { x: PAD_X, y: PAD_TOP },
              { x: PAD_X + floorW, y: PAD_TOP },
              { x: PAD_X, y: PAD_TOP + floorH },
              { x: PAD_X + floorW, y: PAD_TOP + floorH },
            ] as Point[]
          ).map((pt, i) => (
            <g key={`corner-${i}`} transform={`translate(${pt.x}, ${pt.y})`} pointerEvents="none">
              <circle r={7} fill="#5C1A2A" stroke="#E8B85B" strokeWidth={1.5} />
              <polygon points="0,-3.5 3.5,0 0,3.5 -3.5,0" fill="#F5B841" />
            </g>
          ))}

          {/* Fixtures: doors & windows first, heaters after tables for crisp readability */}
          {doorWindowFixtures.map(renderFixture)}

          {/* Tables */}
          {tables.map(renderTable)}

          {/* Heaters positioned cleanly between table rows */}
          {heaterFixtures.map(renderFixture)}

          {/* Guest chips arranged around tables */}
          {positionedGuests.map(renderGuestChip)}

          {/* Feud arcs overlay */}
          {visibleFeudArcs.map(renderFeudArc)}

          {/* Floating drag ghost pill */}
          {dragGuest?.active && (
            <g
              transform={`translate(${dragGuest.curX}, ${dragGuest.curY - 18})`}
              pointerEvents="none"
            >
              <rect
                x={-68}
                y={-13}
                width={136}
                height={26}
                rx={13}
                fill="#5C1A2A"
                stroke="#F5B841"
                strokeWidth={2}
                opacity={0.96}
              />
              <text
                x={0}
                y={4}
                textAnchor="middle"
                fontSize="10.5"
                fontWeight="700"
                fill="#FFFDF9"
              >
                {dragGuest.name.slice(0, 14)}
                {dragGuest.targetTableId ? ` → ${dragGuest.targetTableId}` : ""}
              </text>
            </g>
          )}

          {/* Bottom meter axis footnote */}
          <text
            x={PAD_X}
            y={vbH - 9}
            fontSize="10.8"
            fontWeight="600"
            fill="#5E4237"
          >
            0m
          </text>
          <text
            x={PAD_X + floorW / 2}
            y={vbH - 9}
            textAnchor="middle"
            fontSize="10.8"
            fontWeight="600"
            fill="#5E4237"
            letterSpacing="0.06em"
          >
            WEST / EAST PAVILION · {widthM}m SPAN
          </text>
          <text
            x={PAD_X + floorW}
            y={vbH - 9}
            textAnchor="end"
            fontSize="10.8"
            fontWeight="600"
            fill="#5E4237"
          >
            {widthM}m
          </text>
        </svg>
      </div>

      {/* Live hover / selection readout strip */}
      <div className="fp-status-bar" aria-live="polite">
        {statusGuest ? (
          <>
            <div>
              <strong style={{ color: "#3E0F1B" }}>{statusGuest.name}</strong>
              {statusGuest.relation_note ? ` (${statusGuest.relation_note})` : ""}
              {" · "}
              {statusTable
                ? `${statusTable.label || statusTable.id} (${statusTable.zone})`
                : "Unseated"}
              {` · Age ${statusGuest.age}`}
            </div>
            <div className="fp-status-tags">
              {isElderGuest(statusGuest) && (
                <span className="fp-mini-tag fp-mini-tag--elder">Elder</span>
              )}
              {statusGuest.wheelchair && (
                <span className="fp-mini-tag fp-mini-tag--wc">Wheelchair (2 seats)</span>
              )}
              {isMinorGuest(statusGuest) && (
                <span className="fp-mini-tag fp-mini-tag--minor">Minor</span>
              )}
              {frozenIds.has(statusGuest.id) && (
                <span className="fp-mini-tag fp-mini-tag--frozen">Frozen</span>
              )}
              {(newGuestIds.has(statusGuest.id) || statusGuest.is_late_rsvp) && (
                <span className="fp-mini-tag fp-mini-tag--late">Late RSVP</span>
              )}
              {movedGuestIds.has(statusGuest.id) && (
                <span className="fp-mini-tag fp-mini-tag--moved">Moved</span>
              )}
              {(statusGuest.feud_ids?.length ?? 0) > 0 && (
                <span className="fp-mini-tag fp-mini-tag--feud">
                  Feud ({statusGuest.feud_ids!.length})
                </span>
              )}
            </div>
          </>
        ) : statusTable ? (
          <>
            <div>
              <strong style={{ color: "#3E0F1B" }}>
                {statusTable.label || statusTable.id}
              </strong>
              {" · "}
              {statusTable.zone.toUpperCase()} zone (warmth{" "}
              {statusTable.warmth >= 0
                ? `+${statusTable.warmth.toFixed(2)}`
                : statusTable.warmth.toFixed(2)}
              ) · {seatLoadByTable[statusTable.id] ?? 0}/{statusTable.capacity}{" "}
              seat-equiv
              {statusTable.accessible ? " · Accessible aisle table" : ""}
            </div>
            <span className="fp-status-hint">Click table or any guest dot</span>
          </>
        ) : (
          <>
            <span className="fp-status-hint">
              Click any guest dot to inspect “Why here?” & rival separation; click a
              table to highlight it.
            </span>
            {showHeatmap && warmthGrid && (
              <span className="fp-status-hint">
                Heat field: {warmthGrid.min_val.toFixed(1)} to{" "}
                {warmthGrid.max_val.toFixed(1)}
              </span>
            )}
          </>
        )}
      </div>

      {/* Compact visual legend */}
      <div className="fp-legend" aria-label="Floor plan legend">
        <div className="fp-legend-group">
          <span className="fp-legend-item">
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
              <circle cx="7" cy="7" r="5.6" fill="#C74722" stroke="#FFFDF9" strokeWidth="1" />
              <WarmFlameGlyph x={7} y={7} size={7.8} color="#FFFDF5" />
            </svg>
            Warm
          </span>
          <span className="fp-legend-item">
            <svg width="13" height="13" viewBox="0 0 14 14" aria-hidden="true">
              <circle cx="7" cy="7" r="5" fill="#FFFBF3" stroke="#B98B3B" strokeWidth="2.4" />
            </svg>
            Neutral
          </span>
          <span className="fp-legend-item">
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
              <circle cx="7" cy="7" r="5.6" fill="#355F7D" stroke="#FFFDF9" strokeWidth="1" />
              <ColdSnowGlyph x={7} y={7} size={7.6} color="#FFFFFF" />
            </svg>
            Draughty (hatched)
          </span>
          <span className="fp-legend-item">
            <svg width="13" height="13" viewBox="0 0 14 14" aria-hidden="true">
              <circle cx="7" cy="7" r="5" fill="#FFFBF3" stroke="#B98B3B" strokeWidth="1.8" strokeDasharray="3 1.8" />
              <text x="7" y="9.4" textAnchor="middle" fontSize="6.5" fontWeight="800" fill="#5C1A2A">R</text>
            </svg>
            Reserve
          </span>
        </div>

        <span className="fp-legend-divider" aria-hidden="true" />

        <div className="fp-legend-group">
          <span className="fp-legend-item">
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
              <circle cx="7" cy="7" r="5" fill="#E89B1C" stroke="#8F2811" strokeWidth="1.2" />
              <circle cx="7" cy="7" r="2" fill="#FFF3C4" />
            </svg>
            Heater On
          </span>
          <span className="fp-legend-item">
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
              <circle cx="7" cy="7" r="5" fill="#E3E8EC" stroke="#6E7A84" strokeWidth="1.2" strokeDasharray="2.5 1.8" />
              <line x1="3.8" y1="3.8" x2="10.2" y2="10.2" stroke="#525E66" strokeWidth="1.4" />
            </svg>
            Heater Off
          </span>
          <span className="fp-legend-item">
            <svg width="16" height="13" viewBox="0 0 16 13" aria-hidden="true">
              <rect x="1" y="2" width="14" height="5" fill="#D8EAF3" stroke="#4B728E" strokeWidth="1.1" />
              <path d="M5 9 L8 12 L11 9" fill="none" stroke="#3A6B8C" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            Door / Window
          </span>
          <span className="fp-legend-item">
            <svg width="13" height="13" viewBox="0 0 14 14" aria-hidden="true">
              <circle cx="7" cy="7" r="6" fill="#0E7C8B" />
              <WheelchairGlyph x={7} y={7} size={9.5} color="#FFFFFF" strokeWidth={1.8} />
            </svg>
            Accessible
          </span>
        </div>

        <span className="fp-legend-divider" aria-hidden="true" />

        <div className="fp-legend-group">
          <span className="fp-legend-item">
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
              <polygon points="7,0.8 13.2,7 7,13.2 0.8,7" fill="none" stroke="#B87300" strokeWidth="1.3" />
              <circle cx="7" cy="7" r="3.6" fill="#E09214" stroke="#8F5300" strokeWidth="0.9" />
            </svg>
            Elder
          </span>
          <span className="fp-legend-item">
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
              <rect x="2.2" y="2.2" width="9.6" height="9.6" rx="2.4" fill="#137D8C" stroke="#084952" strokeWidth="1.1" />
              <line x1="7" y1="4.4" x2="7" y2="9.6" stroke="#FFFFFF" strokeWidth="1.3" strokeLinecap="round" />
              <line x1="4.4" y1="7" x2="9.6" y2="7" stroke="#FFFFFF" strokeWidth="1.3" strokeLinecap="round" />
            </svg>
            Wheelchair
          </span>
          <span className="fp-legend-item">
            <svg width="13" height="13" viewBox="0 0 14 14" aria-hidden="true">
              <circle cx="7" cy="7" r="3.6" fill="#4F8F5C" stroke="#265931" strokeWidth="1" />
              <circle cx="7" cy="7" r="1.2" fill="#EDF9F0" />
            </svg>
            Minor
          </span>
          <span className="fp-legend-item">
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
              <circle cx="5.6" cy="8.2" r="3.8" fill="#8B695E" />
              <circle cx="9.6" cy="4.4" r="3.8" fill="#3E0F1B" stroke="#FFFDF9" strokeWidth="0.9" />
              <PadlockGlyph x={9.6} y={4.5} size={5.2} />
            </svg>
            Frozen
          </span>
          <span className="fp-legend-item">
            <svg width="13" height="13" viewBox="0 0 14 14" aria-hidden="true">
              <circle cx="7" cy="7" r="5.4" fill="none" stroke="#FFB703" strokeWidth="2" />
              <circle cx="7" cy="7" r="3.2" fill="#96766B" />
            </svg>
            Late RSVP
          </span>
          <span className="fp-legend-item">
            <svg width="13" height="13" viewBox="0 0 14 14" aria-hidden="true">
              <circle cx="7" cy="7" r="5.7" fill="none" stroke="#D95D39" strokeWidth="1.4" strokeDasharray="2.5 1.8" />
              <circle cx="7" cy="7" r="3.4" fill="#96766B" />
            </svg>
            Moved
          </span>
          <span className="fp-legend-item">
            <svg width="18" height="11" viewBox="0 0 18 11" aria-hidden="true">
              <line x1="1" y1="5.5" x2="17" y2="5.5" stroke="#7A1828" strokeWidth="1.8" strokeDasharray="3.5 2.5" />
            </svg>
            Feud Link
          </span>
        </div>
      </div>
    </section>
  );
});
