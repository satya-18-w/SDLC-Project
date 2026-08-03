import { Badge } from "@/components/ui/badge";
import { Spinner } from "@/components/ui/spinner";
import { cn } from "@/lib/utils";
import type { WorkflowStatus } from "@/types/workflow";

const STATUS_META: Record<
  WorkflowStatus,
  { label: string; variant: "success" | "warning" | "info" | "secondary" | "destructive" }
> = {
  idle: { label: "Idle", variant: "secondary" },
  running: { label: "Running", variant: "info" },
  awaiting_review: { label: "Needs review", variant: "warning" },
  complete: { label: "Complete", variant: "success" },
  error: { label: "Error", variant: "destructive" },
};

export function StatusBadge({
  status,
  showSpinner = false,
  className,
}: {
  status: WorkflowStatus;
  showSpinner?: boolean;
  className?: string;
}) {
  const meta = STATUS_META[status];
  return (
    <Badge variant={meta.variant} className={cn("capitalize", className)}>
      {status === "running" && showSpinner && <Spinner className="size-3" />}
      <span className={cn(status === "awaiting_review" && "animate-pulse")}>
        {meta.label}
      </span>
    </Badge>
  );
}
