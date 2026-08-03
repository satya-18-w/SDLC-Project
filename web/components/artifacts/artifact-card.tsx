"use client";

import * as React from "react";
import { motion } from "framer-motion";
import { Download, FileCode2, FileText, FileCheck2, History } from "lucide-react";
import type { Artifact } from "@/types/workflow";
import { cn, downloadText, formatBytes } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export function ArtifactCard({
  artifact,
  active,
  onClick,
  onDownload,
}: {
  artifact: Artifact;
  active?: boolean;
  onClick?: () => void;
  onDownload?: (a: Artifact) => void;
}) {
  const Icon = artifact.type === "code" ? FileCode2 : artifact.type === "report" ? FileCheck2 : FileText;
  const stageLabel = artifact.stage.replace(/_/g, " ");

  return (
    <motion.button
      layout
      onClick={onClick}
      className={cn(
        "group flex w-full items-center gap-3 rounded-xl border bg-card p-3.5 text-left transition-all",
        active
          ? "border-primary/50 shadow-sm"
          : "hover:border-primary/30 hover:shadow-sm",
      )}
    >
      <span
        className={cn(
          "flex size-10 shrink-0 items-center justify-center rounded-lg",
          artifact.type === "code"
            ? "bg-info/12 text-info"
            : "bg-primary/10 text-primary",
        )}
      >
        <Icon className="size-5" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-2">
          <span className="truncate text-sm font-medium text-foreground">{artifact.name}</span>
          <Badge variant="secondary" className="hidden sm:inline-flex">
            v{artifact.version}
          </Badge>
        </span>
        <span className="mt-0.5 flex items-center gap-2 text-xs capitalize text-muted-foreground">
          <span>{stageLabel}</span>
          <span aria-hidden>·</span>
          <span>{formatBytes(artifact.bytes)}</span>
          <span aria-hidden>·</span>
          <span>{artifact.filename}</span>
        </span>
      </span>
      <span
        role="button"
        tabIndex={-1}
        onClick={(e) => {
          e.stopPropagation();
          onDownload?.(artifact);
        }}
        className="flex size-8 shrink-0 items-center justify-center rounded-lg text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100 hover:bg-accent hover:text-foreground"
        aria-label={`Download ${artifact.name}`}
      >
        <Download className="size-4" />
      </span>
    </motion.button>
  );
}

export function ArtifactVersionHistory({ artifact }: { artifact: Artifact }) {
  return (
    <div className="rounded-xl border bg-card p-4">
      <div className="flex items-center gap-2">
        <History className="size-4 text-muted-foreground" />
        <h4 className="text-sm font-medium text-foreground">Version history</h4>
      </div>
      <div className="mt-3 space-y-2">
        {[artifact.version, artifact.version - 1].filter((v) => v >= 1).map((v) => (
          <div
            key={v}
            className="flex items-center justify-between rounded-lg bg-muted/50 px-3 py-2 text-sm"
          >
            <span className="font-medium text-foreground">Version {v}</span>
            <Button
              variant="ghost"
              size="sm"
              onClick={() =>
                downloadText(
                  v === artifact.version ? artifact.filename : `v${v}-${artifact.filename}`,
                  artifact.content,
                )
              }
            >
              <Download className="size-3.5" /> Download
            </Button>
          </div>
        ))}
      </div>
    </div>
  );
}
