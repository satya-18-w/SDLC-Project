"use client";

import * as React from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Check, Loader2, TriangleAlert, UserRoundCheck, Ellipsis } from "lucide-react";
import type { AgentActivity } from "@/types/workflow";
import { cn } from "@/lib/utils";
import { ScrollArea } from "@/components/ui/scroll-area";

const STATUS_ICON = {
  thinking: Ellipsis,
  working: Loader2,
  done: Check,
  waiting: UserRoundCheck,
  error: TriangleAlert,
};

const STATUS_COLOR: Record<AgentActivity["status"], string> = {
  thinking: "text-muted-foreground",
  working: "text-primary",
  done: "text-success",
  waiting: "text-warning",
  error: "text-destructive",
};

function ActivityRow({ activity }: { activity: AgentActivity }) {
  const Icon = STATUS_ICON[activity.status];
  return (
    <motion.li
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className="flex gap-2.5 py-2"
    >
      <div className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-md bg-accent/70">
        <Icon
          className={cn(
            "size-3.5",
            STATUS_COLOR[activity.status],
            activity.status === "working" && "animate-spin",
          )}
        />
      </div>
      <div className="min-w-0 flex-1">
        <p className="flex items-baseline gap-2 text-[13px]">
          <span className="shrink-0 font-medium text-foreground">{activity.agent}</span>
          <span className="truncate text-muted-foreground">{activity.message}</span>
        </p>
        <p className="text-xs text-muted-foreground/70">
          {new Date(activity.timestamp).toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
          })}
        </p>
      </div>
    </motion.li>
  );
}

export function AgentActivityFeed({
  activity,
  className,
}: {
  activity: AgentActivity[];
  className?: string;
}) {
  const endRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [activity.length]);

  return (
    <div className={cn("flex flex-col", className)}>
      <div className="flex items-center justify-between px-4 pt-4">
        <h3 className="text-sm font-medium">Agent activity</h3>
        <span className="text-xs text-muted-foreground">{activity.length} events</span>
      </div>
      <ScrollArea className="mt-2 flex-1 px-4 pb-4">
        <ul className="divide-y divide-border/60">
          <AnimatePresence initial={false}>
            {activity.map((a) => (
              <ActivityRow key={a.id} activity={a} />
            ))}
          </AnimatePresence>
        </ul>
        <div ref={endRef} />
      </ScrollArea>
    </div>
  );
}
