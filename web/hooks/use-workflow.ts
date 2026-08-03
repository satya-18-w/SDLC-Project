"use client";

import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/services/api";
import { useWorkflowStream } from "@/hooks/use-workflow-stream";
import type {
  ReviewType,
  StartWorkflowInput,
  SubmitReviewInput,
  WorkflowSnapshot,
} from "@/types/workflow";

const POLL_INTERVAL = 700;
// SSE already invalidates on every server-side event; fall back to a slow
// poll instead of no poll at all in case an event is ever missed.
const SSE_CONNECTED_POLL_INTERVAL = 5000;

export function useWorkflow(taskId: string | null) {
  const queryClient = useQueryClient();
  const { connected: streaming } = useWorkflowStream(taskId);

  const query = useQuery<WorkflowSnapshot>({
    queryKey: ["workflow", taskId],
    queryFn: () => api.getWorkflow(taskId!),
    enabled: Boolean(taskId),
    refetchInterval: (q) => {
      const status = q.state.data?.status;
      // Keep polling while agents are working; pause when awaiting input or done.
      if (status !== "running" && status !== "idle") return false;
      return streaming ? SSE_CONNECTED_POLL_INTERVAL : POLL_INTERVAL;
    },
    refetchIntervalInBackground: false,
  });

  const start = useMutation({
    mutationFn: (input: StartWorkflowInput) => api.startWorkflow(input),
    onSuccess: (snap) => {
      queryClient.setQueryData(["workflow", snap.taskId], snap);
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      queryClient.invalidateQueries({ queryKey: ["sessions"] });
    },
  });

  const submitRequirements = useMutation({
    mutationFn: (requirements: string[]) => api.submitRequirements(taskId!, requirements),
    onSuccess: (snap) => {
      queryClient.setQueryData(["workflow", snap.taskId], snap);
    },
  });

  const submitReview = useMutation({
    mutationFn: (input: SubmitReviewInput) => api.submitReview(taskId!, input),
    onSuccess: (snap) => {
      queryClient.setQueryData(["workflow", snap.taskId], snap);
    },
  });

  const remove = useMutation({
    mutationFn: () => api.deleteTask(taskId!),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: ["workflow", taskId] });
      queryClient.invalidateQueries({ queryKey: ["projects"] });
      queryClient.invalidateQueries({ queryKey: ["sessions"] });
    },
  });

  return {
    snapshot: query.data,
    status: query.data?.status,
    isLoading: query.isLoading,
    isFetching: query.isFetching,
    isError: query.isError,
    error: query.error,
    refetch: query.refetch,
    start,
    submitRequirements,
    submitReview,
    remove,
  };
}

/** Helper: returns the currently awaiting review, if any. */
export function useAwaitingReview(snapshot?: WorkflowSnapshot) {
  return React.useMemo(
    () => snapshot?.reviews.find((r) => r.awaiting) ?? null,
    [snapshot?.reviews],
  );
}

export function useReview(snapshot: WorkflowSnapshot | undefined, type: ReviewType) {
  return React.useMemo(() => snapshot?.reviews.filter((r) => r.type === type).pop(), [
    snapshot?.reviews,
    type,
  ]);
}
