import type {
  EventResponse,
  PlanStateResponse,
  RepairPayload,
  RepairResponse,
  Scenario,
  SolveResponse,
} from "./types";

const RAW_BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8787";
export const API_BASE_URL = RAW_BASE.replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(message: string, status: number, detail = "") {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
    });
  } catch (err) {
    const reason = err instanceof Error ? err.message : "Network error";
    throw new ApiError(
      `Unable to reach solver API at ${API_BASE_URL}. Start local_api.py or check VITE_API_URL.`,
      0,
      reason,
    );
  }

  const text = await response.text();
  let parsed: unknown = null;
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = null;
    }
  }

  if (!response.ok) {
    const obj = parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : null;
    const msg =
      (obj && typeof obj.error === "string" && obj.error) ||
      (obj && typeof obj.message === "string" && obj.message) ||
      `API request failed (${response.status} ${response.statusText})`;
    const detail = obj && typeof obj.detail === "string" ? obj.detail : text.slice(0, 240);
    throw new ApiError(msg, response.status, detail);
  }

  if (parsed === null) {
    throw new ApiError(`API returned an empty or invalid JSON response from ${path}.`, response.status);
  }

  return parsed as T;
}

export function seedDemo(scenario: Scenario, eventId?: string): Promise<EventResponse> {
  const body: { scenario: Scenario; event_id?: string } = { scenario };
  if (eventId) {
    body.event_id = eventId;
  }
  return requestJson<EventResponse>("/events/seed-demo", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function solveEvent(eventId: string, seed?: number): Promise<SolveResponse> {
  const body: { event_id: string; seed?: number } = { event_id: eventId };
  if (typeof seed === "number") {
    body.seed = seed;
  }
  return requestJson<SolveResponse>("/solve", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function repairEvent(payload: RepairPayload): Promise<RepairResponse> {
  return requestJson<RepairResponse>("/repair", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getPlan(eventId: string, version?: number): Promise<PlanStateResponse> {
  const qs = typeof version === "number" ? `?version=${encodeURIComponent(String(version))}` : "";
  return requestJson<PlanStateResponse>(`/plan/${encodeURIComponent(eventId)}${qs}`, {
    method: "GET",
  });
}
