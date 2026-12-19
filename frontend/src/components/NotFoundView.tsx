import { ArrowLeft, Compass } from "lucide-react";

export interface NotFoundViewProps {
  lang: "en" | "hi";
  routeHash: string;
  onGoHome: () => void;
}

export function NotFoundView({ lang, routeHash, onGoHome }: NotFoundViewProps) {
  const isHi = lang === "hi";
  return (
    <section
      className="surface-card notfound-card fade-in"
      aria-label={isHi ? "पेज नहीं मिला" : "Page not found"}
    >
      <div className="notfound-emblem" aria-hidden="true">
        <Compass size={28} />
      </div>
      <span className="win-eyebrow">404</span>
      <h2 className="win-panel-title" style={{ fontSize: "1.5rem" }}>
        {isHi ? "यह मेज़ हॉल में नहीं मिली" : "We couldn't find that table in the hall"}
      </h2>
      <p className="notfound-text">
        {isHi
          ? `अज्ञात मार्ग: ${routeHash}। मुख्य सीटिंग हॉल पर वापस लौटें या जज पेज खोलें।`
          : `Unknown route: ${routeHash}. Head back to the main seating hall to keep planning.`}
      </p>
      <div className="action-group" style={{ justifyContent: "center" }}>
        <button type="button" className="btn btn-primary" onClick={onGoHome}>
          <ArrowLeft size={15} aria-hidden="true" />
          {isHi ? "सीटिंग हॉल पर लौटें" : "Back to Seating Hall"}
        </button>
      </div>
    </section>
  );
}
