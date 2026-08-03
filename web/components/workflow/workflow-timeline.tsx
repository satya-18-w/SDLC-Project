"use client";

import * as React from "react";
import { motion } from "framer-motion";
import { Check, Lock, Loader2 } from "lucide-react";
import type { WorkflowStage } from "@/types/workflow";
import { cn } from "@/lib/utils";

function StageNode({
  stage,
  index,
  total,
}: {
  stage: WorkflowStage;
  index: number;
  total: number;
}) {
  const isActive = stage.status === "active";
  const isDone = stage.status === "complete";
  const isLocked = stage.status === "pending";

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.06 }}
      className="relative pl-12"
    >
      {/* Rail */}
      <div className="absolute left-[15px] top-0 -ml-px h-full w-px bg-border" aria-hidden />
      <div className="absolute left-0 top-1.5">
        <motion.div
          animate={isActive ? { scale: [1, 1.12, 1] } : {}}
          transition={{ repeat: isActive ? Infinity : 0, duration: 1.6 }}
          className={cn(
            "flex size-8 items-center justify-center rounded-full border-2 transition-colors",
            isDone && "border-transparent bg-success text-success-foreground",
            isActive && "border-primary bg-primary/10 text-primary",
            isLocked && "border-border bg-card text-muted-foreground/50",
          )}
        >
          {isDone ? (
            <Check className="size-4" />
          ) : isActive ? (
            <Loader2 className="size-4 animate-spin" />
          ) : (
            <Lock className="size-3.5" />
          )}
        </motion.div>
      </div>

      <div className={cn("rounded-xl border bg-card p-4 transition-colors", isActive && "border-primary/30 shadow-sm")}>
        <div className="flex items-center justify-between">
          <div>
            <p
              className={cn(
                "text-sm font-medium",
                isLocked ? "text-muted-foreground/60" : "text-foreground",
              )}
            >
              {stage.label}
            </p>
            <p className="mt-0.5 text-xs text-muted-foreground">{stage.subtitle}</p>
          </div>
          {isActive && (
            <span className="flex items-center gap-1.5 text-xs font-medium text-primary">
              <span className="relative flex size-2">
                <span className="absolute inline-flex size-full animate-ping rounded-full bg-primary opacity-60" />
                <span className="relative inline-flex size-2 rounded-full bg-primary" />
              </span>
              Active
            </span>
          )}
        </div>

        {stage.nodes.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {stage.nodes.map((node) => {
              const nDone = node.status === "complete";
              const nActive = node.status === "active";
              return (
                <span
                  key={node.id}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-md border px-2 py-1 text-xs transition-colors",
                    nDone && "border-transparent bg-success/10 text-success",
                    nActive && "border-primary/40 bg-primary/10 text-primary",
                    node.status === "pending" && "border-border text-muted-foreground/60",
                    node.status === "skipped" && "border-border text-muted-foreground/40 line-through",
                  )}
                >
                  {nDone ? (
                    <Check className="size-3" />
                  ) : nActive ? (
                    <Loader2 className="size-3 animate-spin" />
                  ) : null}
                  {node.label}
                </span>
              );
            })}
          </div>
        )}
      </div>
    </motion.div>
  );
}

export function WorkflowTimeline({
  stages,
  compact = false,
}: {
  stages: WorkflowStage[];
  compact?: boolean;
}) {
  const visible = compact ? stages : stages;
  return (
    <div className={cn("flex flex-col gap-4", compact && "gap-3")}>
      {visible.map((stage, i) => (
        <StageNode key={stage.key} stage={stage} index={i} total={visible.length} />
      ))}
    </div>
  );
}
