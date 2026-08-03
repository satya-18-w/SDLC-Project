"use client";

import * as React from "react";
import { Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { motion } from "framer-motion";
import { Boxes, Download, Search, Filter } from "lucide-react";
import { api, isBackendConnected } from "@/services/api";
import { AppShell } from "@/components/layout/app-shell";
import { ArtifactCard } from "@/components/artifacts/artifact-card";
import { Markdown } from "@/components/markdown/markdown";
import { CodeBlock } from "@/components/markdown/code-block";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/states/empty-state";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { downloadText, formatRelativeTime } from "@/lib/utils";
import type { Artifact, ArtifactEntry, StageKey } from "@/types/workflow";
import { STAGE_LABEL } from "@/lib/workflow-definition";

const STAGES: Array<StageKey | "all"> = ["all", ...Object.keys(STAGE_LABEL) as StageKey[]];

function ArtifactCenter() {
  const router = useRouter();
  const params = useSearchParams();
  const initialTask = params.get("task");
  const initialArtifact = params.get("a");

  const { data: artifacts = [], isLoading } = useQuery({
    queryKey: ["artifacts"],
    queryFn: () => api.listArtifacts(),
    refetchInterval: 5000,
  });

  const [query, setQuery] = React.useState("");
  const [stageFilter, setStageFilter] = React.useState<StageKey | "all">("all");
  const [selectedId, setSelectedId] = React.useState<string | null>(() => initialArtifact);
  const [selectedTask, setSelectedTask] = React.useState<string | null>(() => initialTask);

  // "Adjust state during render" (react.dev/learn/you-might-not-need-an-effect)
  // instead of an effect: re-sync the selection when the URL's task/artifact
  // params change (e.g. navigating here again via a "View" link while the
  // page is already mounted - the lazy useState above only covers first mount).
  const [prevParams, setPrevParams] = React.useState({ initialTask, initialArtifact });
  if (prevParams.initialTask !== initialTask || prevParams.initialArtifact !== initialArtifact) {
    setPrevParams({ initialTask, initialArtifact });
    if (initialTask && initialArtifact) {
      setSelectedId(initialArtifact);
      setSelectedTask(initialTask);
    }
  }

  // Same pattern for defaulting to the first artifact once the list loads,
  // guarded so it only ever applies once (not on every render thereafter).
  const [defaultApplied, setDefaultApplied] = React.useState(false);
  if (!defaultApplied && !selectedId && artifacts.length > 0) {
    setDefaultApplied(true);
    setSelectedId(artifacts[0].id);
    setSelectedTask(artifacts[0].taskId);
  }

  const filtered = artifacts.filter((a) => {
    const matchesQuery =
      !query || a.name.toLowerCase().includes(query.toLowerCase()) || a.projectName.toLowerCase().includes(query.toLowerCase());
    const matchesStage = stageFilter === "all" || a.stage === stageFilter;
    return matchesQuery && matchesStage;
  });

  const selected = artifacts.find((a) => a.id === selectedId && a.taskId === selectedTask) ?? null;

  const download = (a: Artifact) => {
    const entry = a as ArtifactEntry;
    const backendUrl = isBackendConnected ? api.artifactDownloadUrl(entry.taskId, entry.key) : null;
    if (backendUrl) {
      const link = document.createElement("a");
      link.href = backendUrl;
      link.download = a.filename;
      link.click();
    } else {
      downloadText(a.filename, a.content, a.type === "code" ? "text/plain" : "text/markdown");
    }
    toast.success(`${a.name} downloaded`);
  };

  return (
    <AppShell>
      <div className="flex h-full min-h-0 flex-col">
        {/* Header + filters */}
        <div className="shrink-0 border-b bg-card/40 px-5 py-4">
          <div className="flex flex-wrap items-center gap-3">
            <div>
              <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight text-foreground">
                <Boxes className="size-5 text-primary" /> Artifact center
              </h1>
              <p className="mt-0.5 text-sm text-muted-foreground">
                Every deliverable generated across your projects.
              </p>
            </div>
            <div className="ml-auto flex items-center gap-2">
              <div className="relative">
                <Search className="absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-muted-foreground" />
                <Input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search artifacts…"
                  className="h-8 w-48 pl-8 sm:w-56"
                />
              </div>
              <Select value={stageFilter} onValueChange={(v) => setStageFilter(v as StageKey | "all")}>
                <SelectTrigger className="h-8 w-40">
                  <Filter className="size-3.5" />
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {STAGES.map((s) => (
                    <SelectItem key={s} value={s}>
                      {s === "all" ? "All stages" : STAGE_LABEL[s]}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>
        </div>

        {/* Body */}
        <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
          {/* List */}
          <div className="flex w-full shrink-0 flex-col border-b lg:w-[360px] lg:border-b-0 lg:border-r">
            <div className="overflow-y-auto p-3">
              {isLoading ? (
                <div className="space-y-2">
                  {[0, 1, 2, 3].map((i) => (
                    <Skeleton key={i} className="h-16 w-full rounded-xl" />
                  ))}
                </div>
              ) : filtered.length === 0 ? (
                <EmptyState
                  icon={Boxes}
                  title="No artifacts yet"
                  description="Run a project pipeline and the generated requirements, design, code, reviews and reports will appear here."
                  actionLabel="Start a project"
                  onAction={() => router.push("/new")}
                />
              ) : (
                <div className="space-y-2">
                  {filtered.map((a) => (
                    <ArtifactCard
                      key={`${a.taskId}:${a.id}`}
                      artifact={a}
                      active={selected?.id === a.id && selected?.taskId === a.taskId}
                      onClick={() => {
                        setSelectedId(a.id);
                        setSelectedTask(a.taskId);
                        router.replace(`/artifacts?task=${a.taskId}&a=${a.id}`, { scroll: false });
                      }}
                      onDownload={download}
                    />
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Viewer */}
          <div className="min-h-0 flex-1 overflow-y-auto">
            {selected ? (
              <motion.div
                key={`${selected.taskId}:${selected.id}`}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className="mx-auto max-w-3xl px-5 py-6"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-lg font-semibold tracking-tight text-foreground">{selected.name}</h2>
                      <Badge variant="secondary">v{selected.version}</Badge>
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {selected.projectName} · updated {formatRelativeTime(selected.updatedAt)} · {selected.filename}
                    </p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Button variant="outline" size="sm" onClick={() => router.push(`/project/${selected.taskId}`)}>
                      Open workflow
                    </Button>
                    <Button size="sm" onClick={() => download(selected)}>
                      <Download className="size-3.5" /> Download
                    </Button>
                  </div>
                </div>

                <div className="mt-5">
                  {isBackendConnected && !selected.content ? (
                    <div className="flex flex-col items-center gap-3 rounded-xl border bg-card p-10 text-center">
                      <p className="text-sm text-muted-foreground">
                        Inline preview isn&apos;t available for backend-hosted artifacts yet.
                      </p>
                      <Button size="sm" onClick={() => download(selected)}>
                        <Download className="size-3.5" /> Download to view
                      </Button>
                    </div>
                  ) : selected.type === "code" ? (
                    <CodeBlock code={selected.content} language={selected.language} filename={selected.filename} />
                  ) : (
                    <div className="rounded-xl border bg-card p-5">
                      <Markdown content={selected.content} />
                    </div>
                  )}
                </div>
              </motion.div>
            ) : (
              <div className="flex h-full items-center justify-center p-8 text-sm text-muted-foreground">
                Select an artifact to preview it.
              </div>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}

export default function ArtifactsPage() {
  return (
    <Suspense fallback={<AppShell><div /></AppShell>}>
      <ArtifactCenter />
    </Suspense>
  );
}
