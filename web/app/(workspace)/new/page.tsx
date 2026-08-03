"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { motion } from "framer-motion";
import { AppShell } from "@/components/layout/app-shell";
import { PromptComposer } from "@/components/prompt-composer";
import { useWorkflow } from "@/hooks/use-workflow";

export default function NewProjectPage() {
  const router = useRouter();
  const { start } = useWorkflow(null);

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
          <PromptComposer onSubmit={handleStart} loading={start.isPending} />
        </div>
      </div>
    </AppShell>
  );
}
