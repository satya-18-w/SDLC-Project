import { isBackendConnected } from "./api";

/** Observability endpoints on the FastAPI backend (docs/BLUEPRINT_V3.md §7.1). */
const BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

export interface UsageSnapshot {
  call_count: number;
  estimated_prompt_tokens: number;
  estimated_completion_tokens: number;
}

export interface AuditEvent {
  id: string;
  event_type: string;
  task_id: string | null;
  detail: Record<string, unknown>;
  created_at: string;
}

export interface TracingStatus {
  service_name: string;
  otlp_endpoint_configured: boolean;
  console_export_enabled: boolean;
}

export interface ObservabilitySummary {
  usage: UsageSnapshot;
  audit: {
    by_event_type: Record<string, number>;
    recent: AuditEvent[];
  };
  tracing: TracingStatus;
}

export function getObservabilitySummary(): Promise<ObservabilitySummary | null> {
  if (!isBackendConnected) return Promise.resolve(null);
  return fetch(`${BASE}/api/v1/observability/summary`, { credentials: "include" }).then((res) => {
    if (!res.ok) throw new Error(`Observability API ${res.status}`);
    return res.json() as Promise<ObservabilitySummary>;
  });
}
