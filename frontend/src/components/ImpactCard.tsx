import { Briefcase, Building2, HeartHandshake, X } from "lucide-react";

export interface ImpactCardProps {
  lang: "en" | "hi";
  onClose?: () => void;
}

export function ImpactCard({ lang, onClose }: ImpactCardProps) {
  const isHi = lang === "hi";
  const personas = isHi
    ? [
        {
          Icon: HeartHandshake,
          title: "सर्दियों की शादी वाला परिवार",
          pain: "दादा-दादी दरवाज़े की ठंडी हवा से दूर रहें, नाराज़ चाचा एक मेज़ पर न बैठें, और आख़िरी वक्त पर आए रिश्तेदार बिना कार्ड दोबारा छपवाए फिट हो जाएँ।",
          solution: "लाइव गर्माहट मैप, लॉक की गई छपी सीटें, और 'यहाँ क्यों?' कारण ताकि हर परिवार वाला खुद निर्णय समझ सके।",
        },
        {
          Icon: Briefcase,
          title: "छोटे शहर का वेडिंग प्लानर",
          pain: "स्प्रेडशीट में बार-बार नियम टूटना, व्हीलचेयर की दो-सीट जगह भूलना, और फ़ोन पर WhatsApp सारांश भेजना।",
          solution: "CSV इम्पोर्ट ग़लती सुझाव, एक-क्लिक WhatsApp सारांश, हिंदी/अंग्रेज़ी टॉगल और प्रिंट-रेडी टेबल कार्ड।",
        },
        {
          Icon: Building2,
          title: "वेन्यू मैनेजर",
          pain: "हीटर बंद होने या कम टेबल होने पर सीटिंग क्यों असंभव है, यह परिवार को साफ़ समझाने में परेशानी।",
          solution: "तुरंत कॉन्फ़्लिक्ट एक्सप्लेनर जो सटीक कमी दिखाता है और सबसे छोटा समाधान (जैसे हीटर चालू करना) सुझाता है।",
        },
      ]
    : [
        {
          Icon: HeartHandshake,
          title: "Family hosting a winter wedding",
          pain: "Grandparents must stay clear of doorway draughts, feuding uncles need separate tables, and late RSVPs shouldn't force reprinting every place card.",
          solution: "Live warmth map, printed-card seat locking, and plain-language 'Why here?' explanations anyone in the family can verify.",
        },
        {
          Icon: Briefcase,
          title: "Small-town wedding planner",
          pain: "Spreadsheets silently miss wheelchair aisle space, children without guardians, and family splits every time a guest list changes.",
          solution: "Forgiving CSV import with fix hints, minimal-ripple late RSVP repair, English/Hindi UI, WhatsApp summary, and printable table cards.",
        },
        {
          Icon: Building2,
          title: "Banquet hall & venue manager",
          pain: "When a patio heater fails or an aisle fills up, it is hard to show hosts exactly which rule broke and which fix works fastest.",
          solution: "Deterministic conflict diagnostics list the exact shortfall and ranked fixes with one-click re-solve verification.",
        },
      ];

  return (
    <section
      className="surface-card win-panel fade-in"
      aria-label={isHi ? "यह क्यों मायने रखता है" : "Why this matters"}
    >
      <div className="win-panel-head">
        <div>
          <span className="win-eyebrow">{isHi ? "उपयोग और प्रभाव" : "Real-World Impact"}</span>
          <h2 className="win-panel-title">{isHi ? "यह क्यों मायने रखता है" : "Why this matters"}</h2>
        </div>
        {onClose && (
          <button
            type="button"
            className="btn btn-ghost"
            aria-label={isHi ? "प्रभाव कार्ड बंद करें" : "Close Why this matters"}
            onClick={onClose}
          >
            <X size={15} aria-hidden="true" />
          </button>
        )}
      </div>

      <div className="impact-grid">
        {personas.map(({ Icon, title, pain, solution }) => (
          <article key={title} className="impact-persona">
            <div className="impact-persona-head">
              <span className="impact-icon" aria-hidden="true">
                <Icon size={16} />
              </span>
              <h3>{title}</h3>
            </div>
            <p className="impact-copy">
              <strong>{isHi ? "चुनौती: " : "Challenge: "}</strong>
              {pain}
            </p>
            <p className="impact-copy">
              <strong>{isHi ? "समाधान: " : "How it helps: "}</strong>
              {solution}
            </p>
          </article>
        ))}
      </div>
    </section>
  );
}
