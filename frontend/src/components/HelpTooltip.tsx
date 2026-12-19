import { useEffect, useId, useRef, useState } from "react";
import { HelpCircle } from "lucide-react";

export interface HelpTooltipProps {
  text: string;
  label?: string;
}

export function HelpTooltip({ text, label = "More info" }: HelpTooltipProps) {
  const [open, setOpen] = useState(false);
  const [pinned, setPinned] = useState(false);
  const [alignRight, setAlignRight] = useState(false);
  const wrapRef = useRef<HTMLSpanElement | null>(null);
  const tooltipId = useId();

  useEffect(() => {
    if (!open) return;
    if (wrapRef.current && typeof window !== "undefined") {
      const rect = wrapRef.current.getBoundingClientRect();
      setAlignRight(rect.left > window.innerWidth / 2);
    }
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
        setPinned(false);
      }
    };
    const onPointerDown = (e: MouseEvent | TouchEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setOpen(false);
        setPinned(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("touchstart", onPointerDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("touchstart", onPointerDown);
    };
  }, [open]);

  return (
    <span
      ref={wrapRef}
      style={{ position: "relative", display: "inline-flex", alignItems: "center" }}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => {
        if (!pinned) setOpen(false);
      }}
    >
      <button
        type="button"
        aria-label={label}
        aria-expanded={open}
        aria-describedby={open ? tooltipId : undefined}
        onFocus={() => setOpen(true)}
        onBlur={() => {
          if (!pinned) setOpen(false);
        }}
        onClick={(e) => {
          e.stopPropagation();
          const next = !pinned;
          setPinned(next);
          setOpen(next);
        }}
        style={{
          minWidth: 44,
          minHeight: 44,
          margin: "-10px -8px",
          padding: 0,
          border: 0,
          background: "transparent",
          cursor: "pointer",
          display: "inline-flex",
          alignItems: "center",
          justifyContent: "center",
          borderRadius: 999,
          color: "var(--maroon, #5C1A2A)",
        }}
      >
        <span
          aria-hidden="true"
          style={{
            width: 24,
            height: 24,
            borderRadius: 999,
            border: "1.5px solid var(--maroon-border, #D9AFB8)",
            background: open ? "var(--maroon, #5C1A2A)" : "var(--ivory-warm, #F4EBDC)",
            color: open ? "#FFFDF9" : "var(--maroon, #5C1A2A)",
            display: "grid",
            placeItems: "center",
          }}
        >
          <HelpCircle size={14} />
        </span>
      </button>

      {open && (
        <span
          id={tooltipId}
          role="tooltip"
          style={{
            position: "absolute",
            top: "calc(100% + 4px)",
            ...(alignRight ? { right: 0 } : { left: 0 }),
            zIndex: 1200,
            width: "max-content",
            maxWidth: "min(280px, calc(100vw - 32px))",
            padding: "9px 12px",
            borderRadius: 10,
            background: "#3E0F1B",
            color: "#FFFDF9",
            border: "1px solid #F5B841",
            boxShadow: "0 10px 26px rgba(38, 10, 17, 0.28)",
            fontSize: "0.79rem",
            lineHeight: 1.45,
            fontWeight: 500,
            textAlign: "left",
            whiteSpace: "normal",
          }}
        >
          {text}
        </span>
      )}
    </span>
  );
}
