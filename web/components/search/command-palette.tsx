"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { Command } from "cmdk";
import { Search, FileText, History, Plus, Settings, BookOpen } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/services/api";
import { useCommand } from "@/lib/command-context";
import { useHotkeys } from "@/hooks/use-hotkeys";
import { cn } from "@/lib/utils";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";

export function CommandPalette() {
  const router = useRouter();
  const { open, setOpen } = useCommand();
  const [query, setQuery] = React.useState("");

  const { data: projects = [] } = useQuery({
    queryKey: ["projects"],
    queryFn: () => api.listProjects(),
  });

  const { data: sessions = [] } = useQuery({
    queryKey: ["sessions"],
    queryFn: () => api.listSessions(),
  });

  useHotkeys([{ key: "k", ctrl: true }], () => setOpen(true), [setOpen]);

  const go = (href: string) => {
    setOpen(false);
    setQuery("");
    router.push(href);
  };

  const commands = [
    { id: "new", label: "New project", description: "Describe your next software project", icon: Plus, action: () => go("/new") },
    { id: "history", label: "Recent sessions", description: "Browse past workflow runs", icon: History, action: () => go("/sessions") },
    { id: "artifacts", label: "Artifact center", description: "Browse generated deliverables", icon: FileText, action: () => go("/artifacts") },
    { id: "settings", label: "Settings", description: "Appearance, profile, integrations", icon: Settings, action: () => go("/settings") },
    { id: "docs", label: "Documentation", description: "Learn about the platform", icon: BookOpen, action: () => go("/docs") },
  ];

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogContent
        className="top-[16%] w-[calc(100%-2rem)] max-w-xl translate-y-0 gap-0 overflow-hidden p-0 sm:top-[18%]"
      >
        <DialogTitle className="sr-only">Command palette</DialogTitle>
        <Command className="rounded-xl bg-card text-card-foreground" shouldFilter={false}>
          <div className="flex items-center gap-2 border-b px-4">
            <Search className="size-4 text-muted-foreground" />
            <Command.Input
              value={query}
              onValueChange={setQuery}
              placeholder="Search projects, sessions, commands…"
              className="h-12 flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground/70"
            />
          </div>
          <Command.List className="max-h-[340px] overflow-y-auto p-2">
            {query.length > 0 && projects.length === 0 && sessions.length === 0 && (
              <Command.Empty className="py-8 text-center text-sm text-muted-foreground">
                No results for “{query}”
              </Command.Empty>
            )}
            <Command.Group heading="Commands" className="[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-xs [&_[cmdk-group-heading]]:text-muted-foreground">
              {commands.map((c) => (
                <Command.Item
                  key={c.id}
                  onSelect={() => c.action()}
                  className={cn(
                    "flex cursor-pointer items-center gap-3 rounded-lg px-2 py-2 text-sm aria-selected:bg-accent",
                  )}
                >
                  <c.icon className="size-4 text-muted-foreground" />
                  <div className="flex flex-col">
                    <span>{c.label}</span>
                    <span className="text-xs text-muted-foreground">{c.description}</span>
                  </div>
                </Command.Item>
              ))}
            </Command.Group>
            {projects.length > 0 && (
              <Command.Group heading="Projects" className="[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-xs [&_[cmdk-group-heading]]:text-muted-foreground">
                {projects
                  .filter((p) => p.name.toLowerCase().includes(query.toLowerCase()))
                  .slice(0, 5)
                  .map((p) => (
                    <Command.Item
                      key={p.id}
                      onSelect={() => go(`/project/${p.id}`)}
                      className="flex cursor-pointer items-center gap-3 rounded-lg px-2 py-2 text-sm aria-selected:bg-accent"
                    >
                      <FileText className="size-4 text-muted-foreground" />
                      <span>{p.name}</span>
                    </Command.Item>
                  ))}
              </Command.Group>
            )}
            {sessions.length > 0 && (
              <Command.Group heading="Sessions" className="[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-xs [&_[cmdk-group-heading]]:text-muted-foreground">
                {sessions
                  .filter((s) => s.projectName.toLowerCase().includes(query.toLowerCase()))
                  .slice(0, 5)
                  .map((s) => (
                    <Command.Item
                      key={s.id}
                      onSelect={() => go(`/project/${s.taskId}`)}
                      className="flex cursor-pointer items-center gap-3 rounded-lg px-2 py-2 text-sm aria-selected:bg-accent"
                    >
                      <History className="size-4 text-muted-foreground" />
                      <span>{s.projectName}</span>
                    </Command.Item>
                  ))}
              </Command.Group>
            )}
          </Command.List>
        </Command>
      </DialogContent>
    </Dialog>
  );
}
