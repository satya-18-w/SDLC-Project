"use client";

import { cn } from "@/lib/utils";
import type { WorkflowStatus } from "@/types/workflow";

const DOT_COLOR: Record<WorkflowStatus, string> = {
  idle: "bg-muted-foreground/40",
  running: "bg-info animate-pulse",
  awaiting_review: "bg-warning",
  complete: "bg-success",
  error: "bg-destructive",
};

export function StatusDot({
  status,
  className,
}: {
  status: WorkflowStatus;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-block size-2 shrink-0 rounded-full",
        DOT_COLOR[status],
        className,
      )}
      aria-label={status}
    />
  );
}
