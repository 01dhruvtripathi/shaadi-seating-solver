import type { CSSProperties, ReactNode } from "react";
import { AlertTriangle, ArrowRight, CheckCircle2, Lock, ShieldCheck, Sparkles, UserPlus } from "lucide-react";
import type { RippleDiffPanelProps } from "../types";

const cardStyle: CSSProperties = {
  background: "var(--ivory-card, #FFFDF9)",
  border: "1px solid #E3D3BE",
  borderTop: "4px solid var(--marigold, #E89B1C)",
  borderRadius: 14,
  padding: 18,
  boxShadow: "0 10px 26px rgba(62, 15, 27, 0.08)",
  fontFamily: "var(--font-sans, 'Plus Jakarta Sans', system-ui, sans-serif)",
  color: "#2C1418",
  minWidth: 0,
  maxWidth: "100%",
  boxSizing: "border-box",
};

interface MetricTileProps {
  value: string;
  label: string;
  bg: string;
  border: string;
  valueColor: string;
  icon?: ReactNode;
}

function MetricTile({ value, label, bg, border, valueColor, icon }: MetricTileProps) {
  return (
    <div
      style={{
        padding: "10px 10px 9px",
        borderRadius: 10,
        background: bg,
        border: `1px solid ${border}`,
        textAlign: "center",
      }}
    >
      <div
        style={{
          fontFamily: "var(--font-display, 'Playfair Display', Georgia, serif)",
          fontSize: 22,
          fontWeight: 700,
          lineHeight: 1.1,
          color: valueColor,
          fontVariantNumeric: "tabular-nums",
          display: "inline-flex",
          alignItems: "center",
          gap: 4,
        }}
      >
        {icon}
        {value}
      </div>
      <div
        style={{
          marginTop: 4,
          fontSize: 10.5,
          fontWeight: 700,
          textTransform: "uppercase",
          letterSpacing: "0.06em",
          color: "#5E4337",
        }}
      >
        {label}
      </div>
    </div>
  );
}

export function RippleDiffPanel({ diff, guestsById, onSelectGuest }: RippleDiffPanelProps) {
  const frozenSafe = diff.frozen_moved_count === 0;

  return (
    <section aria-label="Late RSVP ripple diff summary" style={cardStyle}>
      {/* Header */}
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12 }}>
        <Sparkles size={16} color="var(--marigold, #E89B1C)" aria-hidden="true" />
        <h2
          style={{
            margin: 0,
            fontFamily: "var(--font-display, 'Playfair Display', Georgia, serif)",
            fontSize: 19,
            lineHeight: 1.2,
            color: "var(--maroon-deep, #3E0F1B)",
          }}
        >
          Late RSVP Ripple Diff
        </h2>
      </div>

      {/* Summary metrics grid */}
      <div aria-live="polite" style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 8 }}>
        <MetricTile
          value={`+${diff.added_guests.length}`}
          label="Added"
          bg="#FDF3DF"
          border="#EAC77E"
          valueColor="#8A5200"
          icon={<UserPlus size={14} aria-hidden="true" />}
        />
        <MetricTile
          value={`${diff.moved_count}`}
          label="Moved"
          bg={diff.moved_count === 0 ? "#E8F5ED" : "#FCECE5"}
          border={diff.moved_count === 0 ? "#B1D8BE" : "#EBB9A5"}
          valueColor={diff.moved_count === 0 ? "#1B633F" : "#9E3919"}
          icon={
            diff.moved_count === 0 ? (
              <CheckCircle2 size={14} aria-hidden="true" />
            ) : (
              <ArrowRight size={14} aria-hidden="true" />
            )
          }
        />
        <MetricTile
          value={`${diff.frozen_moved_count}`}
          label="Frozen Moved"
          bg={frozenSafe ? "#E6F5EC" : "#FBE7EA"}
          border={frozenSafe ? "#9ED4B4" : "#E2AAB3"}
          valueColor={frozenSafe ? "#12693E" : "#7A1527"}
          icon={
            frozenSafe ? (
              <ShieldCheck size={14} aria-hidden="true" />
            ) : (
              <AlertTriangle size={14} aria-hidden="true" />
            )
          }
        />
        <MetricTile
          value={`${diff.frozen_count}`}
          label="Frozen"
          bg="#F6EFE5"
          border="#DECBB0"
          valueColor="var(--maroon, #5C1A2A)"
          icon={<Lock size={13} aria-hidden="true" />}
        />
      </div>

      {/* Added late RSVP guests */}
      {diff.added_guests.length > 0 ? (
        <div style={{ marginTop: 13 }}>
          <div
            style={{
              fontSize: 11,
              fontWeight: 700,
              letterSpacing: "0.07em",
              textTransform: "uppercase",
              color: "#5C433A",
              marginBottom: 6,
            }}
          >
            New Arrivals ({diff.added_guests.length})
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
            {diff.added_guests.map((gid) => {
              const g = guestsById[gid];
              return (
                <button
                  key={gid}
                  type="button"
                  onClick={() => onSelectGuest(gid)}
                  style={{
                    padding: "3px 9px",
                    borderRadius: 999,
                    border: "1px solid #E5B95B",
                    background: "#FFF4D9",
                    color: "#603900",
                    fontSize: 11.5,
                    fontWeight: 600,
                    cursor: "pointer",
                    transition: "background 140ms ease",
                  }}
                >
                  {g ? g.name : gid}
                </button>
              );
            })}
          </div>
        </div>
      ) : null}

      {/* Moved guests list or zero-disruption celebration */}
      <div style={{ marginTop: 14 }}>
        <div
          style={{
            fontSize: 11,
            fontWeight: 700,
            letterSpacing: "0.07em",
            textTransform: "uppercase",
            color: "#5C433A",
            marginBottom: 7,
          }}
        >
          Existing Guests Moved ({diff.moved_guests.length})
        </div>

        {diff.moved_guests.length === 0 ? (
          <div
            role="status"
            aria-live="polite"
            style={{
              padding: "12px 13px",
              borderRadius: 11,
              background: "#E8F5ED",
              border: "1px solid #AED7BC",
              color: "#1B5A39",
              fontSize: 12.5,
              fontWeight: 600,
              lineHeight: 1.45,
              display: "flex",
              alignItems: "flex-start",
              gap: 8,
            }}
          >
            <CheckCircle2 size={17} style={{ flexShrink: 0, marginTop: 1 }} aria-hidden="true" />
            <span>Zero existing guests moved! New family fit cleanly into open seats.</span>
          </div>
        ) : (
          <div
            style={{
              display: "flex",
              flexDirection: "column",
              gap: 7,
              maxHeight: 280,
              overflowY: "auto",
              paddingRight: 2,
            }}
          >
            {diff.moved_guests.map((move) => {
              const g = guestsById[move.guest_id];
              return (
                <button
                  key={`${move.guest_id}-${move.to_table}`}
                  type="button"
                  onClick={() => onSelectGuest(move.guest_id)}
                  style={{
                    width: "100%",
                    textAlign: "left",
                    padding: "9px 11px",
                    borderRadius: 10,
                    background: "#FBF6EE",
                    border: "1px solid #E3D1B8",
                    cursor: "pointer",
                    fontFamily: "inherit",
                    color: "#2C1418",
                    transition: "border-color 140ms ease, background 140ms ease, transform 120ms ease",
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      gap: 8,
                      flexWrap: "wrap",
                    }}
                  >
                    <span style={{ fontSize: 13, fontWeight: 700, color: "var(--maroon-deep, #3E0F1B)", overflowWrap: "anywhere" }}>
                      {move.name}
                      {g?.relation_note ? (
                        <span style={{ fontWeight: 500, fontSize: 11.5, color: "#5C433A" }}>
                          {" "}
                          · {g.relation_note}
                        </span>
                      ) : null}
                    </span>
                    <span
                      style={{
                        display: "inline-flex",
                        alignItems: "center",
                        gap: 4,
                        padding: "2px 7px",
                        borderRadius: 999,
                        background: "#FFFDF9",
                        border: "1px solid #DFC9AA",
                        fontSize: 11,
                        fontWeight: 700,
                        fontVariantNumeric: "tabular-nums",
                        color: "#7A341A",
                        whiteSpace: "nowrap",
                      }}
                    >
                      {move.from_table ?? "Unseated"}
                      <ArrowRight size={11} aria-hidden="true" />
                      {move.to_table}
                    </span>
                  </div>
                  <div style={{ marginTop: 4, fontSize: 11.5, lineHeight: 1.4, color: "#5E4337" }}>
                    {move.reason}
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
