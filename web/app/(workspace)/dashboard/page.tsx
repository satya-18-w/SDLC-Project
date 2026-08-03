"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Plus, FolderKanban, Clock3, CheckCircle2, Activity } from "lucide-react";
import { api } from "@/services/api";
import { AppShell } from "@/components/layout/app-shell";
import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/states/empty-state";
import { formatRelativeTime } from "@/lib/utils";
import type { WorkflowStatus } from "@/types/workflow";

const SUGGESTED = [
  "I want to build an Inventory Management System. Multi-warehouse support, low-stock alerts, and a full audit trail.",
  "I want to build a SaaS billing platform. Subscription tiers, usage metering, and automated invoicing.",
];

function StatCard({
  label,
  value,
  icon: Icon,
  hint,
}: {
  label: string;
  value: string | number;
  icon: React.ComponentType<{ className?: string }>;
  hint: string;
}) {
  return (
    <Card>
      <CardContent className="flex items-center gap-3 p-4">
        <span className="flex size-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <Icon className="size-4" />
        </span>
        <div className="min-w-0">
          <p className="text-lg font-semibold leading-none tracking-tight text-foreground">{value}</p>
          <p className="mt-1 text-xs text-muted-foreground">{label}</p>
          <p className="text-[11px] text-muted-foreground/60">{hint}</p>
        </div>
      </CardContent>
    </Card>
  );
}

export default function DashboardPage() {
  const router = useRouter();
  const { data: projects = [], isLoading } = useQuery({
    queryKey: ["projects"],
    queryFn: () => api.listProjects(),
    refetchInterval: 6000,
  });

  const stats = {
    total: projects.length,
    running: projects.filter((p) => p.status === "running" || p.status === "awaiting_review").length,
    complete: projects.filter((p) => p.status === "complete").length,
  };

  const startSuggest = (s: string) => {
    router.push(`/new?d=${encodeURIComponent(s)}`);
  };

  return (
    <AppShell>
      <div className="h-full overflow-y-auto">
        <div className="mx-auto max-w-5xl px-5 py-8 lg:px-8">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-2xl font-semibold tracking-tight text-foreground">Projects</h1>
              <p className="mt-1 text-sm text-muted-foreground">
                Your AI engineering workspace — every pipeline, artifact, and decision in one place.
              </p>
            </div>
            <Button onClick={() => router.push("/new")}>
              <Plus className="size-4" /> New project
            </Button>
          </div>

          {/* Stats */}
          <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-3">
            <StatCard label="Total projects" value={stats.total} icon={FolderKanban} hint="Across all sessions" />
            <StatCard label="In progress" value={stats.running} icon={Activity} hint="Agents currently working" />
            <StatCard label="Delivered" value={stats.complete} icon={CheckCircle2} hint="Workflows completed" />
          </div>

          {/* Projects */}
          <div className="mt-8">
            <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-muted-foreground">
              Recent projects
            </h2>
            {isLoading ? (
              <div className="grid gap-3 sm:grid-cols-2">
                {[0, 1, 2, 3].map((i) => (
                  <Skeleton key={i} className="h-32 w-full rounded-xl" />
                ))}
              </div>
            ) : projects.length === 0 ? (
              <Card>
                <EmptyState
                  icon={FolderKanban}
                  title="No projects yet"
                  description="Describe your first software project and the agents will take it from idea to deployment."
                  actionLabel="Start planning"
                  onAction={() => router.push("/new")}
                  suggestions={SUGGESTED}
                  onSuggest={startSuggest}
                />
              </Card>
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                {projects.map((p, i) => (
                  <motion.div
                    key={p.id}
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: i * 0.05 }}
                  >
                    <Link
                      href={`/project/${p.id}`}
                      className="group flex h-full flex-col rounded-xl border bg-card p-4 transition-all hover:border-primary/40 hover:shadow-sm"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <h3 className="line-clamp-2 font-medium text-foreground group-hover:text-primary">
                          {p.name}
                        </h3>
                        <StatusBadge status={p.status as WorkflowStatus} showSpinner />
                      </div>
                      <p className="mt-2 line-clamp-2 flex-1 text-[13px] text-muted-foreground">
                        {p.description}
                      </p>
                      <div className="mt-3 flex items-center gap-2 text-xs text-muted-foreground">
                        <Clock3 className="size-3.5" />
                        Updated {formatRelativeTime(p.updatedAt)}
                        <span aria-hidden>·</span>
                        <span>{p.artifactCount} artifacts</span>
                      </div>
                    </Link>
                  </motion.div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
