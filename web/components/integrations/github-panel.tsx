"use client";

import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { GitBranch, Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { isBackendConnected } from "@/services/api";
import {
  connectGithub,
  getGithubStatus,
  listGithubRepos,
  revokeGithub,
  type GithubRepo,
} from "@/services/github";

/** Real GitHub connect/status/repo-list panel (docs/GITHUB_MCP.md §4,
 * FRONTEND_PLAN.md F3) — replaces the decorative "Connect" row in Settings. */
export function GithubPanel() {
  const queryClient = useQueryClient();

  const { data: status, isLoading } = useQuery({
    queryKey: ["github", "status"],
    queryFn: getGithubStatus,
    enabled: isBackendConnected,
  });

  const { data: repos = [] } = useQuery<GithubRepo[]>({
    queryKey: ["github", "repos"],
    queryFn: listGithubRepos,
    enabled: isBackendConnected && Boolean(status?.connected),
  });

  const revoke = useMutation({
    mutationFn: revokeGithub,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["github"] });
      toast.success("GitHub disconnected");
    },
    onError: () => toast.error("Failed to disconnect GitHub"),
  });

  const subtitle = !isBackendConnected
    ? "Connect a backend (NEXT_PUBLIC_API_URL) to enable"
    : isLoading
      ? "Checking connection…"
      : status?.connected
        ? `Connected as ${status.username ?? "unknown"}`
        : "Sync generated code to repositories";

  return (
    <div className="rounded-xl border bg-card p-4" data-testid="github-panel">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="flex size-9 items-center justify-center rounded-lg bg-accent/70">
            <GitBranch className="size-4 text-muted-foreground" />
          </span>
          <div>
            <p className="text-sm font-medium text-foreground">GitHub</p>
            <p className="text-xs text-muted-foreground">{subtitle}</p>
          </div>
        </div>
        {!isBackendConnected ? (
          <Badge variant="secondary">Mock mode</Badge>
        ) : status?.connected ? (
          <div className="flex items-center gap-2">
            <Badge variant="success">
              <Check className="size-3" /> Connected
            </Badge>
            <Button
              variant="outline"
              size="sm"
              onClick={() => revoke.mutate()}
              disabled={revoke.isPending}
            >
              Disconnect
            </Button>
          </div>
        ) : (
          <Button variant="outline" size="sm" onClick={connectGithub}>
            Connect
          </Button>
        )}
      </div>
      {isBackendConnected && status?.connected && (
        <div className="mt-3 border-t pt-3">
          <p className="text-xs font-medium text-muted-foreground">
            {repos.length} repositor{repos.length === 1 ? "y" : "ies"} available for new projects
          </p>
        </div>
      )}
    </div>
  );
}
