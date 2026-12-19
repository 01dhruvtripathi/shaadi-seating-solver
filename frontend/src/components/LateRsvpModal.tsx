import { useEffect, useMemo, useRef, useState } from "react";
import type { CSSProperties, FormEvent } from "react";
import {
  Accessibility,
  AlertTriangle,
  Baby,
  CheckCircle2,
  Eye,
  Flame,
  Loader2,
  Lock,
  Sparkles,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import type { Lang } from "../i18n";
import type { Diet, Guest, LateRsvpModalProps, Side, Table } from "../types";
import { previewRepairHint } from "../utils/ruleCheck";

type LocalLateRsvpModalProps = LateRsvpModalProps & {
  lang?: Lang;
  existingGuests?: Guest[];
  tables?: Table[];
  assignment?: Record<string, string>;
  frozenIds?: Set<string>;
};

const ADULT_FIRST_NAMES = ["Vikram", "Neha", "Rohan", "Ananya", "Karan", "Meera", "Siddharth", "Pooja"];
const ELDER_FIRST_NAMES = ["Harish", "Kamla", "Rajendra", "Savitri"];
const MINOR_FIRST_NAMES = ["Aarav", "Diya", "Vihaan", "Saanvi", "Kabir", "Myra"];

function extractSurname(familyName: string): string {
  const cleaned = familyName
    .replace(/\(.*?\)/g, "")
    .replace(/\bfamily\b/gi, "")
    .trim();
  const token = cleaned.split(/\s+/).filter(Boolean)[0];
  return token && token.length > 0 ? token : "Kapoor";
}

function slugifyId(text: string): string {
  const s = text.toUpperCase().replace(/[^A-Z0-9]+/g, "_").replace(/^_|_$/g, "");
  return s.slice(0, 14) || "LATE";
}

function buildCustomLateGuests(opts: {
  familyName: string;
  size: number;
  side: Side;
  diet: Diet;
  elderCount: number;
  wheelchairCount: number;
  minorCount: number;
  stamp: string;
}): Guest[] {
  const surname = extractSurname(opts.familyName);
  const familyId = `F_LATE_${slugifyId(surname)}_${opts.stamp}`;
  const size = Math.max(1, Math.min(10, opts.size));
  const clampedMinors = Math.min(opts.minorCount, Math.max(0, size - 1));
  const adultSlots = size - clampedMinors;
  const clampedElders = Math.min(opts.elderCount, adultSlots);
  const regularAdults = Math.max(0, adultSlots - clampedElders);
  const guests: Guest[] = [];

  let wcRemaining = Math.min(opts.wheelchairCount, size);
  let idx = 1;

  for (let i = 0; i < regularAdults; i++) {
    const wc = wcRemaining > 0 && i === regularAdults - 1 && clampedElders === 0;
    if (wc) wcRemaining--;
    const age = 36 + ((i * 5) % 14);
    guests.push({
      id: `G_LATE_${opts.stamp}_${String(idx).padStart(2, "0")}`,
      name: `${ADULT_FIRST_NAMES[i % ADULT_FIRST_NAMES.length]} ${surname}`,
      family_id: familyId,
      age,
      is_elder: false,
      elder_priority: 0,
      wheelchair: wc,
      is_minor: false,
      can_be_guardian: true,
      side: opts.side,
      diet: opts.diet,
      friend_group: null,
      feud_ids: [],
      is_late_rsvp: true,
      frozen: false,
      relation_note: wc ? "Late RSVP adult (wheelchair)" : "Late RSVP adult / guardian",
    });
    idx++;
  }

  for (let i = 0; i < clampedElders; i++) {
    const wc = wcRemaining > 0;
    if (wc) wcRemaining--;
    const age = 74 + i * 3;
    guests.push({
      id: `G_LATE_${opts.stamp}_${String(idx).padStart(2, "0")}`,
      name: `${ELDER_FIRST_NAMES[i % ELDER_FIRST_NAMES.length]} ${surname}`,
      family_id: familyId,
      age,
      is_elder: true,
      elder_priority: age,
      wheelchair: wc,
      is_minor: false,
      can_be_guardian: true,
      side: opts.side,
      diet: opts.diet,
      friend_group: null,
      feud_ids: [],
      is_late_rsvp: true,
      frozen: false,
      relation_note: wc
        ? `Late RSVP elder (age ${age}, wheelchair)`
        : `Late RSVP elder (age ${age})`,
    });
    idx++;
  }

  // Assign any remaining wheelchair flag to adults first, then minors
  for (let i = 0; i < guests.length && wcRemaining > 0; i++) {
    if (!guests[i].wheelchair) {
      guests[i].wheelchair = true;
      guests[i].relation_note = `${guests[i].relation_note} · wheelchair`;
      wcRemaining--;
    }
  }

  for (let i = 0; i < clampedMinors; i++) {
    const wc = wcRemaining > 0;
    if (wc) wcRemaining--;
    const age = Math.max(4, 12 - i * 3);
    guests.push({
      id: `G_LATE_${opts.stamp}_${String(idx).padStart(2, "0")}`,
      name: `${MINOR_FIRST_NAMES[i % MINOR_FIRST_NAMES.length]} ${surname}`,
      family_id: familyId,
      age,
      is_elder: false,
      elder_priority: 0,
      wheelchair: wc,
      is_minor: true,
      can_be_guardian: false,
      side: opts.side,
      diet: opts.diet,
      friend_group: null,
      feud_ids: [],
      is_late_rsvp: true,
      frozen: false,
      relation_note: "Late RSVP minor (requires guardian)",
    });
    idx++;
  }

  return guests;
}

function buildFallbackDemoGuests(): Guest[] {
  return buildCustomLateGuests({
    familyName: "Kapoor Family (Late RSVP)",
    size: 5,
    side: "bride",
    diet: "veg",
    elderCount: 1,
    wheelchairCount: 0,
    minorCount: 2,
    stamp: "DEMO",
  }).map((g, idx) => ({
    ...g,
    family_id: "F_LATE_DEMO",
    id: `G_LATE_DEMO_${String(idx + 1).padStart(2, "0")}`,
  }));
}

const labelStyle: CSSProperties = {
  display: "block",
  fontSize: 12,
  fontWeight: 700,
  color: "#4B232B",
  marginBottom: 5,
};

const inputStyle: CSSProperties = {
  width: "100%",
  boxSizing: "border-box",
  padding: "9px 11px",
  borderRadius: 9,
  border: "1px solid #D9C4AA",
  background: "#FFFDF9",
  color: "#2C1418",
  fontSize: 13.5,
  fontFamily: "inherit",
  outline: "none",
};

export function LateRsvpModal({
  open,
  onClose,
  onSubmit,
  lateDemoGuests,
  frozenCount,
  loading,
  lang = "en",
  existingGuests,
  tables,
  assignment,
  frozenIds,
}: LocalLateRsvpModalProps) {
  const [familyName, setFamilyName] = useState("Kapoor Family (Late RSVP)");
  const [size, setSize] = useState(5);
  const [side, setSide] = useState<Side>("bride");
  const [diet, setDiet] = useState<Diet>("veg");
  const [hasElder, setHasElder] = useState(true);
  const [hasWheelchair, setHasWheelchair] = useState(false);
  const [minorCount, setMinorCount] = useState(2);
  const [autoFreezeElders, setAutoFreezeElders] = useState(true);
  const [usingDemo, setUsingDemo] = useState(false);
  const [stamp, setStamp] = useState(() => String(Date.now()).slice(-5));
  const [showPreviewDetail, setShowPreviewDetail] = useState(false);
  const previewCardRef = useRef<HTMLDivElement | null>(null);

  const nameInputRef = useRef<HTMLInputElement | null>(null);
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);
  const reducedMotion =
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Reset unique stamp, remember opener focus, and focus first control on open; return focus on close
  useEffect(() => {
    if (!open) return;
    previousFocusRef.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setStamp(String(Date.now()).slice(-5));
    const timer = window.setTimeout(() => {
      nameInputRef.current?.focus();
    }, 20);
    return () => {
      window.clearTimeout(timer);
      const prev = previousFocusRef.current;
      if (prev && prev.isConnected) {
        prev.focus();
      }
      previousFocusRef.current = null;
    };
  }, [open]);

  // Escape to close + accessible Tab focus trap inside modal
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !loading) {
        e.preventDefault();
        onClose();
        return;
      }
      if (e.key === "Tab" && dialogRef.current) {
        const focusables = Array.from(
          dialogRef.current.querySelectorAll<HTMLElement>(
            'button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])'
          )
        ).filter((el) => el.offsetParent !== null || el === document.activeElement);
        if (focusables.length === 0) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        const active = document.activeElement;
        if (e.shiftKey) {
          if (active === first || !dialogRef.current.contains(active)) {
            e.preventDefault();
            last.focus();
          }
        } else if (active === last || !dialogRef.current.contains(active)) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, loading, onClose]);

  const demoGuestsToUse = useMemo<Guest[]>(() => {
    if (lateDemoGuests && lateDemoGuests.length > 0) {
      return lateDemoGuests.map((g) => ({
        ...g,
        is_late_rsvp: true,
        feud_ids: [...(g.feud_ids ?? [])],
      }));
    }
    return buildFallbackDemoGuests();
  }, [lateDemoGuests]);

  const demoSurname = useMemo(() => {
    if (lateDemoGuests && lateDemoGuests.length > 0) {
      const parts = lateDemoGuests[0].name.trim().split(/\s+/);
      return parts.length > 1 ? parts[parts.length - 1] : parts[0];
    }
    return "Kapoor";
  }, [lateDemoGuests]);

  const demoLabel = useMemo(() => {
    if (lateDemoGuests && lateDemoGuests.length > 0) {
      return `${demoSurname} / ${lateDemoGuests[0].family_id}`;
    }
    return "Kapoor / F_LATE_DEMO";
  }, [lateDemoGuests, demoSurname]);

  const maxMinors = Math.max(0, size - 1);
  const effectiveMinors = Math.min(minorCount, maxMinors);
  const adultCount = size - effectiveMinors;
  const guardianWarning = minorCount > maxMinors;

  const previewGuests = useMemo<Guest[]>(() => {
    if (usingDemo) return demoGuestsToUse;
    return buildCustomLateGuests({
      familyName,
      size,
      side,
      diet,
      elderCount: hasElder ? 1 : 0,
      wheelchairCount: hasWheelchair ? 1 : 0,
      minorCount: effectiveMinors,
      stamp,
    });
  }, [usingDemo, demoGuestsToUse, familyName, size, side, diet, hasElder, hasWheelchair, effectiveMinors, stamp]);

  const previewElderCount = previewGuests.filter((g) => g.is_elder || g.age >= 70).length;
  const previewWcCount = previewGuests.filter((g) => g.wheelchair).length;
  const previewMinorCount = previewGuests.filter((g) => g.is_minor || g.age < 18).length;
  const previewGuardianCount = previewGuests.filter((g) => !g.is_minor && g.age >= 18 && g.can_be_guardian !== false).length;

  const canPreviewRipple = Boolean(
    existingGuests &&
      existingGuests.length > 0 &&
      tables &&
      tables.length > 0 &&
      assignment &&
      Object.keys(assignment).length > 0,
  );

  const effectiveFrozenIds = useMemo(() => {
    const next = new Set<string>(frozenIds ?? []);
    if (autoFreezeElders && existingGuests) {
      for (const g of existingGuests) {
        if (g.is_elder || g.age >= 70) next.add(g.id);
      }
    }
    return next;
  }, [frozenIds, autoFreezeElders, existingGuests]);

  const ripplePreview = useMemo(() => {
    if (!canPreviewRipple || !existingGuests || !tables || !assignment || previewGuests.length === 0) {
      return null;
    }
    return previewRepairHint(existingGuests, tables, assignment, previewGuests, effectiveFrozenIds, lang);
  }, [canPreviewRipple, existingGuests, tables, assignment, previewGuests, effectiveFrozenIds, lang]);

  const handlePreviewClick = () => {
    setShowPreviewDetail(true);
    window.setTimeout(() => {
      previewCardRef.current?.scrollIntoView({ behavior: reducedMotion ? "auto" : "smooth", block: "nearest" });
    }, 10);
  };

  if (!open) return null;

  const handleLoadDemo = () => {
    setUsingDemo(true);
    const demoSurname = demoLabel.split(" / ")[0] || "Kapoor";
    setFamilyName(`${demoSurname} Family (${demoGuestsToUse[0]?.family_id ?? "F_LATE_DEMO"})`);
    setSize(demoGuestsToUse.length);
    setSide(demoGuestsToUse[0]?.side ?? "bride");
    setDiet(demoGuestsToUse[0]?.diet ?? "veg");
    setHasElder(demoGuestsToUse.some((g) => g.is_elder || g.age >= 70));
    setHasWheelchair(demoGuestsToUse.some((g) => g.wheelchair));
    setMinorCount(demoGuestsToUse.filter((g) => g.is_minor || g.age < 18).length);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (loading || previewGuests.length === 0) return;
    await onSubmit({
      familyName: familyName.trim() || "Kapoor Family (Late RSVP)",
      newGuests: previewGuests,
      autoFreezeElders,
    });
  };

  return (
    <div
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget && !loading) onClose();
      }}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 1000,
        background: "rgba(38, 10, 17, 0.58)",
        backdropFilter: "blur(3px)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 16,
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="late-rsvp-title"
        aria-describedby="late-rsvp-desc"
        style={{
          width: "100%",
          maxWidth: 640,
          maxHeight: "min(86vh, 720px)",
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
          background: "var(--ivory-card, #FFFDF9)",
          borderRadius: 16,
          border: "1.5px solid #D9C3A3",
          boxShadow: "0 24px 60px rgba(38, 10, 17, 0.35)",
          fontFamily: "var(--font-sans, 'Plus Jakarta Sans', system-ui, sans-serif)",
          color: "#2C1418",
        }}
      >
        {/* Modal Header */}
        <div
          style={{
            background: "linear-gradient(135deg, var(--maroon-deep, #3E0F1B) 0%, var(--maroon, #5C1A2A) 100%)",
            color: "#FFFDF9",
            padding: "18px 22px",
            borderBottom: "3px solid var(--marigold, #E89B1C)",
            display: "flex",
            alignItems: "flex-start",
            justifyContent: "space-between",
            gap: 12,
            flexShrink: 0,
          }}
        >
          <div>
            <div
              style={{
                fontSize: 11,
                fontWeight: 700,
                letterSpacing: "0.1em",
                textTransform: "uppercase",
                color: "var(--marigold-bright, #F5B841)",
                display: "flex",
                alignItems: "center",
                gap: 6,
                marginBottom: 4,
              }}
            >
              <UserPlus size={13} aria-hidden="true" />
              Minimal-Ripple Repair
            </div>
            <h2
              id="late-rsvp-title"
              style={{
                margin: 0,
                fontFamily: "var(--font-display, 'Playfair Display', Georgia, serif)",
                fontSize: 23,
                lineHeight: 1.2,
              }}
            >
              Add Late RSVP Family
            </h2>
            <p id="late-rsvp-desc" style={{ margin: "4px 0 0", fontSize: 12.5, color: "#F6E7D0" }}>
              Seat late arrivals while keeping frozen printed cards untouched.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={loading}
            aria-label="Close Late RSVP dialog"
            style={{
              width: 34,
              height: 34,
              borderRadius: 999,
              border: "1px solid rgba(255, 253, 249, 0.3)",
              background: "rgba(255, 253, 249, 0.12)",
              color: "#FFFDF9",
              display: "inline-flex",
              alignItems: "center",
              justifyContent: "center",
              cursor: loading ? "not-allowed" : "pointer",
            }}
          >
            <X size={16} aria-hidden="true" />
          </button>
        </div>

        <form
          onSubmit={handleSubmit}
          style={{
            display: "flex",
            flexDirection: "column",
            flex: 1,
            minHeight: 0,
            overflow: "hidden",
          }}
        >
          <div
            style={{
              flex: 1,
              minHeight: 0,
              overflowY: "auto",
              padding: "18px 20px 14px",
            }}
          >
          {/* Quick demo preset */}
          <div
            style={{
              padding: 12,
              borderRadius: 12,
              background: "#FDF3DF",
              border: "1px solid #EAC77C",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 12,
              flexWrap: "wrap",
              marginBottom: 16,
            }}
          >
            <div style={{ fontSize: 12.5, color: "#543200", minWidth: 180, flex: 1 }}>
              <div style={{ fontWeight: 700, display: "flex", alignItems: "center", gap: 5 }}>
                <Sparkles size={14} color="#C67B05" aria-hidden="true" />
                {`Quick Demo Family of ${demoGuestsToUse.length} (${demoSurname})`}
              </div>
              <div style={{ fontSize: 11.5, color: "#664008", marginTop: 2 }}>
                Loads 2 adults, 1 elder (age 74), and 2 minors together.
              </div>
            </div>
            <button
              type="button"
              onClick={handleLoadDemo}
              disabled={loading}
              style={{
                padding: "9px 13px",
                borderRadius: 9,
                border: "1px solid #C87F0B",
                background: usingDemo ? "#5C1A2A" : "var(--marigold-bright, #F5B841)",
                color: usingDemo ? "#FFFDF9" : "#2E1702",
                fontSize: 12.5,
                fontWeight: 700,
                cursor: loading ? "not-allowed" : "pointer",
                whiteSpace: "normal",
                textAlign: "center",
                maxWidth: "100%",
                transition: reducedMotion ? "none" : "all 150ms ease",
              }}
            >
              {usingDemo
                ? `Loaded: Demo Family of ${demoGuestsToUse.length} (${demoSurname})`
                : `Use Demo Family of ${demoGuestsToUse.length} (${demoSurname})`}
            </button>
          </div>

          {/* Form fields */}
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: 12 }}>
            <div>
              <label htmlFor="late-family-name" style={labelStyle}>
                Family Name
              </label>
              <input
                ref={nameInputRef}
                id="late-family-name"
                type="text"
                value={familyName}
                disabled={loading}
                onChange={(e) => {
                  setUsingDemo(false);
                  setFamilyName(e.target.value);
                }}
                placeholder="Kapoor Family (Late RSVP)"
                style={inputStyle}
                required
              />
            </div>
            <div>
              <label htmlFor="late-family-size" style={labelStyle}>
                Family Size (1–10)
              </label>
              <select
                id="late-family-size"
                value={size}
                disabled={loading}
                onChange={(e) => {
                  const next = Number(e.target.value);
                  setUsingDemo(false);
                  setSize(next);
                  setMinorCount((m) => Math.min(m, Math.max(0, next - 1)));
                }}
                style={inputStyle}
              >
                {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => (
                  <option key={n} value={n}>
                    {n} {n === 1 ? "guest" : "guests"}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(132px, 1fr))", gap: 12, marginTop: 12 }}>
            <div>
              <label htmlFor="late-family-side" style={labelStyle}>
                Wedding Side
              </label>
              <select
                id="late-family-side"
                value={side}
                disabled={loading}
                onChange={(e) => {
                  setUsingDemo(false);
                  setSide(e.target.value as Side);
                }}
                style={inputStyle}
              >
                <option value="bride">Bride's Side</option>
                <option value="groom">Groom's Side</option>
                <option value="both">Both Sides</option>
              </select>
            </div>
            <div>
              <label htmlFor="late-family-diet" style={labelStyle}>
                Diet Preference
              </label>
              <select
                id="late-family-diet"
                value={diet}
                disabled={loading}
                onChange={(e) => {
                  setUsingDemo(false);
                  setDiet(e.target.value as Diet);
                }}
                style={inputStyle}
              >
                <option value="veg">Vegetarian</option>
                <option value="jain">Jain</option>
                <option value="non_veg">Non-Veg</option>
              </select>
            </div>
            <div>
              <label htmlFor="late-minor-count" style={labelStyle}>
                Minors (under 18)
              </label>
              <select
                id="late-minor-count"
                value={effectiveMinors}
                disabled={loading || maxMinors === 0}
                onChange={(e) => {
                  setUsingDemo(false);
                  setMinorCount(Number(e.target.value));
                }}
                style={inputStyle}
              >
                {Array.from({ length: maxMinors + 1 }, (_, n) => (
                  <option key={n} value={n}>
                    {n} {n === 1 ? "minor" : "minors"}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Special needs checkboxes */}
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))", gap: 10, marginTop: 12 }}>
            <label
              htmlFor="late-has-elder"
              style={{
                display: "flex",
                alignItems: "center",
                gap: 9,
                padding: "9px 11px",
                borderRadius: 10,
                border: hasElder ? "1.5px solid #D99B1C" : "1px solid #DFCEB7",
                background: hasElder ? "#FDF5E1" : "#FBF6EE",
                cursor: loading ? "not-allowed" : "pointer",
                fontSize: 12.5,
                fontWeight: 600,
              }}
            >
              <input
                id="late-has-elder"
                type="checkbox"
                checked={hasElder}
                disabled={loading}
                style={{ accentColor: "#5C1A2A" }}
                onChange={(e) => {
                  setUsingDemo(false);
                  setHasElder(e.target.checked);
                }}
              />
              <Flame size={15} color="#B8561B" aria-hidden="true" />
              Includes elder (age 74)
            </label>

            <label
              htmlFor="late-has-wheelchair"
              style={{
                display: "flex",
                alignItems: "center",
                gap: 9,
                padding: "9px 11px",
                borderRadius: 10,
                border: hasWheelchair ? "1.5px solid #1E7786" : "1px solid #DFCEB7",
                background: hasWheelchair ? "#E8F5F7" : "#FBF6EE",
                cursor: loading ? "not-allowed" : "pointer",
                fontSize: 12.5,
                fontWeight: 600,
              }}
            >
              <input
                id="late-has-wheelchair"
                type="checkbox"
                checked={hasWheelchair}
                disabled={loading}
                style={{ accentColor: "#5C1A2A" }}
                onChange={(e) => {
                  setUsingDemo(false);
                  setHasWheelchair(e.target.checked);
                }}
              />
              <Accessibility size={15} color="#155D69" aria-hidden="true" />
              Wheelchair user (2 seats)
            </label>
          </div>

          {/* Guardian hint */}
          <div
            role="status"
            aria-live="polite"
            style={{
              marginTop: 10,
              padding: "7px 10px",
              borderRadius: 8,
              background: guardianWarning ? "#FDF0DA" : "#EAF4EC",
              border: `1px solid ${guardianWarning ? "#E9C479" : "#BCD9C4"}`,
              color: guardianWarning ? "#6F4300" : "#1F5738",
              fontSize: 12,
              display: "flex",
              alignItems: "center",
              gap: 6,
            }}
          >
            {guardianWarning ? (
              <>
                <AlertTriangle size={14} aria-hidden="true" />
                At least 1 adult guardian is required when minors attend.
              </>
            ) : previewMinorCount > 0 ? (
              <>
                <CheckCircle2 size={14} aria-hidden="true" />
                {previewGuardianCount} adult guardian{previewGuardianCount === 1 ? "" : "s"} included for{" "}
                {previewMinorCount} minor{previewMinorCount === 1 ? "" : "s"}.
              </>
            ) : (
              <>
                <Users size={14} aria-hidden="true" />
                {adultCount} adult{adultCount === 1 ? "" : "s"} · no guardian constraint needed.
              </>
            )}
          </div>

          {/* Freeze status & toggle */}
          <div
            style={{
              marginTop: 14,
              padding: 12,
              borderRadius: 11,
              background: "#F7EFE3",
              border: "1px solid #DECBB0",
              display: "flex",
              flexDirection: "column",
              gap: 8,
            }}
          >
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, flexWrap: "wrap" }}>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: 12.5, fontWeight: 700, color: "var(--maroon, #5C1A2A)" }}>
                <Lock size={14} aria-hidden="true" />
                Currently Frozen Printed Cards
              </span>
              <span
                style={{
                  padding: "2px 9px",
                  borderRadius: 999,
                  background: "var(--maroon, #5C1A2A)",
                  color: "#FFFDF9",
                  fontSize: 12,
                  fontWeight: 700,
                  fontVariantNumeric: "tabular-nums",
                }}
              >
                {frozenCount} locked
              </span>
            </div>
            <label
              htmlFor="late-auto-freeze-elders"
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                fontSize: 12.5,
                color: "#3A1F24",
                cursor: loading ? "not-allowed" : "pointer",
              }}
            >
              <input
                id="late-auto-freeze-elders"
                type="checkbox"
                checked={autoFreezeElders}
                disabled={loading}
                style={{ accentColor: "#5C1A2A" }}
                onChange={(e) => setAutoFreezeElders(e.target.checked)}
              />
              Freeze current elders before repairing? (Recommended to protect warm seats)
            </label>
          </div>

          {/* Guest preview */}
          <div style={{ marginTop: 14 }}>
            <div
              aria-live="polite"
              style={{
                fontSize: 11.5,
                fontWeight: 700,
                textTransform: "uppercase",
                letterSpacing: "0.06em",
                color: "#5C433A",
                marginBottom: 6,
                display: "flex",
                justifyContent: "space-between",
                flexWrap: "wrap",
                gap: 8,
              }}
            >
              <span>Guests to Add ({previewGuests.length})</span>
              <span style={{ fontWeight: 600, textTransform: "none", letterSpacing: 0 }}>
                {previewGuests.length + previewWcCount} seat-equivalents
                {previewElderCount > 0 ? ` · ${previewElderCount} elder` : ""}
              </span>
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
              {previewGuests.map((g) => {
                const isE = Boolean(g.is_elder || g.age >= 70);
                const isM = Boolean(g.is_minor || g.age < 18);
                return (
                  <span
                    key={g.id}
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 5,
                      padding: "4px 9px",
                      borderRadius: 999,
                      fontSize: 11.5,
                      fontWeight: 600,
                      background: isE ? "#FDF0CE" : g.wheelchair ? "#E2F2F4" : "#FBF6EE",
                      color: isE ? "#6C4300" : g.wheelchair ? "#114E59" : "#3E2623",
                      border: `1px solid ${isE ? "#E7C46D" : g.wheelchair ? "#A4D3DC" : "#E0CEB6"}`,
                    }}
                  >
                    {isE ? <Flame size={11} aria-hidden="true" /> : null}
                    {g.wheelchair ? <Accessibility size={11} aria-hidden="true" /> : null}
                    {isM ? <Baby size={11} aria-hidden="true" /> : null}
                    {g.name} ({g.age})
                  </span>
                );
              })}
            </div>
          </div>
          {/* Live ripple preview card (U6) */}
          {ripplePreview ? (
            <div
              ref={previewCardRef}
              role="status"
              aria-live="polite"
              style={{
                marginTop: 14,
                padding: 12,
                borderRadius: 11,
                background: ripplePreview.warning ? "#FFF4EB" : "#F3F8F5",
                border: `1.5px solid ${
                  showPreviewDetail
                    ? ripplePreview.warning
                      ? "#C25E28"
                      : "#2B6F4B"
                    : ripplePreview.warning
                      ? "#E4B293"
                      : "#B9DAC6"
                }`,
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
                <span
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: 6,
                    fontSize: 12.5,
                    fontWeight: 800,
                    color: ripplePreview.warning ? "#7B2F0E" : "#1B5738",
                  }}
                >
                  {ripplePreview.warning ? (
                    <AlertTriangle size={14} aria-hidden="true" />
                  ) : (
                    <Eye size={14} aria-hidden="true" />
                  )}
                  {lang === "hi" ? "अनुमानित बदलाव" : "Ripple Preview"} ·{" "}
                  {ripplePreview.estimatedMoves === 0
                    ? lang === "hi"
                      ? "0 मेहमान हटेंगे"
                      : "0 moves expected"
                    : lang === "hi"
                      ? `~${ripplePreview.estimatedMoves} मेहमान हट सकते हैं`
                      : `~${ripplePreview.estimatedMoves} guest${ripplePreview.estimatedMoves === 1 ? "" : "s"} may shift`}
                </span>
                {ripplePreview.suggestedTables.length > 0 ? (
                  <span
                    style={{
                      padding: "2px 8px",
                      borderRadius: 999,
                      background: "#FFFDF9",
                      border: "1px solid #D5C5AE",
                      color: "#4B232B",
                      fontSize: 11.5,
                      fontWeight: 700,
                      fontVariantNumeric: "tabular-nums",
                    }}
                  >
                    {lang === "hi" ? "टेबल:" : "Target:"} {ripplePreview.suggestedTables.slice(0, 2).join(", ")}
                  </span>
                ) : null}
              </div>

              {ripplePreview.warning ? (
                <p style={{ margin: "6px 0 0", fontSize: 12, lineHeight: 1.4, color: "#7B2F0E" }}>
                  {ripplePreview.warning}
                </p>
              ) : null}

              {ripplePreview.likelyShifts.length === 0 ? (
                <p style={{ margin: "6px 0 0", fontSize: 12, lineHeight: 1.4, color: "#1F5738" }}>
                  {lang === "hi"
                    ? "खाली सीटों में नया परिवार आसानी से बैठ सकता है — किसी लॉक मेहमान को छुआ नहीं जाएगा।"
                    : "Open seats can absorb this family with minimal disruption; locked guests never move."}
                </p>
              ) : (
                <ul
                  style={{
                    margin: "8px 0 0",
                    padding: 0,
                    listStyle: "none",
                    display: "flex",
                    flexDirection: "column",
                    gap: 5,
                  }}
                >
                  {(showPreviewDetail ? ripplePreview.likelyShifts : ripplePreview.likelyShifts.slice(0, 3)).map(
                    (shift) => (
                      <li
                        key={shift.guestId}
                        style={{
                          padding: "6px 9px",
                          borderRadius: 8,
                          background: "#FFFDF9",
                          border: "1px solid #DCE7DF",
                          fontSize: 12,
                          lineHeight: 1.4,
                          color: "#2C1418",
                        }}
                      >
                        <strong>{shift.name}</strong>{" "}
                        <span style={{ color: "#5C433A", fontVariantNumeric: "tabular-nums" }}>
                          ({shift.fromTable})
                        </span>
                        : {shift.reason}
                      </li>
                    ),
                  )}
                </ul>
              )}
              {!showPreviewDetail && ripplePreview.likelyShifts.length > 3 ? (
                <p style={{ margin: "5px 0 0", fontSize: 11.5, color: "#5C433A" }}>
                  +{ripplePreview.likelyShifts.length - 3} more — click <strong>Preview who moves</strong> to expand.
                </p>
              ) : null}
            </div>
          ) : null}
          </div>

          {/* Actions (fixed footer) */}
          <div
            style={{
              flexShrink: 0,
              padding: "12px 20px 14px",
              borderTop: "1px solid #EADBC6",
              background: "var(--ivory-card, #FFFDF9)",
              boxShadow: "0 -4px 12px rgba(62, 15, 27, 0.05)",
              display: "flex",
              justifyContent: "flex-end",
              alignItems: "center",
              gap: 10,
              flexWrap: "wrap",
            }}
          >
            <button
              type="button"
              onClick={onClose}
              disabled={loading}
              style={{
                minHeight: 44,
                padding: "10px 16px",
                borderRadius: 10,
                border: "1px solid #D5BEA2",
                background: "#FBF6EE",
                color: "#3E1D23",
                fontSize: 13.5,
                fontWeight: 600,
                cursor: loading ? "not-allowed" : "pointer",
              }}
            >
              Cancel
            </button>
            {canPreviewRipple ? (
              <button
                type="button"
                onClick={handlePreviewClick}
                disabled={loading || previewGuests.length === 0}
                style={{
                  minHeight: 44,
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 6,
                  padding: "10px 14px",
                  borderRadius: 10,
                  border: "1.5px solid var(--maroon, #5C1A2A)",
                  background: "#FFFDF9",
                  color: "var(--maroon, #5C1A2A)",
                  fontSize: 13,
                  fontWeight: 700,
                  cursor: loading ? "not-allowed" : "pointer",
                }}
              >
                <Eye size={15} aria-hidden="true" />
                {lang === "hi" ? "कौन हटेगा देखें" : "Preview who moves"}
              </button>
            ) : null}
            <button
              type="submit"
              disabled={loading || previewGuests.length === 0}
              style={{
                minHeight: 44,
                display: "inline-flex",
                alignItems: "center",
                gap: 8,
                padding: "10px 18px",
                borderRadius: 10,
                border: "1px solid #C27B06",
                background: loading ? "#DFB365" : "var(--marigold, #E89B1C)",
                color: "#2B1402",
                fontSize: 13.5,
                fontWeight: 800,
                cursor: loading ? "wait" : "pointer",
                boxShadow: "0 4px 12px rgba(232, 155, 28, 0.28)",
                transition: reducedMotion ? "none" : "background 150ms ease, transform 120ms ease",
              }}
            >
              {loading ? (
                <>
                  <Loader2
                    size={15}
                    className={reducedMotion ? undefined : "spin"}
                    aria-hidden="true"
                    style={reducedMotion ? undefined : { animation: "spin 1s linear infinite" }}
                  />
                  Repairing Seating...
                </>
              ) : (
                <>
                  <UserPlus size={15} aria-hidden="true" />
                  Seat {previewGuests.length} Guest{previewGuests.length === 1 ? "" : "s"} &amp; Repair
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
