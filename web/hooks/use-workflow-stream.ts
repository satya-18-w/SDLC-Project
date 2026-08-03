"use client";

import * as React from "react";
import { useQueryClient } from "@tanstack/react-query";
import { isBackendConnected } from "@/services/api";

/**
 * Subscribes to the backend's SSE progress stream
 * (`GET /api/v1/workflow/{id}/stream`, docs/API.md §5) and invalidates the
 * `["workflow", taskId]` query on every event so `useWorkflow`'s poll picks
 * up the change immediately instead of waiting for its interval.
 *
 * The backend's first-pass SSE only emits run-boundary events
 * (`state.update`/`interrupt`/`done`/`error`), not full state - so rather
 * than hand-merge partial payloads into the cached snapshot, each event
 * just triggers a real refetch. Falls back to nothing (silently) when no
 * backend is configured or `EventSource` isn't available (SSR); the
 * existing poll in `useWorkflow` keeps the UI live either way.
 *
 * Returns whether the stream is currently connected, so callers can slow or
 * pause their own polling while it's live.
 */
export function useWorkflowStream(taskId: string | null) {
  const queryClient = useQueryClient();
  const [connected, setConnected] = React.useState(false);

  React.useEffect(() => {
    // No synchronous setState here: `connected` starts `false` and every
    // exit path below (early return, cleanup, onerror) already leaves or
    // resets it to `false`, so there's nothing to reset eagerly on entry.
    if (!taskId || !isBackendConnected || typeof EventSource === "undefined") return;

    const base = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/$/, "");
    const source = new EventSource(`${base}/api/v1/workflow/${taskId}/stream`, {
      withCredentials: true,
    });

    const invalidate = () => queryClient.invalidateQueries({ queryKey: ["workflow", taskId] });

    source.onopen = () => setConnected(true);
    source.addEventListener("state.update", invalidate);
    source.addEventListener("interrupt", invalidate);
    source.addEventListener("done", () => {
      invalidate();
      source.close();
    });
    // Note: the backend also emits a custom named `event: error` message
    // (docs/API.md §5, e.g. on task deletion) - deliberately not handled via
    // a separate `addEventListener("error", ...)`, since per the EventSource
    // spec that event *type* is the same channel `onerror` uses for
    // connection-level failures; listening on both would double-fire for
    // one and misinterpret the other. `getWorkflow`'s own error handling in
    // `useWorkflow` already covers a deleted/missing task.
    source.onerror = () => {
      setConnected(false);
      source.close();
    };

    return () => {
      source.close();
      setConnected(false);
    };
  }, [taskId, queryClient]);

  return { connected };
}
