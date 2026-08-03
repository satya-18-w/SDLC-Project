"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { History, ChevronRight } from "lucide-react";
import { api } from "@/services/api";
import { AppShell } from "@/components/layout/app-shell";
import { StatusBadge } from "@/components/status-badge";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/states/empty-state";
import { Badge } from "@/components/ui/badge";
import { formatRelativeTime } from "@/lib/utils";
import { STAGE_LABEL } from "@/lib/workflow-definition";

export default function SessionsPage() {
  const router = useRouter();
  const { data: sessions = [], isLoading } = useQuery({
    queryKey: ["sessions"],
    queryFn: () => api.listSessions(),
    refetchInterval: 6000,
  });

  return (
    <AppShell>
      <div className="h-full overflow-y-auto">
        <div className="mx-auto max-w-4xl px-5 py-8 lg:px-8">
          <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight text-foreground">
            <History className="size-6 text-primary" /> History
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Every workflow session, in the order they were last updated.
          </p>

          <div className="mt-6 space-y-2">
            {isLoading ? (
              [0, 1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-16 w-full rounded-xl" />)
            ) : sessions.length === 0 ? (
              <Card>
                <EmptyState
                  icon={History}
                  title="No sessions yet"
                  description="Start your first project and its entire pipeline will appear here for quick access."
                  actionLabel="Start planning"
                  onAction={() => router.push("/new")}
                />
              </Card>
            ) : (
              sessions.map((s, i) => (
                <button
                  key={s.id}
                  onClick={() => router.push(`/project/${s.taskId}`)}
                  className="group flex w-full items-center gap-3 rounded-xl border bg-card p-4 text-left transition-all hover:border-primary/40 hover:shadow-sm"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="truncate font-medium text-foreground group-hover:text-primary">
                        {s.projectName}
                      </span>
                      <StatusBadge status={s.status} showSpinner />
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                      {s.stage && <Badge variant="secondary">{STAGE_LABEL[s.stage]}</Badge>}
                      <span>Updated {formatRelativeTime(s.updatedAt)}</span>
                      <span aria-hidden>·</span>
                      <span className="font-mono text-[11px]">{s.taskId}</span>
                    </div>
                  </div>
                  <ChevronRight className="size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5" />
                </button>
              ))
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
