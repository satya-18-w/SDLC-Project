"use client";

import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Container, Plus, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { isBackendConnected } from "@/services/api";
import {
  connectDockerRegistry,
  disconnectDockerRegistry,
  getDockerStatus,
  type DockerRegistry,
} from "@/services/docker";

const REGISTRY_LABEL: Record<DockerRegistry, string> = {
  dockerhub: "Docker Hub",
  ghcr: "GitHub Container Registry",
};

/** Docker registry connect/status panel (docs/BLUEPRINT_V3.md §7.3) —
 * replaces the decorative "Connect" row in Settings. Publishing a specific
 * run's generated code happens from that run's completion card
 * (`DockerPublishButton`), once a registry is connected here. */
export function DockerPanel() {
  const queryClient = useQueryClient();
  const [dialogOpen, setDialogOpen] = React.useState(false);

  const { data: connections = [], isLoading } = useQuery({
    queryKey: ["docker", "status"],
    queryFn: getDockerStatus,
    enabled: isBackendConnected,
  });

  const disconnect = useMutation({
    mutationFn: disconnectDockerRegistry,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["docker", "status"] });
      toast.success("Registry disconnected");
    },
    onError: (e: Error) => toast.error(e.message),
  });

  const subtitle = !isBackendConnected
    ? "Connect a backend (NEXT_PUBLIC_API_URL) to enable"
    : isLoading
      ? "Loading…"
      : "Build and push generated projects as container images";

  return (
    <div className="rounded-xl border bg-card p-4" data-testid="docker-panel">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="flex size-9 items-center justify-center rounded-lg bg-accent/70">
            <Container className="size-4 text-muted-foreground" />
          </span>
          <div>
            <p className="text-sm font-medium text-foreground">Docker</p>
            <p className="text-xs text-muted-foreground">{subtitle}</p>
          </div>
        </div>
        {!isBackendConnected ? (
          <Badge variant="secondary">Mock mode</Badge>
        ) : (
          <Button variant="outline" size="sm" onClick={() => setDialogOpen(true)}>
            <Plus className="size-3.5" /> Connect
          </Button>
        )}
      </div>

      {isBackendConnected && connections.length > 0 && (
        <div className="mt-3 space-y-2 border-t pt-3">
          {connections.map((c) => (
            <div
              key={c.registry}
              className="flex items-center justify-between rounded-lg bg-accent/40 px-3 py-2"
            >
              <div className="flex items-center gap-2">
                <Badge variant="outline">{REGISTRY_LABEL[c.registry]}</Badge>
                <span className="text-sm text-foreground">{c.username}</span>
              </div>
              <Button
                variant="ghost"
                size="icon-sm"
                aria-label={`Disconnect ${REGISTRY_LABEL[c.registry]}`}
                onClick={() => disconnect.mutate(c.registry)}
                disabled={disconnect.isPending}
              >
                <Trash2 className="size-4" />
              </Button>
            </div>
          ))}
        </div>
      )}

      <ConnectDialog open={dialogOpen} onOpenChange={setDialogOpen} />
    </div>
  );
}

function ConnectDialog({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const queryClient = useQueryClient();
  const [registry, setRegistry] = React.useState<DockerRegistry | "">("");
  const [username, setUsername] = React.useState("");
  const [token, setToken] = React.useState("");

  const create = useMutation({
    mutationFn: connectDockerRegistry,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["docker", "status"] });
      toast.success("Registry connected");
      onOpenChange(false);
      setRegistry("");
      setUsername("");
      setToken("");
    },
    onError: (e: Error) => toast.error(e.message),
  });

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!registry) return;
    create.mutate({ registry, username, token });
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Connect a Docker registry</DialogTitle>
          <DialogDescription>
            Credentials are encrypted at rest and only decrypted when you publish an image.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-1.5">
            <Label>Registry</Label>
            <Select value={registry} onValueChange={(v) => setRegistry(v as DockerRegistry)}>
              <SelectTrigger>
                <SelectValue placeholder="Choose a registry" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="dockerhub">Docker Hub</SelectItem>
                <SelectItem value="ghcr">GitHub Container Registry (GHCR)</SelectItem>
              </SelectContent>
            </Select>
          </div>

          {registry && (
            <>
              <div className="space-y-1.5">
                <Label htmlFor="docker-username">Username</Label>
                <Input
                  id="docker-username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="docker-token">
                  {registry === "ghcr" ? "Personal access token (write:packages)" : "Access token"}
                </Label>
                <Input
                  id="docker-token"
                  type="password"
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  required
                />
              </div>
            </>
          )}

          <DialogFooter>
            <Button type="submit" disabled={!registry || create.isPending}>
              {create.isPending ? "Connecting…" : "Connect"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
