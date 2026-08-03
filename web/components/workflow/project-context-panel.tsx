"use client";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { AgentActivityFeed } from "@/components/workflow/agent-activity";
import { WorkflowProgress } from "@/components/workflow/workflow-progress";
import type { WorkflowSnapshot } from "@/types/workflow";

export function ProjectContextPanel({ snapshot }: { snapshot: WorkflowSnapshot }) {
  return (
    <div className="flex h-full flex-col bg-card/40">
      <Tabs defaultValue="activity" className="flex h-full flex-col">
        <div className="border-b px-3 pt-2">
          <TabsList className="grid w-full grid-cols-2">
            <TabsTrigger value="activity">Activity</TabsTrigger>
            <TabsTrigger value="pipeline">Pipeline</TabsTrigger>
          </TabsList>
        </div>
        <TabsContent value="activity" className="mt-0 min-h-0 flex-1">
          <AgentActivityFeed activity={snapshot.activity} className="h-full" />
        </TabsContent>
        <TabsContent value="pipeline" className="mt-0 min-h-0 flex-1">
          <WorkflowProgress snapshot={snapshot} className="h-full" />
        </TabsContent>
      </Tabs>
    </div>
  );
}
