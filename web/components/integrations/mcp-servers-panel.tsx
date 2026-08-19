"use client";

import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Plug2, Plus, CheckCircle2, Trash2 } from "lucide-react";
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
  createMcpConnection,
  deleteMcpConnection,
  getMcpCatalog,
  listMcpConnections,
  testMcpConnection,
  type McpCatalogEntry,
} from "@/services/mcp";

/** Generic MCP connector panel (docs/BLUEPRINT_V3.md §7.2) — replaces the
 * "Planned" badge in Settings > Integrations. Lets a user connect any
 * `user_configurable` server from the registry (Slack, Postgres,
 * Filesystem) with static credentials, then verify the connection with a
 * real (safe, read-only) tool call before trusting it. */
export function McpServersPanel() {
  const queryClient = useQueryClient();
  const [dialogOpen, setDialogOpen] = React.useState(false);

  const { data: catalog = [] } = useQuery({
    queryKey: ["mcp", "catalog"],
    queryFn: getMcpCatalog,
    enabled: isBackendConnected,
  });

  const { data: connections = [], isLoading } = useQuery({
    queryKey: ["mcp", "connections"],
    queryFn: listMcpConnections,
    enabled: isBackendConnected,
  });

  const remove = useMutation({
    mutationFn: deleteMcpConnection,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["mcp", "connections"] });
      toast.success("Connection removed");
    },
    onError: (e: Error) => toast.error(e.message),
  });

  const test = useMutation({
    mutationFn: testMcpConnection,
    onSuccess: (result, id) => {
      const conn = connections.find((c) => c.id === id);
      if (result.ok) toast.success(`${conn?.name ?? "Connection"} works`);
      else toast.error(`${conn?.name ?? "Connection"} failed: ${result.error ?? "unknown error"}`);
    },
    onError: (e: Error) => toast.error(e.message),
  });

  const subtitle = !isBackendConnected
    ? "Connect a backend (NEXT_PUBLIC_API_URL) to enable"
    : isLoading
      ? "Loading…"
      : "Slack, Postgres and Filesystem tool servers";

  const catalogByType = React.useMemo(
    () => Object.fromEntries(catalog.map((c) => [c.server_type, c])),
    [catalog],
  );

  return (
    <div className="rounded-xl border bg-card p-4" data-testid="mcp-servers-panel">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="flex size-9 items-center justify-center rounded-lg bg-accent/70">
            <Plug2 className="size-4 text-muted-foreground" />
          </span>
          <div>
            <p className="text-sm font-medium text-foreground">MCP Servers</p>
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
            <div key={c.id} className="flex items-center justify-between rounded-lg bg-accent/40 px-3 py-2">
              <div className="flex items-center gap-2">
                <Badge variant="outline">{catalogByType[c.server_type]?.display_name ?? c.server_type}</Badge>
                <span className="text-sm text-foreground">{c.name}</span>
              </div>
              <div className="flex items-center gap-1">
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Test ${c.name}`}
                  onClick={() => test.mutate(c.id)}
                  disabled={test.isPending}
                >
                  <CheckCircle2 className="size-4" />
                </Button>
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Remove ${c.name}`}
                  onClick={() => remove.mutate(c.id)}
                  disabled={remove.isPending}
                >
                  <Trash2 className="size-4" />
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}

      <ConnectDialog open={dialogOpen} onOpenChange={setDialogOpen} catalog={catalog} />
    </div>
  );
}

function ConnectDialog({
  open,
  onOpenChange,
  catalog,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  catalog: McpCatalogEntry[];
}) {
  const queryClient = useQueryClient();
  const [serverType, setServerType] = React.useState<string>("");
  const [name, setName] = React.useState("");
  const [fields, setFields] = React.useState<Record<string, string>>({});

  const entry = catalog.find((c) => c.server_type === serverType);

  const create = useMutation({
    mutationFn: createMcpConnection,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["mcp", "connections"] });
      toast.success("Server connected");
      onOpenChange(false);
      setServerType("");
      setName("");
      setFields({});
    },
    onError: (e: Error) => toast.error(e.message),
  });

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!entry) return;
    create.mutate({ server_type: entry.server_type, name, credentials: fields });
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Connect an MCP server</DialogTitle>
          <DialogDescription>
            Credentials are encrypted at rest and only decrypted for the tool calls you trigger.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-1.5">
            <Label>Server</Label>
            <Select
              value={serverType}
              onValueChange={(v) => {
                setServerType(v);
                setFields({});
              }}
            >
              <SelectTrigger>
                <SelectValue placeholder="Choose a server type" />
              </SelectTrigger>
              <SelectContent>
                {catalog.map((c) => (
                  <SelectItem key={c.server_type} value={c.server_type}>
                    {c.display_name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {entry && <p className="text-xs text-muted-foreground">{entry.description}</p>}
          </div>

          {entry && (
            <>
              <div className="space-y-1.5">
                <Label htmlFor="mcp-conn-name">Connection name</Label>
                <Input
                  id="mcp-conn-name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder={`e.g. "${entry.display_name} — production"`}
                  required
                />
              </div>
              {entry.credential_fields.map((f) => (
                <div key={f.key} className="space-y-1.5">
                  <Label htmlFor={`mcp-field-${f.key}`}>{f.label}</Label>
                  <Input
                    id={`mcp-field-${f.key}`}
                    type={f.secret ? "password" : "text"}
                    value={fields[f.key] ?? ""}
                    onChange={(e) => setFields((prev) => ({ ...prev, [f.key]: e.target.value }))}
                    required
                  />
                </div>
              ))}
            </>
          )}

          <DialogFooter>
            <Button type="submit" disabled={!entry || create.isPending}>
              {create.isPending ? "Connecting…" : "Connect"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
