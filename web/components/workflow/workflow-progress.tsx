"use client";

import * as React from "react";
import { Check, Loader2, Lock } from "lucide-react";
import type { WorkflowSnapshot } from "@/types/workflow";
import { cn } from "@/lib/utils";

/** Compact vertical stage list for the right context panel. */
export function WorkflowProgress({
  snapshot,
  className,
}: {
  snapshot: WorkflowSnapshot;
  className?: string;
}) {
  const { stages, status } = snapshot;

  return (
    <div className={cn("flex flex-col", className)}>
      <div className="flex items-center justify-between px-4 pt-4">
        <h3 className="text-sm font-medium">Pipeline</h3>
        {status === "running" && (
          <span className="flex items-center gap-1 text-xs text-primary">
            <Loader2 className="size-3 animate-spin" /> In progress
          </span>
        )}
      </div>
      <div className="mt-3 space-y-1 px-3 pb-4">
        {stages.map((stage) => {
          const isActive = stage.status === "active";
          const isDone = stage.status === "complete";
          const isLocked = stage.status === "pending";
          return (
            <div
              key={stage.key}
              className={cn(
                "flex items-center gap-2.5 rounded-lg px-2 py-1.5 text-[13px] transition-colors",
                isActive && "bg-accent/60",
              )}
            >
              <div
                className={cn(
                  "flex size-5 shrink-0 items-center justify-center rounded-full border transition-colors",
                  isDone && "border-transparent bg-success text-success-foreground",
                  isActive && "border-primary text-primary",
                  isLocked && "border-border text-muted-foreground/40",
                )}
              >
                {isDone ? (
                  <Check className="size-3" />
                ) : isActive ? (
                  <Loader2 className="size-3 animate-spin" />
                ) : (
                  <Lock className="size-2.5" />
                )}
              </div>
              <span
                className={cn(
                  "truncate",
                  isDone && "text-muted-foreground line-through decoration-muted-foreground/40",
                  isActive && "font-medium text-foreground",
                  isLocked && "text-muted-foreground/50",
                )}
              >
                {stage.label}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
