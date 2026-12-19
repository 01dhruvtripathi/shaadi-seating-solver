import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, X } from "lucide-react";

export interface GuidedTourProps {
  open: boolean;
  lang: "en" | "hi";
  step: number;
  onStepChange: (nextStep: number) => void;
  onClose: () => void;
}

interface TourStepDef {
  key: string;
  en: { title: string; body: string };
  hi: { title: string; body: string };
}

const TOUR_STEPS: TourStepDef[] = [
  {
    key: "warmth",
    en: {
      title: "1. Warmth colors",
      body: "Terracotta marks warm tables near heaters; slate-blue marks cool spots near doors. Icons and stripes also show every zone clearly.",
    },
    hi: {
      title: "1. गर्मी के रंग",
      body: "टेराकोटा रंग हीटर के पास गर्म मेज़ें दिखाता है; नीला रंग दरवाज़ों के पास ठंडी जगह। आइकन और धारियाँ भी हर ज़ोन दिखाती हैं।",
    },
  },
  {
    key: "why-here",
    en: {
      title: "2. Click a guest for Why here?",
      body: "Tap any guest dot or table to see plain reasons for that seat, and lock guests whose place cards are already printed.",
    },
    hi: {
      title: "2. कारण जानने के लिए मेहमान चुनें",
      body: "किसी भी मेहमान या मेज़ पर क्लिक करें और देखें कि उन्हें वहाँ क्यों बिठाया गया है। छपे हुए कार्ड वाले मेहमान लॉक कर दें।",
    },
  },
  {
    key: "plans",
    en: {
      title: "3. Plan options",
      body: "Compare Comfort first (warmest for elders), Family first (families together), and Fewest changes in one tap.",
    },
    hi: {
      title: "3. योजना विकल्प",
      body: "आराम पहले (बुजुर्गों के लिए गर्म), परिवार पहले (परिवार साथ), और सबसे कम बदलाव — एक क्लिक में तुलना करें।",
    },
  },
  {
    key: "late-rsvp",
    en: {
      title: "4. Late RSVP",
      body: "When a surprise family confirms late, add them here and re-seat cleanly without moving locked guests.",
    },
    hi: {
      title: "4. देर से आने वाले मेहमान",
      body: "अगर कोई परिवार देर से कन्फ़र्म करे, तो उन्हें यहाँ जोड़ें और लॉक किए मेहमान हिलाए बिना जगह बनाएं।",
    },
  },
  {
    key: "export",
    en: {
      title: "5. Export & print",
      body: "Download the seating CSV, print hall charts and place cards, or copy a crisp summary for WhatsApp.",
    },
    hi: {
      title: "5. एक्सपोर्ट और प्रिंट",
      body: "सीटिंग CSV डाउनलोड करें, हॉल चार्ट प्रिंट करें, या WhatsApp के लिए तैयार सारांश कॉपी करें।",
    },
  },
];

interface RectBox {
  top: number;
  left: number;
  width: number;
  height: number;
}

export function GuidedTour({ open, lang, step, onStepChange, onClose }: GuidedTourProps) {
  const isHi = lang === "hi";
  const clamped = Math.max(0, Math.min(TOUR_STEPS.length - 1, step));
  const def = TOUR_STEPS[clamped];
  const copy = isHi ? def.hi : def.en;
  const titleId = useId();
  const nextBtnRef = useRef<HTMLButtonElement | null>(null);
  const [targetRect, setTargetRect] = useState<RectBox | null>(null);
  const [viewport, setViewport] = useState({ w: 1200, h: 800 });

  useLayoutEffect(() => {
    if (!open || typeof window === "undefined") return;
    const measure = () => {
      const w = window.innerWidth;
      const h = window.innerHeight;
      setViewport({ w, h });
      const el = document.querySelector<HTMLElement>(`[data-tour="${def.key}"]`);
      if (!el) {
        setTargetRect(null);
        return;
      }
      const r = el.getBoundingClientRect();
      const visible = r.width > 4 && r.height > 4 && r.bottom > 0 && r.top < h;
      setTargetRect(
        visible
          ? { top: r.top, left: r.left, width: r.width, height: r.height }
          : null
      );
    };
    const el = document.querySelector<HTMLElement>(`[data-tour="${def.key}"]`);
    if (el && typeof el.scrollIntoView === "function") {
      try {
        el.scrollIntoView({ block: "nearest", inline: "nearest" });
      } catch {
        /* ignore in jsdom */
      }
    }
    measure();
    window.addEventListener("resize", measure);
    window.addEventListener("scroll", measure, true);
    return () => {
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", measure, true);
    };
  }, [open, def.key]);

  useEffect(() => {
    if (!open) return;
    const timer = window.setTimeout(() => nextBtnRef.current?.focus(), 20);
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [open, clamped, onClose]);

  if (!open) return null;

  const isLast = clamped === TOUR_STEPS.length - 1;
  const isMobile = viewport.w < 640;
  const cardWidth = Math.min(360, viewport.w - 24);

  let cardStyle: React.CSSProperties;
  if (!targetRect || isMobile) {
    cardStyle = {
      position: "fixed",
      left: "50%",
      top: "50%",
      transform: "translate(-50%, -50%)",
      width: cardWidth,
    };
  } else {
    const spaceBelow = viewport.h - (targetRect.top + targetRect.height);
    const topPos =
      spaceBelow >= 210
        ? Math.min(viewport.h - 210, targetRect.top + targetRect.height + 14)
        : Math.max(12, targetRect.top - 196);
    const leftPos = Math.max(
      12,
      Math.min(viewport.w - cardWidth - 12, targetRect.left + targetRect.width / 2 - cardWidth / 2)
    );
    cardStyle = {
      position: "fixed",
      top: topPos,
      left: leftPos,
      width: cardWidth,
    };
  }

  return (
    <div style={{ position: "fixed", inset: 0, zIndex: 1120, pointerEvents: "none" }} lang={lang}>
      <div
        aria-hidden="true"
        onClick={onClose}
        style={{
          position: "fixed",
          inset: 0,
          background: "rgba(38, 10, 17, 0.34)",
          pointerEvents: "auto",
        }}
      />

      {targetRect && (
        <div
          aria-hidden="true"
          className="tour-spotlight-ring"
          style={{
            position: "fixed",
            top: Math.max(2, targetRect.top - 5),
            left: Math.max(2, targetRect.left - 5),
            width: Math.min(viewport.w - 4, targetRect.width + 10),
            height: Math.min(viewport.h - 4, targetRect.height + 10),
            borderRadius: 12,
            border: "3px solid #F5B841",
            boxShadow: "0 0 0 4px rgba(92, 26, 42, 0.8), 0 0 24px rgba(245, 184, 65, 0.65)",
            pointerEvents: "none",
          }}
        />
      )}

      <div
        role="dialog"
        aria-modal="false"
        aria-labelledby={titleId}
        style={{
          ...cardStyle,
          pointerEvents: "auto",
          background: "var(--ivory-card, #FFFDF9)",
          borderRadius: 16,
          border: "2px solid #E89B1C",
          boxShadow: "0 20px 48px rgba(38, 10, 17, 0.35)",
          overflow: "hidden",
          color: "var(--ink, #2C181C)",
        }}
      >
        <div
          style={{
            padding: "12px 14px 10px",
            background: "linear-gradient(135deg, #3E0F1B 0%, #5C1A2A 100%)",
            color: "#FFFDF9",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 8,
          }}
        >
          <div>
            <div style={{ fontSize: "0.72rem", fontWeight: 700, color: "#FFE29A", letterSpacing: "0.05em" }}>
              {isHi
                ? `टूर ${clamped + 1} / ${TOUR_STEPS.length}`
                : `Quick tour · ${clamped + 1} of ${TOUR_STEPS.length}`}
            </div>
            <h2
              id={titleId}
              style={{
                margin: "2px 0 0",
                fontFamily: "var(--font-display, Fraunces, Georgia, serif)",
                fontSize: "1.08rem",
                lineHeight: 1.25,
                color: "#FFFDF9",
              }}
            >
              {copy.title}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={isHi ? "टूर बंद करें" : "Close tour"}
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
              flexShrink: 0,
            }}
          >
            <X size={17} aria-hidden="true" />
          </button>
        </div>

        <div style={{ padding: "14px 16px 10px" }}>
          <p style={{ margin: 0, fontSize: "0.88rem", lineHeight: 1.5, color: "var(--ink-secondary, #4E353A)" }}>
            {copy.body}
          </p>

          <div
            role="tablist"
            aria-label={isHi ? "टूर चरण" : "Tour steps"}
            style={{ display: "flex", alignItems: "center", gap: 6, marginTop: 12 }}
          >
            {TOUR_STEPS.map((s, idx) => (
              <button
                key={s.key}
                type="button"
                role="tab"
                aria-selected={idx === clamped}
                aria-label={isHi ? `चरण ${idx + 1}` : `Go to step ${idx + 1}`}
                onClick={() => onStepChange(idx)}
                style={{
                  minWidth: 44,
                  minHeight: 44,
                  margin: "-10px -8px",
                  padding: 0,
                  border: 0,
                  background: "transparent",
                  cursor: "pointer",
                  display: "grid",
                  placeItems: "center",
                }}
              >
                <span
                  aria-hidden="true"
                  style={{
                    width: idx === clamped ? 18 : 8,
                    height: 8,
                    borderRadius: 999,
                    background: idx === clamped ? "#5C1A2A" : idx < clamped ? "#E89B1C" : "#D9C4AA",
                  }}
                />
              </button>
            ))}
          </div>
        </div>

        <div
          style={{
            padding: "10px 14px 12px",
            borderTop: "1px solid var(--border, #E1D1BC)",
            background: "var(--ivory, #FBF6EE)",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 8,
            flexWrap: "wrap",
          }}
        >
          <button
            type="button"
            className="btn btn-ghost"
            onClick={onClose}
            style={{ minHeight: 44, padding: "0 12px", fontWeight: 600 }}
          >
            {isHi ? "छोड़ें" : "Skip"}
          </button>

          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={clamped === 0}
              onClick={() => onStepChange(Math.max(0, clamped - 1))}
              style={{ minHeight: 44, padding: "0 12px" }}
            >
              <ChevronLeft size={16} aria-hidden="true" />
              {isHi ? "पीछे" : "Back"}
            </button>
            <button
              ref={nextBtnRef}
              type="button"
              className="btn btn-primary"
              onClick={() => {
                if (isLast) onClose();
                else onStepChange(clamped + 1);
              }}
              style={{ minHeight: 44, padding: "0 16px" }}
            >
              {isLast ? (isHi ? "हो गया" : "Done") : isHi ? "आगे" : "Next"}
              {!isLast && <ChevronRight size={16} aria-hidden="true" />}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
