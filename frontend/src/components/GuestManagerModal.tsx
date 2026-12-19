import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import {
  Accessibility,
  Baby,
  Flame,
  Pencil,
  Plus,
  Search,
  ShieldAlert,
  Trash2,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import type { Diet, Guest, Side } from "../types";

export interface GuestManagerModalProps {
  open: boolean;
  lang: "en" | "hi";
  guests: Guest[];
  onClose: () => void;
  onAddGuest: (guest: Guest) => void;
  onUpdateGuest: (guest: Guest) => void;
  onDeleteGuest: (guestId: string) => void;
  onToggleKeepApart: (guestAId: string, guestBId: string) => void;
}

function emptyDraft() {
  return {
    name: "",
    age: "35",
    family_id: "",
    side: "bride" as Side,
    diet: "veg" as Diet,
    wheelchair: false,
    is_elder: false,
    relation_note: "",
  };
}

export function GuestManagerModal({
  open,
  lang,
  guests,
  onClose,
  onAddGuest,
  onUpdateGuest,
  onDeleteGuest,
  onToggleKeepApart,
}: GuestManagerModalProps) {
  const isHi = lang === "hi";
  const titleId = useId();
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const [tab, setTab] = useState<"guests" | "apart">("guests");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draft, setDraft] = useState(emptyDraft);
  const [formErr, setFormErr] = useState("");
  const [query, setQuery] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [pickA, setPickA] = useState("");
  const [pickB, setPickB] = useState("");

  useEffect(() => {
    if (!open) return;
    setEditingId(null);
    setDraft(emptyDraft());
    setFormErr("");
    setConfirmDeleteId(null);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
        return;
      }
      if (e.key === "Tab" && dialogRef.current) {
        const items = Array.from(
          dialogRef.current.querySelectorAll<HTMLElement>(
            'button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
          )
        ).filter((el) => el.offsetParent !== null || el === document.activeElement);
        if (items.length === 0) return;
        const first = items[0];
        const last = items[items.length - 1];
        if (e.shiftKey && (document.activeElement === first || !dialogRef.current.contains(document.activeElement))) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && (document.activeElement === last || !dialogRef.current.contains(document.activeElement))) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  const byId = useMemo(() => {
    const map: Record<string, Guest> = {};
    for (const g of guests) map[g.id] = g;
    return map;
  }, [guests]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return guests.slice(0, 60);
    return guests
      .filter(
        (g) =>
          g.name.toLowerCase().includes(q) ||
          g.family_id.toLowerCase().includes(q) ||
          g.id.toLowerCase().includes(q)
      )
      .slice(0, 60);
  }, [guests, query]);

  const keepApartPairs = useMemo(() => {
    const seen = new Set<string>();
    const out: Array<{ a: Guest; b: Guest; key: string }> = [];
    for (const g of guests) {
      for (const otherId of g.feud_ids ?? []) {
        const b = byId[otherId];
        if (!b || b.id === g.id) continue;
        const key = [g.id, b.id].sort().join("::");
        if (seen.has(key)) continue;
        seen.add(key);
        out.push({ a: g, b, key });
      }
    }
    return out;
  }, [guests, byId]);

  if (!open) return null;

  const parsedAge = Number(draft.age);
  const isMinor = Number.isFinite(parsedAge) && parsedAge >= 0 && parsedAge < 18;

  const startEdit = (g: Guest) => {
    setTab("guests");
    setEditingId(g.id);
    setFormErr("");
    setDraft({
      name: g.name,
      age: String(g.age),
      family_id: g.family_id,
      side: g.side ?? "bride",
      diet: g.diet ?? "veg",
      wheelchair: Boolean(g.wheelchair),
      is_elder: Boolean(g.is_elder || g.age >= 70),
      relation_note: g.relation_note ?? "",
    });
  };

  const resetForm = () => {
    setEditingId(null);
    setDraft(emptyDraft());
    setFormErr("");
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const cleanName = draft.name.trim();
    const ageNum = Number(draft.age);
    if (!cleanName) {
      setFormErr(isHi ? "कृपया मेहमान का नाम लिखें।" : "Please enter a guest name.");
      return;
    }
    if (!Number.isInteger(ageNum) || ageNum < 0 || ageNum > 120) {
      setFormErr(isHi ? "उम्र 0 से 120 के बीच पूरा अंक होनी चाहिए।" : "Age must be a whole number between 0 and 120.");
      return;
    }
    const fam =
      draft.family_id.trim() ||
      `F_${cleanName.split(/\s+/).slice(-1)[0].toUpperCase().replace(/[^A-Z0-9]/g, "") || "GUEST"}`;
    const elder = draft.is_elder || ageNum >= 70;
    const minor = ageNum < 18;

    if (editingId && byId[editingId]) {
      const existing = byId[editingId];
      onUpdateGuest({
        ...existing,
        name: cleanName,
        age: ageNum,
        family_id: fam,
        side: draft.side,
        diet: draft.diet,
        wheelchair: draft.wheelchair,
        is_elder: elder,
        elder_priority: elder ? Math.max(70, ageNum) : 0,
        is_minor: minor,
        can_be_guardian: !minor,
        relation_note: draft.relation_note.trim(),
      });
    } else {
      const id = `G_${Date.now().toString(36).toUpperCase()}_${Math.floor(Math.random() * 900 + 100)}`;
      onAddGuest({
        id,
        name: cleanName,
        age: ageNum,
        family_id: fam,
        side: draft.side,
        diet: draft.diet,
        wheelchair: draft.wheelchair,
        is_elder: elder,
        elder_priority: elder ? Math.max(70, ageNum) : 0,
        is_minor: minor,
        can_be_guardian: !minor,
        feud_ids: [],
        relation_note: draft.relation_note.trim(),
      });
    }
    resetForm();
  };

  const inputStyle: React.CSSProperties = {
    width: "100%",
    minHeight: 44,
    padding: "8px 10px",
    borderRadius: 10,
    border: "1px solid var(--border-strong, #C9B292)",
    background: "#FFFDF9",
    color: "var(--ink, #2C181C)",
    fontSize: "0.88rem",
  };

  const labelStyle: React.CSSProperties = {
    display: "block",
    fontSize: "0.78rem",
    fontWeight: 700,
    color: "var(--maroon-deep, #3E0F1B)",
    marginBottom: 4,
  };

  const canLinkPair = pickA && pickB && pickA !== pickB;
  const alreadyLinked =
    canLinkPair &&
    ((byId[pickA]?.feud_ids ?? []).includes(pickB) || (byId[pickB]?.feud_ids ?? []).includes(pickA));

  return (
    <div
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 1080,
        background: "rgba(38, 10, 17, 0.6)",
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
        aria-labelledby={titleId}
        data-modal-layer="sub"
        lang={lang}
        style={{
          width: "100%",
          maxWidth: 740,
          maxHeight: "min(90vh, 800px)",
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
          background: "var(--ivory-card, #FFFDF9)",
          borderRadius: 18,
          border: "1.5px solid #D9C3A3",
          boxShadow: "0 24px 60px rgba(38, 10, 17, 0.36)",
          color: "var(--ink, #2C181C)",
        }}
      >
        {/* Header */}
        <div
          style={{
            padding: "16px 20px",
            background: "linear-gradient(135deg, #3E0F1B 0%, #5C1A2A 100%)",
            color: "#FFFDF9",
            borderBottom: "3px solid #E89B1C",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 12,
          }}
        >
          <div>
            <h2
              id={titleId}
              style={{
                margin: 0,
                fontFamily: "var(--font-display, Fraunces, Georgia, serif)",
                fontSize: "1.28rem",
                color: "#FFFDF9",
              }}
            >
              {isHi ? `मेहमान और नियम (${guests.length})` : `Manage Guests & Rules (${guests.length})`}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={isHi ? "मेहमान प्रबंधक बंद करें" : "Close guest manager"}
            style={{
              minWidth: 44,
              minHeight: 44,
              borderRadius: 999,
              border: "1px solid rgba(255, 253, 249, 0.3)",
              background: "rgba(255, 253, 249, 0.12)",
              color: "#FFFDF9",
              display: "grid",
              placeItems: "center",
              cursor: "pointer",
            }}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        {/* Tabs */}
        <div
          role="tablist"
          style={{
            display: "flex",
            gap: 8,
            padding: "10px 18px",
            background: "var(--ivory-warm, #F4EBDC)",
            borderBottom: "1px solid var(--border, #E1D1BC)",
          }}
        >
          <button
            type="button"
            role="tab"
            aria-selected={tab === "guests"}
            onClick={() => setTab("guests")}
            className={tab === "guests" ? "btn btn-maroon" : "btn btn-secondary"}
            style={{ minHeight: 44, padding: "0 14px" }}
          >
            <Users size={16} aria-hidden="true" />
            {isHi ? `मेहमान (${guests.length})` : `Guests (${guests.length})`}
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === "apart"}
            onClick={() => setTab("apart")}
            className={tab === "apart" ? "btn btn-maroon" : "btn btn-secondary"}
            style={{ minHeight: 44, padding: "0 14px" }}
          >
            <ShieldAlert size={16} aria-hidden="true" />
            {isHi ? `अलग रखें (${keepApartPairs.length})` : `Keep apart (${keepApartPairs.length})`}
          </button>
        </div>

        {/* Content */}
        <div style={{ flex: 1, overflowY: "auto", padding: "16px 20px", display: "flex", flexDirection: "column", gap: 16 }}>
          {tab === "guests" ? (
            <>
              <form
                onSubmit={handleSubmit}
                style={{
                  padding: 14,
                  borderRadius: 12,
                  background: "var(--ivory, #FBF6EE)",
                  border: "1px solid var(--border, #E1D1BC)",
                  display: "flex",
                  flexDirection: "column",
                  gap: 10,
                }}
              >
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
                  <strong style={{ fontSize: "0.9rem", color: "var(--maroon-deep, #3E0F1B)" }}>
                    {editingId
                      ? isHi
                        ? "मेहमान अपडेट करें"
                        : "Edit guest"
                      : isHi
                        ? "नया मेहमान जोड़ें"
                        : "Add a guest"}
                  </strong>
                  {editingId && (
                    <button
                      type="button"
                      className="btn btn-ghost"
                      onClick={resetForm}
                      style={{ minHeight: 44, padding: "0 10px" }}
                    >
                      {isHi ? "रद्द करें" : "Cancel edit"}
                    </button>
                  )}
                </div>

                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 10 }}>
                  <div>
                    <label htmlFor="gm-name" style={labelStyle}>
                      {isHi ? "नाम" : "Full name"}
                    </label>
                    <input
                      id="gm-name"
                      type="text"
                      value={draft.name}
                      onChange={(e) => setDraft((d) => ({ ...d, name: e.target.value }))}
                      placeholder={isHi ? "जैसे: आशा शर्मा" : "e.g. Asha Sharma"}
                      style={inputStyle}
                    />
                  </div>
                  <div>
                    <label htmlFor="gm-age" style={labelStyle}>
                      {isHi ? "उम्र" : "Age"}
                    </label>
                    <input
                      id="gm-age"
                      type="number"
                      min={0}
                      max={120}
                      value={draft.age}
                      onChange={(e) => setDraft((d) => ({ ...d, age: e.target.value }))}
                      style={inputStyle}
                    />
                  </div>
                  <div>
                    <label htmlFor="gm-family" style={labelStyle}>
                      {isHi ? "परिवार" : "Family group"}
                    </label>
                    <input
                      id="gm-family"
                      type="text"
                      value={draft.family_id}
                      onChange={(e) => setDraft((d) => ({ ...d, family_id: e.target.value }))}
                      placeholder={isHi ? "जैसे: F_SHARMA" : "e.g. F_SHARMA"}
                      style={inputStyle}
                    />
                  </div>
                </div>

                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr))", gap: 10 }}>
                  <div>
                    <label htmlFor="gm-side" style={labelStyle}>
                      {isHi ? "पक्ष" : "Side"}
                    </label>
                    <select
                      id="gm-side"
                      value={draft.side}
                      onChange={(e) => setDraft((d) => ({ ...d, side: e.target.value as Side }))}
                      style={inputStyle}
                    >
                      <option value="bride">{isHi ? "वधू पक्ष" : "Bride's side"}</option>
                      <option value="groom">{isHi ? "वर पक्ष" : "Groom's side"}</option>
                      <option value="both">{isHi ? "दोनों पक्ष" : "Both sides"}</option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="gm-diet" style={labelStyle}>
                      {isHi ? "भोजन" : "Diet"}
                    </label>
                    <select
                      id="gm-diet"
                      value={draft.diet}
                      onChange={(e) => setDraft((d) => ({ ...d, diet: e.target.value as Diet }))}
                      style={inputStyle}
                    >
                      <option value="veg">{isHi ? "शाकाहारी" : "Vegetarian"}</option>
                      <option value="jain">{isHi ? "जैन" : "Jain"}</option>
                      <option value="non_veg">{isHi ? "मांसाहारी" : "Non-veg"}</option>
                    </select>
                  </div>
                  <div>
                    <label htmlFor="gm-note" style={labelStyle}>
                      {isHi ? "नोट (वैकल्पिक)" : "Note (optional)"}
                    </label>
                    <input
                      id="gm-note"
                      type="text"
                      value={draft.relation_note}
                      onChange={(e) => setDraft((d) => ({ ...d, relation_note: e.target.value }))}
                      placeholder={isHi ? "जैसे: दादी / मामा" : "e.g. Nani / Uncle"}
                      style={inputStyle}
                    />
                  </div>
                </div>

                <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
                  <label
                    htmlFor="gm-wc"
                    style={{
                      minHeight: 44,
                      padding: "6px 11px",
                      borderRadius: 10,
                      border: draft.wheelchair ? "1.5px solid #1E523F" : "1px solid #D9C4AA",
                      background: draft.wheelchair ? "#E7F2ED" : "#FFFDF9",
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 7,
                      fontSize: "0.84rem",
                      fontWeight: 600,
                      cursor: "pointer",
                    }}
                  >
                    <input
                      id="gm-wc"
                      type="checkbox"
                      checked={draft.wheelchair}
                      onChange={(e) => setDraft((d) => ({ ...d, wheelchair: e.target.checked }))}
                      style={{ width: 17, height: 17, accentColor: "#5C1A2A" }}
                    />
                    <Accessibility size={15} aria-hidden="true" />
                    {isHi ? "व्हीलचेयर (2 सीटें)" : "Wheelchair (2 seats)"}
                  </label>

                  <label
                    htmlFor="gm-elder"
                    style={{
                      minHeight: 44,
                      padding: "6px 11px",
                      borderRadius: 10,
                      border: draft.is_elder || parsedAge >= 70 ? "1.5px solid #C84B28" : "1px solid #D9C4AA",
                      background: draft.is_elder || parsedAge >= 70 ? "#FCECE6" : "#FFFDF9",
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 7,
                      fontSize: "0.84rem",
                      fontWeight: 600,
                      cursor: "pointer",
                    }}
                  >
                    <input
                      id="gm-elder"
                      type="checkbox"
                      checked={draft.is_elder || parsedAge >= 70}
                      onChange={(e) => setDraft((d) => ({ ...d, is_elder: e.target.checked }))}
                      style={{ width: 17, height: 17, accentColor: "#5C1A2A" }}
                    />
                    <Flame size={15} aria-hidden="true" />
                    {isHi ? "बुजुर्ग (गर्म सीट)" : "Elder (warm seat)"}
                  </label>

                  {isMinor && (
                    <span
                      style={{
                        display: "inline-flex",
                        alignItems: "center",
                        gap: 5,
                        padding: "6px 10px",
                        borderRadius: 999,
                        background: "#FDF3DF",
                        border: "1px solid #E6C278",
                        color: "#5A3600",
                        fontSize: "0.78rem",
                        fontWeight: 600,
                      }}
                    >
                      <Baby size={14} aria-hidden="true" />
                      {isHi ? "बच्चे को वयस्क अभिभावक के साथ बिठाया जाएगा" : "Child — seated with an adult guardian"}
                    </span>
                  )}
                </div>

                {formErr && (
                  <div role="alert" style={{ color: "#7A1628", fontSize: "0.84rem", fontWeight: 600 }}>
                    {formErr}
                  </div>
                )}

                <div>
                  <button type="submit" className="btn btn-primary" style={{ minHeight: 44, padding: "0 16px" }}>
                    {editingId ? <Pencil size={15} aria-hidden="true" /> : <UserPlus size={15} aria-hidden="true" />}
                    {editingId
                      ? isHi
                        ? "परिवर्तन सहेजें"
                        : "Save guest"
                      : isHi
                        ? "मेहमान जोड़ें"
                        : "Add guest"}
                  </button>
                </div>
              </form>

              {/* Searchable list */}
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <div style={{ position: "relative" }}>
                  <Search
                    size={16}
                    aria-hidden="true"
                    style={{ position: "absolute", left: 12, top: "50%", transform: "translateY(-50%)", color: "#5F474B" }}
                  />
                  <input
                    type="search"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder={isHi ? "नाम या परिवार खोजें..." : "Search by name, family, or ID..."}
                    aria-label={isHi ? "मेहमान खोजें" : "Search guests"}
                    style={{ ...inputStyle, paddingLeft: 36 }}
                  />
                </div>

                {filtered.length === 0 ? (
                  <p style={{ margin: "6px 0", fontSize: "0.86rem", color: "var(--ink-muted, #5F474B)" }}>
                    {isHi ? "कोई मेहमान नहीं मिला।" : "No matching guests."}
                  </p>
                ) : (
                  <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                    {filtered.map((g) => {
                      const isConfirming = confirmDeleteId === g.id;
                      return (
                        <div
                          key={g.id}
                          style={{
                            padding: "8px 10px",
                            borderRadius: 10,
                            border: "1px solid var(--border, #E1D1BC)",
                            background: "#FFFDF9",
                            display: "flex",
                            alignItems: "center",
                            justifyContent: "space-between",
                            gap: 10,
                            flexWrap: "wrap",
                          }}
                        >
                          <div style={{ minWidth: 160, flex: 1 }}>
                            <div style={{ fontWeight: 700, fontSize: "0.88rem" }}>
                              {g.name}{" "}
                              <span style={{ fontWeight: 500, fontSize: "0.78rem", color: "#5F474B" }}>
                                · {g.age}y · {g.family_id}
                              </span>
                            </div>
                            <div style={{ fontSize: "0.76rem", color: "#5F474B", display: "flex", gap: 8, flexWrap: "wrap", marginTop: 2 }}>
                              <span>{g.side ?? "bride"}</span>
                              <span>{g.diet ?? "veg"}</span>
                              {(g.is_elder || g.age >= 70) && <span>Elder</span>}
                              {g.wheelchair && <span>Wheelchair</span>}
                              {(g.is_minor || g.age < 18) && <span>Child</span>}
                            </div>
                          </div>

                          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                            {isConfirming ? (
                              <>
                                <button
                                  type="button"
                                  className="btn btn-secondary"
                                  onClick={() => setConfirmDeleteId(null)}
                                  style={{ minHeight: 44, padding: "0 11px" }}
                                >
                                  {isHi ? "नहीं" : "Cancel"}
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-maroon"
                                  onClick={() => {
                                    onDeleteGuest(g.id);
                                    setConfirmDeleteId(null);
                                  }}
                                  style={{ minHeight: 44, padding: "0 11px", background: "#7A1628" }}
                                >
                                  {isHi ? "हटाएं" : "Confirm"}
                                </button>
                              </>
                            ) : (
                              <>
                                <button
                                  type="button"
                                  className="btn btn-secondary"
                                  aria-label={`${isHi ? "संपादित करें" : "Edit"} ${g.name}`}
                                  onClick={() => startEdit(g)}
                                  style={{ minHeight: 44, minWidth: 44, padding: "0 10px" }}
                                >
                                  <Pencil size={15} aria-hidden="true" />
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-ghost"
                                  aria-label={`${isHi ? "हटाएं" : "Delete"} ${g.name}`}
                                  onClick={() => setConfirmDeleteId(g.id)}
                                  style={{ minHeight: 44, minWidth: 44, padding: "0 10px", color: "#7A1628" }}
                                >
                                  <Trash2 size={15} aria-hidden="true" />
                                </button>
                              </>
                            )}
                          </div>
                        </div>
                      );
                    })}
                    {guests.length > filtered.length && !query.trim() && (
                      <div style={{ fontSize: "0.78rem", color: "#5F474B", textAlign: "center", paddingTop: 4 }}>
                        {isHi
                          ? `पहले ${filtered.length} मेहमान दिख रहे हैं (${guests.length} में से)। बाकी के लिए खोजें।`
                          : `Showing first ${filtered.length} of ${guests.length} guests. Type above to search.`}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </>
          ) : (
            <>
              <p style={{ margin: 0, fontSize: "0.9rem", color: "var(--ink-secondary, #4E353A)" }}>
                {isHi
                  ? "दो ऐसे मेहमान चुनें जिन्हें अलग-अलग मेज़ों पर बिठाना ज़रूरी है (जैसे नाराज़ चाचा और मामा)।"
                  : "Pick two guests who must sit at separate tables (for example, two feuding uncles)."}
              </p>

              <div
                style={{
                  padding: 14,
                  borderRadius: 12,
                  background: "var(--ivory, #FBF6EE)",
                  border: "1px solid var(--border, #E1D1BC)",
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
                  gap: 10,
                  alignItems: "end",
                }}
              >
                <div>
                  <label htmlFor="ka-a" style={labelStyle}>
                    {isHi ? "मेहमान A" : "Guest A"}
                  </label>
                  <select id="ka-a" value={pickA} onChange={(e) => setPickA(e.target.value)} style={inputStyle}>
                    <option value="">{isHi ? "चुनें..." : "Choose guest..."}</option>
                    {guests.map((g) => (
                      <option key={g.id} value={g.id}>
                        {g.name} ({g.family_id})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="ka-b" style={labelStyle}>
                    {isHi ? "मेहमान B" : "Guest B"}
                  </label>
                  <select id="ka-b" value={pickB} onChange={(e) => setPickB(e.target.value)} style={inputStyle}>
                    <option value="">{isHi ? "चुनें..." : "Choose guest..."}</option>
                    {guests.map((g) => (
                      <option key={g.id} value={g.id}>
                        {g.name} ({g.family_id})
                      </option>
                    ))}
                  </select>
                </div>
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={!canLinkPair}
                  onClick={() => {
                    if (!canLinkPair) return;
                    onToggleKeepApart(pickA, pickB);
                    setPickA("");
                    setPickB("");
                  }}
                  style={{ minHeight: 44, padding: "0 14px" }}
                >
                  <Plus size={16} aria-hidden="true" />
                  {alreadyLinked
                    ? isHi
                      ? "नियम हटाएं"
                      : "Remove link"
                    : isHi
                      ? "अलग रखें"
                      : "Keep apart"}
                </button>
              </div>

              {keepApartPairs.length === 0 ? (
                <p style={{ margin: 0, fontSize: "0.86rem", color: "#5F474B" }}>
                  {isHi ? "अभी कोई 'अलग रखें' नियम नहीं है।" : "No keep-apart pairs added yet."}
                </p>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {keepApartPairs.map(({ a, b, key }) => (
                    <div
                      key={key}
                      style={{
                        padding: "9px 12px",
                        borderRadius: 10,
                        background: "#F7ECEE",
                        border: "1px solid #D9AFB8",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        gap: 10,
                        flexWrap: "wrap",
                      }}
                    >
                      <span style={{ fontSize: "0.88rem", fontWeight: 600, color: "#3E0F1B" }}>
                        {a.name} &amp; {b.name} —{" "}
                        <span style={{ fontWeight: 500 }}>
                          {isHi ? "अलग मेज़ पर" : "must sit at separate tables"}
                        </span>
                      </span>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() => onToggleKeepApart(a.id, b.id)}
                        style={{ minHeight: 44, padding: "0 12px" }}
                      >
                        {isHi ? "हटाएं" : "Remove"}
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>

        <div
          style={{
            padding: "12px 20px 14px",
            borderTop: "1px solid var(--border, #E1D1BC)",
            background: "var(--ivory, #FBF6EE)",
            display: "flex",
            justifyContent: "flex-end",
          }}
        >
          <button type="button" className="btn btn-maroon" onClick={onClose} style={{ minHeight: 44, padding: "0 18px" }}>
            {isHi ? "हो गया" : "Done"}
          </button>
        </div>
      </div>
    </div>
  );
}
