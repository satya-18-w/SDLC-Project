"use client";

import * as React from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Container } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { isBackendConnected } from "@/services/api";
import { getDockerStatus, publishToDocker, type DockerRegistry } from "@/services/docker";

const REGISTRY_LABEL: Record<DockerRegistry, string> = {
  dockerhub: "Docker Hub",
  ghcr: "GHCR",
};

/** "Publish to Docker" action for a completed run (docs/BLUEPRINT_V3.md
 * §7.3) — builds and pushes the generated code as a real container image to
 * whichever registry the user connected in Settings > Integrations. */
export function DockerPublishButton({ taskId }: { taskId: string }) {
  const { data: connections = [] } = useQuery({
    queryKey: ["docker", "status"],
    queryFn: getDockerStatus,
    enabled: isBackendConnected,
  });

  const publish = useMutation({
    mutationFn: (registry: DockerRegistry) => publishToDocker(taskId, registry),
    onSuccess: (result) => {
      if (result.ok) {
        toast.success(`Published ${result.image}`, {
          description:
            result.smoke_test_passed === false
              ? "Smoke test: container didn't stay running — check the image before deploying it."
              : undefined,
        });
      } else {
        toast.error(`Docker publish failed: ${result.error ?? "unknown error"}`);
      }
    },
    onError: (e: Error) => toast.error(e.message),
  });

  if (!isBackendConnected || connections.length === 0) return null;

  if (connections.length === 1) {
    const registry = connections[0].registry;
    return (
      <Button
        variant="outline"
        size="sm"
        onClick={() => publish.mutate(registry)}
        disabled={publish.isPending}
      >
        <Container className="size-3.5" />
        {publish.isPending ? "Publishing…" : `Publish to ${REGISTRY_LABEL[registry]}`}
      </Button>
    );
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="outline" size="sm" disabled={publish.isPending}>
          <Container className="size-3.5" />
          {publish.isPending ? "Publishing…" : "Publish to Docker"}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start">
        {connections.map((c) => (
          <DropdownMenuItem key={c.registry} onClick={() => publish.mutate(c.registry)}>
            {REGISTRY_LABEL[c.registry]} ({c.username})
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
