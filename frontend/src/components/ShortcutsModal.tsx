import { useEffect, useId, useRef } from "react";
import { Keyboard, X } from "lucide-react";

export interface ShortcutsModalProps {
  open: boolean;
  lang: "en" | "hi";
  onClose: () => void;
}

export function ShortcutsModal({ open, lang, onClose }: ShortcutsModalProps) {
  const isHi = lang === "hi";
  const titleId = useId();
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;
    prevFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const timer = window.setTimeout(() => closeBtnRef.current?.focus(), 15);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", onKey);
      const prev = prevFocusRef.current;
      if (prev && prev.isConnected) prev.focus();
      prevFocusRef.current = null;
    };
  }, [open, onClose]);

  if (!open) return null;

  const rows = isHi
    ? [
        { keys: ["Ctrl", "Z"], desc: "पिछला सीट बदलाव पूर्ववत करें" },
        { keys: ["Ctrl", "Shift", "Z"], desc: "पूर्ववत किया बदलाव फिर से करें" },
        { keys: ["/"], desc: "मेहमान खोज बॉक्स पर जाएं" },
        { keys: ["Enter", "Space"], desc: "चयनित मेहमान या मेज़ का विवरण खोलें" },
        { keys: ["Esc"], desc: "मूव मोड या खुला डायलॉग बंद करें" },
        { keys: ["?"], desc: "यह कीबोर्ड शॉर्टकट सूची खोलें/बंद करें" },
      ]
    : [
        { keys: ["Ctrl", "Z"], desc: "Undo last manual guest move" },
        { keys: ["Ctrl", "Shift", "Z"], desc: "Redo undone guest move" },
        { keys: ["/"], desc: "Focus guest search input" },
        { keys: ["Enter", "Space"], desc: "Open selected guest or table details" },
        { keys: ["Esc"], desc: "Cancel move mode, clear search, or close dialog" },
        { keys: ["?"], desc: "Open or close keyboard shortcuts" },
      ];

  return (
    <div
      role="presentation"
      className="win-modal-backdrop"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className="win-modal-card"
        lang={lang}
      >
        <div className="win-modal-head">
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Keyboard size={18} aria-hidden="true" />
            <h2 id={titleId} className="win-modal-title">
              {isHi ? "कीबोर्ड शॉर्टकट" : "Keyboard shortcuts"}
            </h2>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            className="btn btn-ghost win-modal-close"
            aria-label={isHi ? "शॉर्टकट बंद करें" : "Close keyboard shortcuts"}
            onClick={onClose}
          >
            <X size={16} aria-hidden="true" />
          </button>
        </div>

        <div className="win-modal-body">
          <dl className="shortcut-list">
            {rows.map((row) => (
              <div key={row.desc} className="shortcut-row">
                <dt className="shortcut-keys">
                  {row.keys.map((k, idx) => (
                    <span key={k}>
                      <kbd className="kbd-key">{k}</kbd>
                      {idx < row.keys.length - 1 ? <span className="kbd-plus">+</span> : null}
                    </span>
                  ))}
                </dt>
                <dd className="shortcut-desc">{row.desc}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
    </div>
  );
}
