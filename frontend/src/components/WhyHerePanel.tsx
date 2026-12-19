import type { CSSProperties, ReactNode } from "react";
import {
  Accessibility,
  AlertTriangle,
  ArrowRight,
  Baby,
  CheckCircle2,
  Clock,
  Compass,
  Flame,
  Lock,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Thermometer,
  Unlock,
  Users,
  Utensils,
  Wind,
  X,
} from "lucide-react";
import type { Diet, Side, WarmthZone, WhyHerePanelProps } from "../types";

const SIDE_META: Record<Side, { label: string; bg: string; fg: string; border: string }> = {
  bride: {
    label: "Bride's Side",
    bg: "#F9E7EC",
    fg: "#5C1A2A",
    border: "#E3B8C4",
  },
  groom: {
    label: "Groom's Side",
    bg: "#FDF0D8",
    fg: "#7A4500",
    border: "#EED09A",
  },
  both: {
    label: "Both Sides",
    bg: "#F3EDE2",
    fg: "#4C3B2A",
    border: "#D8C9B2",
  },
};

const DIET_META: Record<Diet, { label: string; bg: string; fg: string; border: string }> = {
  veg: {
    label: "Vegetarian",
    bg: "#E7F2EA",
    fg: "#23533A",
    border: "#BDD9C5",
  },
  jain: {
    label: "Jain",
    bg: "#FBF3DC",
    fg: "#6E4A06",
    border: "#E8D093",
  },
  non_veg: {
    label: "Non-Veg",
    bg: "#F9E9E4",
    fg: "#812B1B",
    border: "#E6C1B5",
  },
};

const ZONE_META: Record<WarmthZone, { label: string; bg: string; fg: string; border: string }> = {
  warm: {
    label: "Warm Zone",
    bg: "#FDEAE3",
    fg: "#9A3418",
    border: "#EDB6A2",
  },
  neutral: {
    label: "Neutral Zone",
    bg: "#F6EFE2",
    fg: "#5A4426",
    border: "#DECBA9",
  },
  draughty: {
    label: "Draughty Zone",
    bg: "#E5EEF4",
    fg: "#294F6A",
    border: "#B5CEDF",
  },
};

function pickReasonIcon(text: string): ReactNode {
  const lower = text.toLowerCase();
  const iconStyle = { flexShrink: 0, marginTop: 2 } as const;
  if (lower.includes("frozen") || lower.includes("printed")) {
    return <Lock size={14} color="var(--maroon, #5C1A2A)" style={iconStyle} />;
  }
  if (lower.includes("wheelchair") || lower.includes("aisle") || lower.includes("accessible")) {
    return <Accessibility size={14} color="#17616E" style={iconStyle} />;
  }
  if (lower.includes("feud") || lower.includes("apart") || lower.includes("separated")) {
    return <ShieldCheck size={14} color="#23533A" style={iconStyle} />;
  }
  if (lower.includes("draught") || lower.includes("door") || lower.includes("window")) {
    return <Wind size={14} color="var(--draught, #4B728E)" style={iconStyle} />;
  }
  if (lower.includes("warm") || lower.includes("heater")) {
    return <Flame size={14} color="var(--terracotta, #D95D39)" style={iconStyle} />;
  }
  if (lower.includes("guardian") || lower.includes("minor") || lower.includes("child")) {
    return <Baby size={14} color="#7A4500" style={iconStyle} />;
  }
  if (lower.includes("diet") || lower.includes("jain") || lower.includes("veg")) {
    return <Utensils size={14} color="var(--sage, #4A6B53)" style={iconStyle} />;
  }
  if (lower.includes("family") || lower.includes("friend") || lower.includes("co-seated") || lower.includes("near ")) {
    return <Users size={14} color="var(--maroon, #5C1A2A)" style={iconStyle} />;
  }
  if (lower.includes("moved from")) {
    return <ArrowRight size={14} color="#9A5B00" style={iconStyle} />;
  }
  if (lower.includes("late rsvp")) {
    return <Clock size={14} color="#9A5B00" style={iconStyle} />;
  }
  return <CheckCircle2 size={14} color="var(--sage, #4A6B53)" style={iconStyle} />;
}

const cardStyle: CSSProperties = {
  background: "var(--ivory-card, #FFFDF9)",
  border: "1px solid #E3D3BE",
  borderTop: "4px solid var(--maroon, #5C1A2A)",
  borderRadius: 14,
  padding: 18,
  boxShadow: "0 10px 28px rgba(62, 15, 27, 0.08)",
  fontFamily: "var(--font-sans, 'Plus Jakarta Sans', system-ui, sans-serif)",
  color: "#2C1418",
  transition: "box-shadow 180ms ease, border-color 180ms ease",
  minWidth: 0,
  maxWidth: "100%",
  boxSizing: "border-box",
};

const pillBase: CSSProperties = {
  display: "inline-flex",
  alignItems: "center",
  gap: 5,
  padding: "3px 9px",
  borderRadius: 999,
  fontSize: 12,
  fontWeight: 600,
  lineHeight: 1.35,
  border: "1px solid transparent",
  maxWidth: "100%",
  overflowWrap: "anywhere",
};

export function WhyHerePanel({
  guest,
  table,
  reasons,
  isFrozen,
  onToggleFreeze,
  onClose,
  assignment,
  guestsById,
}: WhyHerePanelProps) {
  const side = guest.side ?? "both";
  const diet = guest.diet ?? "veg";
  const sideMeta = SIDE_META[side];
  const dietMeta = DIET_META[diet];
  const isElder = Boolean(guest.is_elder || guest.age >= 70);
  const isMinor = Boolean(guest.is_minor || guest.age < 18);
  const feudIds = guest.feud_ids ?? [];
  const guestTableId = assignment[guest.id] ?? table?.id ?? null;

  return (
    <section aria-label="Guest explanation panel" style={cardStyle}>
      {/* Header */}
      <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 12 }}>
        <div style={{ minWidth: 0 }}>
          <div
            style={{
              fontSize: 11,
              fontWeight: 700,
              letterSpacing: "0.09em",
              textTransform: "uppercase",
              color: "var(--maroon, #5C1A2A)",
              marginBottom: 4,
              display: "flex",
              alignItems: "center",
              gap: 6,
            }}
          >
            <Compass size={13} aria-hidden="true" />
            Seat Inspector
          </div>
          <h2
            style={{
              margin: 0,
              fontFamily: "var(--font-display, 'Playfair Display', Georgia, serif)",
              fontSize: 22,
              lineHeight: 1.2,
              color: "var(--maroon-deep, #3E0F1B)",
              wordBreak: "break-word",
            }}
          >
            {guest.name}
          </h2>
          {guest.relation_note ? (
            <p style={{ margin: "3px 0 0", fontSize: 13, fontWeight: 600, color: "#5C433A" }}>
              {guest.relation_note}
            </p>
          ) : null}
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close guest inspector"
          title="Close"
          style={{
            flexShrink: 0,
            width: 32,
            height: 32,
            borderRadius: 999,
            border: "1px solid #DFCEB7",
            background: "#FBF6EE",
            color: "#3E0F1B",
            display: "inline-flex",
            alignItems: "center",
            justifyContent: "center",
            cursor: "pointer",
            transition: "background 150ms ease, border-color 150ms ease",
          }}
        >
          <X size={16} aria-hidden="true" />
        </button>
      </div>

      {/* Identity metadata strip */}
      <div
        style={{
          marginTop: 12,
          padding: "8px 10px",
          borderRadius: 10,
          background: "var(--ivory, #FBF6EE)",
          border: "1px solid #EADBC6",
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(84px, 1fr))",
          gap: 8,
          fontSize: 12,
        }}
      >
        <div style={{ minWidth: 0 }}>
          <div style={{ color: "#5C433A", fontSize: 11, fontWeight: 600 }}>Guest ID</div>
          <div style={{ fontWeight: 700, fontVariantNumeric: "tabular-nums", overflowWrap: "anywhere" }}>{guest.id}</div>
        </div>
        <div style={{ minWidth: 0 }}>
          <div style={{ color: "#5C433A", fontSize: 11, fontWeight: 600 }}>Family</div>
          <div style={{ fontWeight: 700, overflowWrap: "anywhere" }} title={guest.family_id}>
            {guest.family_id}
          </div>
        </div>
        <div style={{ minWidth: 0 }}>
          <div style={{ color: "#5C433A", fontSize: 11, fontWeight: 600 }}>Age</div>
          <div style={{ fontWeight: 700, fontVariantNumeric: "tabular-nums" }}>{guest.age} yrs</div>
        </div>
      </div>

      {/* Badges & tags */}
      <div style={{ marginTop: 12, display: "flex", flexWrap: "wrap", gap: 6 }}>
        {isFrozen ? (
          <span
            style={{
              ...pillBase,
              background: "var(--maroon, #5C1A2A)",
              color: "#FFFDF9",
              borderColor: "var(--maroon-deep, #3E0F1B)",
            }}
          >
            <Lock size={11} aria-hidden="true" />
            Frozen Card
          </span>
        ) : null}
        <span style={{ ...pillBase, background: sideMeta.bg, color: sideMeta.fg, borderColor: sideMeta.border }}>
          {sideMeta.label}
        </span>
        <span style={{ ...pillBase, background: dietMeta.bg, color: dietMeta.fg, borderColor: dietMeta.border }}>
          <Utensils size={11} aria-hidden="true" />
          {dietMeta.label}
        </span>
        {isElder ? (
          <span
            style={{
              ...pillBase,
              background: "#FDF0CE",
              color: "#6C4300",
              borderColor: "#E8C66D",
            }}
          >
            <Flame size={11} aria-hidden="true" />
            Elder 70+
          </span>
        ) : null}
        {guest.wheelchair ? (
          <span
            style={{
              ...pillBase,
              background: "#E2F2F4",
              color: "#114E59",
              borderColor: "#A5D4DC",
            }}
          >
            <Accessibility size={11} aria-hidden="true" />
            Wheelchair · 2 seats
          </span>
        ) : null}
        {isMinor ? (
          <span
            style={{
              ...pillBase,
              background: "#F4EDE2",
              color: "#523B26",
              borderColor: "#D6C3A8",
            }}
          >
            <Baby size={11} aria-hidden="true" />
            Minor
          </span>
        ) : null}
        {guest.is_late_rsvp ? (
          <span
            style={{
              ...pillBase,
              background: "#FFF2D6",
              color: "#7C4200",
              borderColor: "#E89B1C",
            }}
          >
            <Sparkles size={11} aria-hidden="true" />
            Late RSVP
          </span>
        ) : null}
        {feudIds.length > 0 ? (
          <span
            style={{
              ...pillBase,
              background: "#FBE8EB",
              color: "#7A1629",
              borderColor: "#E2B1BA",
            }}
          >
            <ShieldAlert size={11} aria-hidden="true" />
            Feud pair ({feudIds.length})
          </span>
        ) : null}
      </div>

      {/* Assigned table card */}
      <div
        style={{
          marginTop: 14,
          padding: 12,
          borderRadius: 12,
          background: "#FAF3E7",
          border: "1px solid #E2CEB0",
        }}
      >
        <div
          style={{
            fontSize: 11,
            fontWeight: 700,
            letterSpacing: "0.06em",
            textTransform: "uppercase",
            color: "#5C433A",
            marginBottom: 6,
          }}
        >
          Assigned Table
        </div>
        {table ? (
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10, flexWrap: "wrap" }}>
            <div style={{ display: "flex", alignItems: "baseline", gap: 8, flexWrap: "wrap" }}>
              <span
                style={{
                  fontFamily: "var(--font-display, 'Playfair Display', Georgia, serif)",
                  fontSize: 22,
                  fontWeight: 700,
                  color: "var(--maroon-deep, #3E0F1B)",
                  fontVariantNumeric: "tabular-nums",
                }}
              >
                {table.id}
              </span>
              {table.label && table.label !== table.id ? (
                <span style={{ fontSize: 12, fontWeight: 600, color: "#5A3E32" }}>{table.label}</span>
              ) : null}
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6, alignItems: "center" }}>
              <span
                style={{
                  ...pillBase,
                  background: ZONE_META[table.zone].bg,
                  color: ZONE_META[table.zone].fg,
                  borderColor: ZONE_META[table.zone].border,
                }}
              >
                {table.zone === "warm" ? (
                  <Flame size={11} aria-hidden="true" />
                ) : table.zone === "draughty" ? (
                  <Wind size={11} aria-hidden="true" />
                ) : (
                  <Thermometer size={11} aria-hidden="true" />
                )}
                {ZONE_META[table.zone].label}
              </span>
              <span
                style={{
                  ...pillBase,
                  background: "#FFFDF9",
                  color: "#3E2822",
                  borderColor: "#DFCEB7",
                  fontVariantNumeric: "tabular-nums",
                }}
                title="Computed warmth score at this table"
              >
                {table.warmth >= 0 ? "+" : ""}
                {table.warmth.toFixed(2)}
              </span>
              {table.accessible ? (
                <span
                  style={{
                    ...pillBase,
                    background: "#E2F2F4",
                    color: "#114E59",
                    borderColor: "#A5D4DC",
                  }}
                >
                  <Accessibility size={11} aria-hidden="true" />
                  Accessible
                </span>
              ) : null}
            </div>
          </div>
        ) : (
          <div style={{ fontSize: 13, color: "#5A3E32", fontStyle: "italic" }}>
            Not yet assigned — click <strong>Solve Seating</strong> to seat this guest.
          </div>
        )}
      </div>

      {/* Respectful feud separation note */}
      {feudIds.length > 0 ? (
        <div
          style={{
            marginTop: 12,
            padding: 11,
            borderRadius: 10,
            background: "#FDF4F5",
            border: "1px solid #E9C7CD",
            fontSize: 12.5,
          }}
        >
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 6,
              fontWeight: 700,
              color: "#6C192A",
              marginBottom: 6,
            }}
          >
            <ShieldAlert size={14} aria-hidden="true" />
            Kept Apart With Care
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {feudIds.map((rivalId) => {
              const rival = guestsById[rivalId];
              const rivalTable = assignment[rivalId] ?? null;
              const bothSeated = Boolean(guestTableId && rivalTable);
              const isSeparated = bothSeated && guestTableId !== rivalTable;
              const isConflict = bothSeated && guestTableId === rivalTable;
              return (
                <div
                  key={rivalId}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 8,
                    flexWrap: "wrap",
                  }}
                >
                  <span style={{ color: "#3A1C22" }}>
                    <strong>{rival ? rival.name : rivalId}</strong>
                    {rival?.relation_note ? (
                      <span style={{ color: "#5F3940" }}> ({rival.relation_note})</span>
                    ) : null}
                  </span>
                  {isSeparated ? (
                    <span
                      style={{
                        ...pillBase,
                        background: "#E6F4EC",
                        color: "#1B5E3C",
                        borderColor: "#A9D6BC",
                        fontSize: 11,
                      }}
                    >
                      <ShieldCheck size={11} aria-hidden="true" />
                      Separated ({guestTableId} vs {rivalTable})
                    </span>
                  ) : isConflict ? (
                    <span
                      style={{
                        ...pillBase,
                        background: "#5C1A2A",
                        color: "#FFFDF9",
                        borderColor: "#3E0F1B",
                        fontSize: 11,
                      }}
                    >
                      <AlertTriangle size={11} aria-hidden="true" />
                      Same table ({guestTableId})
                    </span>
                  ) : (
                    <span
                      style={{
                        ...pillBase,
                        background: "#F5ECE0",
                        color: "#5A3E32",
                        borderColor: "#DECBB1",
                        fontSize: 11,
                      }}
                    >
                      <Clock size={11} aria-hidden="true" />
                      Pending assignment
                    </span>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      ) : null}

      {/* Deterministic Why here? reasons */}
      <div style={{ marginTop: 14 }}>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 6,
            marginBottom: 8,
          }}
        >
          <Sparkles size={14} color="var(--marigold, #E89B1C)" aria-hidden="true" />
          <h3
            style={{
              margin: 0,
              fontFamily: "var(--font-display, 'Playfair Display', Georgia, serif)",
              fontSize: 16,
              color: "var(--maroon-deep, #3E0F1B)",
            }}
          >
            Why here?
          </h3>
        </div>
        {reasons.length > 0 ? (
          <ul
            style={{
              margin: 0,
              padding: 0,
              listStyle: "none",
              display: "flex",
              flexDirection: "column",
              gap: 7,
            }}
          >
            {reasons.map((reason, idx) => (
              <li
                key={`${idx}-${reason.slice(0, 18)}`}
                style={{
                  display: "flex",
                  alignItems: "flex-start",
                  gap: 8,
                  padding: "7px 9px",
                  borderRadius: 9,
                  background: "#FBF6EE",
                  border: "1px solid #EDE0CE",
                  fontSize: 12.5,
                  lineHeight: 1.45,
                  color: "#361F1B",
                }}
              >
                {pickReasonIcon(reason)}
                <span>{reason}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p style={{ margin: 0, fontSize: 12.5, color: "#5C433A", fontStyle: "italic" }}>
            Run Solve Seating to generate deterministic placement reasons for this guest.
          </p>
        )}
      </div>

      {/* Freeze / Printed Card toggle */}
      <div style={{ marginTop: 16, paddingTop: 14, borderTop: "1px dashed #DFCEB7" }}>
        <button
          type="button"
          onClick={() => onToggleFreeze(guest.id)}
          aria-pressed={isFrozen}
          style={{
            width: "100%",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 8,
            padding: "10px 14px",
            borderRadius: 10,
            border: isFrozen
              ? "1.5px solid var(--maroon-deep, #3E0F1B)"
              : "1.5px solid var(--maroon, #5C1A2A)",
            background: isFrozen ? "var(--maroon, #5C1A2A)" : "#FFFDF9",
            color: isFrozen ? "#FFFDF9" : "var(--maroon, #5C1A2A)",
            fontSize: 13.5,
            fontWeight: 700,
            cursor: "pointer",
            transition: "all 160ms ease",
            boxShadow: isFrozen ? "0 4px 12px rgba(92, 26, 42, 0.22)" : "none",
          }}
        >
          {isFrozen ? <Lock size={15} aria-hidden="true" /> : <Unlock size={15} aria-hidden="true" />}
          {isFrozen ? "Printed Card Frozen — Unlock Seat" : "Freeze / Printed Card"}
        </button>
        <p style={{ margin: "7px 0 0", fontSize: 11.5, color: "#5A3E32", textAlign: "center", lineHeight: 1.4 }}>
          Locked guests cannot move during Late RSVP repair.
        </p>
      </div>
    </section>
  );
}
