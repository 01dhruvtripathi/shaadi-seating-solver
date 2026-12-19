import type {
  CreateCustomEventPayload,
  CreateCustomEventResponse,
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
  code: string;
  requestId: string;

  constructor(message: string, status: number, detail = "", code = "", requestId = "") {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.code = code;
    this.requestId = requestId;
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
      "NETWORK_ERROR",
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
    const code = obj && typeof obj.code === "string" ? obj.code : "";
    const requestId =
      (obj && typeof obj.request_id === "string" && obj.request_id) ||
      response.headers.get("x-request-id") ||
      "";
    const msg =
      response.status === 429
        ? "Too many requests right now. Please wait a couple of seconds and retry."
        : (obj && typeof obj.error === "string" && obj.error) ||
          (obj && typeof obj.message === "string" && obj.message) ||
          `API request failed (${response.status} ${response.statusText})`;
    const detailParts: string[] = [];
    if (obj && typeof obj.detail === "string" && obj.detail) {
      detailParts.push(obj.detail);
    } else if (!obj && text) {
      detailParts.push(text.slice(0, 200));
    }
    if (code) detailParts.push(`Code: ${code}`);
    if (requestId) detailParts.push(`Ref: ${requestId}`);
    throw new ApiError(msg, response.status, detailParts.join(" · "), code, requestId);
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

export interface SolveEventOptions {
  seed?: number;
  frozenIds?: string[];
  currentAssignment?: Record<string, string>;
}

export function solveEvent(
  eventId: string,
  seedOrOptions?: number | SolveEventOptions,
): Promise<SolveResponse> {
  const opts: SolveEventOptions =
    typeof seedOrOptions === "number" ? { seed: seedOrOptions } : (seedOrOptions ?? {});
  const body: {
    event_id: string;
    seed?: number;
    frozen_ids?: string[];
    current_assignment?: Record<string, string>;
  } = { event_id: eventId };
  if (typeof opts.seed === "number") {
    body.seed = opts.seed;
  }
  if (opts.frozenIds && opts.frozenIds.length > 0 && opts.currentAssignment) {
    body.frozen_ids = opts.frozenIds;
    body.current_assignment = opts.currentAssignment;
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

export function createCustomEvent(
  payload: CreateCustomEventPayload,
): Promise<CreateCustomEventResponse> {
  return requestJson<CreateCustomEventResponse>("/events", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export interface HealthCheckResult {
  ok: boolean;
  latencyMs: number;
  status?: number;
  mode?: string;
}

export async function checkHealth(timeoutMs = 3500): Promise<HealthCheckResult> {
  const startedAt = typeof performance !== "undefined" ? performance.now() : Date.now();
  const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
  const timer =
    controller && typeof window !== "undefined"
      ? window.setTimeout(() => controller.abort(), timeoutMs)
      : null;
  try {
    const response = await fetch(`${API_BASE_URL}/health`, {
      method: "GET",
      signal: controller?.signal,
    });
    const endedAt = typeof performance !== "undefined" ? performance.now() : Date.now();
    let mode: string | undefined;
    try {
      const data = (await response.json()) as { mode?: unknown };
      if (typeof data?.mode === "string") mode = data.mode;
    } catch {
      // Ignore non-JSON health response bodies
    }
    return {
      ok: response.ok,
      latencyMs: Math.max(1, Math.round(endedAt - startedAt)),
      status: response.status,
      mode,
    };
  } catch {
    const endedAt = typeof performance !== "undefined" ? performance.now() : Date.now();
    return {
      ok: false,
      latencyMs: Math.max(1, Math.round(endedAt - startedAt)),
    };
  } finally {
    if (timer !== null && typeof window !== "undefined") window.clearTimeout(timer);
  }
}
