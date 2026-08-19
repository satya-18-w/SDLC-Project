"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { motion } from "framer-motion";
import {
  ArrowRight,
  Check,
  Download,
  ExternalLink,
  GitPullRequest,
  PartyPopper,
  Trash2,
  Package,
} from "lucide-react";
import { useWorkflow, useAwaitingReview } from "@/hooks/use-workflow";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/status-badge";
import { WorkflowTimeline } from "@/components/workflow/workflow-timeline";
import { ReviewCard } from "@/components/workflow/review-card";
import { DockerPublishButton } from "@/components/workflow/docker-publish-button";
import { Markdown } from "@/components/markdown/markdown";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

/**
 * The requirements gate renders its bullets as markdown (`- one` per line),
 * so an edit comes back from ReviewCard as markdown text - turn it back into
 * the `string[]` that `POST /workflow/{id}/requirements` expects. Heading and
 * blockquote lines come from the "None captured yet." placeholder body and
 * are not requirements.
 */
function parseRequirements(content: string): string[] {
  return content
    .split("\n")
    .map((line) => line.replace(/^\s*[-*]\s+/, "").trim())
    .filter((line) => line.length > 0 && !line.startsWith("#") && !line.startsWith(">"));
}

export function WorkflowView({ taskId }: { taskId: string }) {
  const router = useRouter();
  const {
    snapshot,
    isLoading,
    isError,
    status,
    submitRequirements,
    submitReview,
    remove,
  } = useWorkflow(taskId);

  const awaiting = useAwaitingReview(snapshot);
  const mutating =
    submitRequirements.isPending || submitReview.isPending;

  const handleDelete = async () => {
    if (!confirm("Delete this project and all its artifacts?")) return;
    try {
      await remove.mutateAsync();
      toast.success("Project deleted");
      router.push("/dashboard");
    } catch {
      toast.error("Failed to delete project");
    }
  };

  if (isLoading || !snapshot) {
    return <WorkflowSkeleton />;
  }

  if (isError) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-3 p-8 text-center">
        <p className="text-sm font-medium text-foreground">Workflow not found</p>
        <p className="max-w-sm text-sm text-muted-foreground">
          This project session no longer exists or has been removed.
        </p>
        <Button size="sm" onClick={() => router.push("/dashboard")}>
          Back to projects
        </Button>
      </div>
    );
  }

  const resolvedReviews = snapshot.reviews.filter((r) => !r.awaiting);
  const progressPct = Math.round(
    (snapshot.stages.filter((s) => s.status === "complete").length /
      snapshot.stages.length) *
      100,
  );

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto max-w-3xl px-5 py-6 lg:px-8">
        {/* Header */}
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className="flex flex-wrap items-start justify-between gap-3"
        >
          <div className="min-w-0">
            <div className="flex items-center gap-2.5">
              <h1 className="truncate text-xl font-semibold tracking-tight text-foreground">
                {snapshot.projectName}
              </h1>
              <StatusBadge status={snapshot.status} showSpinner />
            </div>
            <p className="mt-1 text-sm text-muted-foreground">{snapshot.description}</p>
            {snapshot.status === "running" && (
              <p className="mt-2 text-xs font-medium text-primary">
                {progressPct}% complete
              </p>
            )}
          </div>
          <div className="flex items-center gap-1.5">
            <Button variant="outline" size="sm" onClick={() => router.push(`/artifacts?task=${taskId}`)}>
              <Package className="size-3.5" /> Artifacts
            </Button>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="ghost" size="icon-sm" aria-label="More actions">
                  <ExternalLink className="size-4" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                <DropdownMenuItem className="text-destructive focus:text-destructive" onClick={handleDelete}>
                  <Trash2 className="size-4" /> Delete project
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </motion.div>

        {/* Review history */}
        {resolvedReviews.length > 0 && (
          <div className="mt-6 space-y-2">
            {resolvedReviews.map((r) => (
              <div
                key={`${r.type}-${r.resolvedAt}`}
                className="flex items-center gap-3 rounded-xl border bg-card px-4 py-2.5 text-sm"
              >
                <span
                  className={cn(
                    "flex size-6 shrink-0 items-center justify-center rounded-full",
                    r.decision === "approved" ? "bg-success/12 text-success" : "bg-warning/15 text-warning",
                  )}
                >
                  <Check className="size-3.5" />
                </span>
                <span className="font-medium text-foreground">{r.title}</span>
                {r.decision === "approved" ? (
                  <Badge variant="success">Approved</Badge>
                ) : (
                  <Badge variant="warning">Changes requested</Badge>
                )}
                <span className="ml-auto hidden text-xs text-muted-foreground sm:block">
                  {r.resolvedAt
                    ? new Date(r.resolvedAt).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit",
                      })
                    : ""}
                </span>
              </div>
            ))}
          </div>
        )}

        {/* Active review gate */}
        {awaiting && (
          <div className="mt-6">
            <ReviewCard
              review={awaiting}
              submitting={mutating}
              editableRequirements
              requirements={snapshot.requirements}
              onApprove={(content) => {
                if (awaiting.type === "requirements") {
                  // `content` is only set when the user edited the bullets;
                  // otherwise approve exactly what the backend already holds.
                  const requirements = content
                    ? parseRequirements(content)
                    : snapshot.requirements;
                  if (requirements.length === 0) {
                    toast.error("Add at least one requirement before approving");
                    return;
                  }
                  submitRequirements.mutate(requirements, {
                    onSuccess: () => toast.success("Requirements approved — generating user stories"),
                    onError: () => toast.error("Failed to submit requirements"),
                  });
                } else {
                  submitReview.mutate(
                    { type: awaiting.type, decision: "approved", content },
                    {
                      onSuccess: () => toast.success(`${awaiting.title} approved`),
                      onError: () => toast.error("Failed to submit review"),
                    },
                  );
                }
              }}
              onFeedback={(feedback, content) => {
                if (awaiting.type === "requirements") {
                  // The requirements gate has no `*_feedback` field backend-side
                  // (see backend-mapping.ts) - iterating means resubmitting the
                  // edited bullets, so an edit here must not be discarded either.
                  const requirements = content
                    ? parseRequirements(content)
                    : snapshot.requirements;
                  if (requirements.length === 0) {
                    toast.error("Add at least one requirement before continuing");
                    return;
                  }
                  submitRequirements.mutate(requirements, {
                    onSuccess: () =>
                      toast.success("Feedback noted — revising requirements"),
                  });
                } else {
                  submitReview.mutate(
                    { type: awaiting.type, decision: "feedback", feedback, content },
                    {
                      onSuccess: () =>
                        toast.success("Feedback submitted — workflow resumed"),
                      onError: () => toast.error("Failed to submit feedback"),
                    },
                  );
                }
              }}
            />
          </div>
        )}

        {/* Complete state */}
        {snapshot.status === "complete" && (
          <motion.div
            initial={{ opacity: 0, scale: 0.98 }}
            animate={{ opacity: 1, scale: 1 }}
            className="mt-6 overflow-hidden rounded-2xl border border-success/30 bg-success/5 p-6"
          >
            <div className="flex items-center gap-2">
              <PartyPopper className="size-5 text-success" />
              <h2 className="text-base font-semibold text-foreground">Delivery complete</h2>
            </div>
            <p className="mt-1.5 text-sm text-muted-foreground">
              All {snapshot.artifacts.length} artifacts were generated for{" "}
              <span className="font-medium text-foreground">{snapshot.projectName}</span>.
              Browse and download them from the artifact center.
            </p>
            {snapshot.githubPrUrl ? (
              <p className="mt-3 flex items-center gap-1.5 text-sm">
                <GitPullRequest className="size-4 text-muted-foreground" />
                <a
                  href={snapshot.githubPrUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="font-medium text-primary hover:underline"
                >
                  View the draft pull request <ExternalLink className="inline size-3" />
                </a>
              </p>
            ) : (
              snapshot.deploymentFeedback && (
                <p className="mt-3 text-sm text-muted-foreground">{snapshot.deploymentFeedback}</p>
              )
            )}
            <div className="mt-4 flex items-center gap-2">
              <Button size="sm" onClick={() => router.push(`/artifacts?task=${taskId}`)}>
                Open artifact center <ArrowRight className="size-3.5" />
              </Button>
              {snapshot.githubPrUrl && (
                <Button variant="outline" size="sm" asChild>
                  <a href={snapshot.githubPrUrl} target="_blank" rel="noreferrer">
                    Open PR <ExternalLink className="size-3.5" />
                  </a>
                </Button>
              )}
              <DockerPublishButton taskId={taskId} />
            </div>
          </motion.div>
        )}

        {/* Timeline */}
        <div className="mt-8">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-wider text-muted-foreground">
            Workflow pipeline
          </h2>
          <WorkflowTimeline stages={snapshot.stages} />
        </div>

        {/* Artifacts preview */}
        {snapshot.artifacts.length > 0 && (
          <div className="mt-8">
            <h2 className="mb-4 text-sm font-semibold uppercase tracking-wider text-muted-foreground">
              Generated artifacts
            </h2>
            <div className="grid gap-2 sm:grid-cols-2">
              {snapshot.artifacts.map((a) => (
                <div
                  key={a.id}
                  className="group flex items-center gap-3 rounded-xl border bg-card p-3 transition-colors hover:border-primary/40"
                >
                  <span className="flex size-8 items-center justify-center rounded-lg bg-accent/70 text-muted-foreground">
                    <Download className="size-4" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-foreground">{a.name}</p>
                    <p className="text-xs text-muted-foreground">
                      v{a.version} · {(a.bytes / 1024).toFixed(1)} KB
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => router.push(`/artifacts?task=${taskId}&a=${a.id}`)}
                    className="text-xs font-medium text-primary opacity-0 transition-opacity group-hover:opacity-100"
                  >
                    View
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function WorkflowSkeleton() {
  return (
    <div className="mx-auto max-w-3xl px-8 py-6">
      <Skeleton className="h-7 w-56" />
      <Skeleton className="mt-2 h-4 w-80" />
      <div className="mt-6 space-y-4">
        {[0, 1, 2, 3, 4].map((i) => (
          <Skeleton key={i} className="h-24 w-full" />
        ))}
      </div>
    </div>
  );
}
