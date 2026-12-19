import { t, type Lang } from "../i18n";

export const EVENT_QUERY_PARAM = "event";

export interface SummaryShareParams {
  eventName: string;
  totalGuests: number;
  rulesBroken: number;
  warmElders: number;
  totalElders: number;
  wcOk: number;
  totalWc: number;
  tablesUsed: number;
  shareUrl: string;
  lang: Lang;
}

export function getEventIdFromUrl(): string | null {
  try {
    if (typeof window === "undefined" || !window.location) return null;
    const params = new URLSearchParams(window.location.search);
    const val = params.get(EVENT_QUERY_PARAM)?.trim() ?? "";
    return val.length > 0 ? val : null;
  } catch {
    return null;
  }
}

export function setEventIdInUrl(eventId: string | null): void {
  try {
    if (typeof window === "undefined" || !window.history?.replaceState) return;
    const url = new URL(window.location.href);
    const clean = eventId?.trim() ?? "";
    if (clean) {
      url.searchParams.set(EVENT_QUERY_PARAM, clean);
    } else {
      url.searchParams.delete(EVENT_QUERY_PARAM);
    }
    window.history.replaceState(window.history.state, "", url.toString());
  } catch {
    // Ignore history API errors in restricted environments
  }
}

export function buildShareUrl(eventId: string): string {
  const encoded = encodeURIComponent(eventId.trim());
  try {
    if (typeof window === "undefined" || !window.location) {
      return `/?${EVENT_QUERY_PARAM}=${encoded}`;
    }
    const url = new URL(window.location.href);
    url.searchParams.set(EVENT_QUERY_PARAM, eventId.trim());
    url.hash = "";
    return url.toString();
  } catch {
    return `/?${EVENT_QUERY_PARAM}=${encoded}`;
  }
}

export function formatWhatsAppSummary(params: SummaryShareParams): string {
  const {
    eventName,
    totalGuests,
    rulesBroken,
    warmElders,
    totalElders,
    wcOk,
    totalWc,
    tablesUsed,
    shareUrl,
    lang,
  } = params;

  const lines = [
    `*${t(lang, "summary.shareHeader", { eventName })}*`,
    t(lang, "summary.shareMetrics", {
      total: totalGuests,
      broken: rulesBroken,
      warmElders,
      totalElders,
      wcOk,
      totalWc,
      tablesUsed,
    }),
  ];
  if (shareUrl.trim()) {
    lines.push(t(lang, "summary.shareLinkLine", { url: shareUrl.trim() }));
  }
  return lines.join("\n");
}

export async function copyTextToClipboard(text: string): Promise<boolean> {
  try {
    if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // Fall through to execCommand fallback
  }

  try {
    if (typeof document === "undefined" || !document.body) return false;
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.top = "-9999px";
    area.style.left = "-9999px";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.focus();
    area.select();
    const ok = document.execCommand("copy");
    document.body.removeChild(area);
    return ok;
  } catch {
    return false;
  }
}
