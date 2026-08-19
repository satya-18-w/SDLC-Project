"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { Activity, Radio } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { isBackendConnected } from "@/services/api";
import { getObservabilitySummary } from "@/services/observability";

const EVENT_LABELS: Record<string, string> = {
  review_decision: "Review decisions",
  github_publish: "GitHub publishes",
  docker_publish: "Docker publishes",
  artifact_download: "Artifact downloads",
  login: "Logins",
  logout: "Logouts",
};

/** Real usage + audit + tracing-config panel (docs/BLUEPRINT_V3.md §7.1) —
 * replaces the "Planned" badge in Settings > Integrations. No new
 * instrumentation: surfaces what Phase 6 already collects. */
export function ObservabilityPanel() {
  const { data: summary, isLoading } = useQuery({
    queryKey: ["observability", "summary"],
    queryFn: getObservabilitySummary,
    enabled: isBackendConnected,
    refetchInterval: 15000,
  });

  const subtitle = !isBackendConnected
    ? "Connect a backend (NEXT_PUBLIC_API_URL) to enable"
    : isLoading
      ? "Loading…"
      : "Traces, metrics and logs for agent runs";

  return (
    <div className="rounded-xl border bg-card p-4" data-testid="observability-panel">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="flex size-9 items-center justify-center rounded-lg bg-accent/70">
            <Activity className="size-4 text-muted-foreground" />
          </span>
          <div>
            <p className="text-sm font-medium text-foreground">Observability</p>
            <p className="text-xs text-muted-foreground">{subtitle}</p>
          </div>
        </div>
        {!isBackendConnected ? (
          <Badge variant="secondary">Mock mode</Badge>
        ) : summary ? (
          <Badge variant="success">Live</Badge>
        ) : null}
      </div>

      {isBackendConnected && summary && (
        <div className="mt-3 space-y-3 border-t pt-3">
          <div className="grid grid-cols-3 gap-2 text-center">
            <Stat label="LLM calls" value={summary.usage.call_count} />
            <Stat label="Prompt tokens" value={summary.usage.estimated_prompt_tokens} />
            <Stat label="Completion tokens" value={summary.usage.estimated_completion_tokens} />
          </div>

          {Object.keys(summary.audit.by_event_type).length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {Object.entries(summary.audit.by_event_type).map(([type, count]) => (
                <Badge key={type} variant="outline">
                  {EVENT_LABELS[type] ?? type}: {count}
                </Badge>
              ))}
            </div>
          )}

          <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
            <Radio className="size-3.5" />
            {summary.tracing.otlp_endpoint_configured ? (
              <span>Exporting traces from &ldquo;{summary.tracing.service_name}&rdquo;</span>
            ) : summary.tracing.console_export_enabled ? (
              <span>Tracing to stdout (dev) — set OTEL_EXPORTER_OTLP_ENDPOINT for a real collector</span>
            ) : (
              <span>No trace collector configured — spans are created but not exported</span>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg bg-accent/40 py-2">
      <p className="text-sm font-semibold text-foreground">{value.toLocaleString()}</p>
      <p className="text-[11px] text-muted-foreground">{label}</p>
    </div>
  );
}
