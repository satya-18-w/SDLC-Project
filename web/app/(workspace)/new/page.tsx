"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { motion } from "framer-motion";
import { GitBranch } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import { PromptComposer } from "@/components/prompt-composer";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useWorkflow } from "@/hooks/use-workflow";
import { isBackendConnected } from "@/services/api";
import { getGithubStatus, listGithubRepos, type GithubRepo } from "@/services/github";

export default function NewProjectPage() {
  const router = useRouter();
  const { start } = useWorkflow(null);
  const [githubRepo, setGithubRepo] = React.useState<string | undefined>(undefined);

  const { data: status } = useQuery({
    queryKey: ["github", "status"],
    queryFn: getGithubStatus,
    enabled: isBackendConnected,
  });
  const { data: repos = [] } = useQuery<GithubRepo[]>({
    queryKey: ["github", "repos"],
    queryFn: listGithubRepos,
    enabled: isBackendConnected && Boolean(status?.connected),
  });

  const handleStart = async (description: string) => {
    const name = description
      .replace(/^I want to build (a |an )?/i, "")
      .replace(/[.!?]+$/, "")
      .split(/[.,;]/)[0]
      .trim()
      .slice(0, 60) || "Untitled Project";

    try {
      const snap = await start.mutateAsync({
        projectName: name,
        description,
        githubRepo,
      });
      toast.success("Planning started — 8 agents engaged");
      router.push(`/project/${snap.taskId}`);
    } catch {
      toast.error("Failed to start the workflow");
    }
  };

  return (
    <AppShell>
      <div className="flex h-full flex-col items-center overflow-y-auto">
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="pt-16 text-center sm:pt-24"
        >
          <h1 className="text-balance text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
            Describe your software project
          </h1>
          <p className="mx-auto mt-3 max-w-lg text-pretty text-sm leading-relaxed text-muted-foreground">
            An autonomous team of agents will gather requirements, design the
            architecture, write production code, review for security, test, and
            deploy — pausing for your approval at every meaningful decision.
          </p>
        </motion.div>

        <div className="mt-10 w-full max-w-3xl px-5 pb-16">
          {isBackendConnected && status?.connected && repos.length > 0 && (
            <div className="mb-4 flex items-center gap-2.5 rounded-xl border bg-card px-4 py-3">
              <GitBranch className="size-4 shrink-0 text-muted-foreground" />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium text-foreground">Publish to GitHub</p>
                <p className="text-xs text-muted-foreground">
                  Optional — the generated code is opened as a draft PR on completion.
                </p>
              </div>
              <Select
                value={githubRepo ?? "__none__"}
                onValueChange={(v) => setGithubRepo(v === "__none__" ? undefined : v)}
              >
                <SelectTrigger className="h-8 w-52">
                  <SelectValue placeholder="No repository" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="__none__">No repository</SelectItem>
                  {repos.map((r) => (
                    <SelectItem key={r.full_name} value={r.full_name}>
                      {r.full_name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          )}
          <PromptComposer onSubmit={handleStart} loading={start.isPending} />
        </div>
      </div>
    </AppShell>
  );
}
