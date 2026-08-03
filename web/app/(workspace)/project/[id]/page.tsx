"use client";

import { Suspense } from "react";
import { useParams } from "next/navigation";
import { AppShell } from "@/components/layout/app-shell";
import { WorkflowView } from "@/components/workflow/workflow-view";
import { ProjectContextPanel } from "@/components/workflow/project-context-panel";
import { useWorkflow } from "@/hooks/use-workflow";

function ProjectPageContent({ taskId }: { taskId: string }) {
  const { snapshot } = useWorkflow(taskId);
  return (
    <AppShell rightPanel={snapshot ? <ProjectContextPanel snapshot={snapshot} /> : undefined}>
      <WorkflowView taskId={taskId} />
    </AppShell>
  );
}

export default function ProjectPage() {
  const params = useParams<{ id: string }>();
  return (
    <Suspense fallback={<AppShell><WorkflowView taskId={params.id} /></AppShell>}>
      <ProjectPageContent taskId={params.id} />
    </Suspense>
  );
}
