"use client";

import * as React from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { motion } from "framer-motion";
import { useTheme } from "next-themes";
import { UserRound, Palette, Bell, KeyRound, Plug2, ShieldAlert, Save, Copy } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import { Separator } from "@/components/ui/separator";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { GithubPanel } from "@/components/integrations/github-panel";
import { McpServersPanel } from "@/components/integrations/mcp-servers-panel";
import { ObservabilityPanel } from "@/components/integrations/observability-panel";
import { useSession } from "@/providers/session-provider";

const profileSchema = z.object({
  name: z.string().min(2, "Name must be at least 2 characters"),
  email: z.string().email("Enter a valid email"),
  company: z.string().optional(),
  bio: z.string().max(160, "Keep it under 160 characters").optional(),
});

type ProfileValues = z.infer<typeof profileSchema>;

function ProfileTab() {
  const { user } = useSession();
  const {
    register,
    handleSubmit,
    formState: { errors, isDirty, isSubmitting },
    reset,
  } = useForm<ProfileValues>({
    resolver: zodResolver(profileSchema),
    defaultValues: {
      name: user?.name ?? "",
      email: user?.email ?? "",
      company: "Acme Labs",
      bio: "Building AI-native software engineering tools.",
    },
  });

  const onSubmit = async (values: ProfileValues) => {
    await new Promise((r) => setTimeout(r, 600));
    toast.success("Profile updated");
    reset(values);
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-5">
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor="name">Full name</Label>
          <Input id="name" {...register("name")} />
          {errors.name && <p className="text-xs text-destructive">{errors.name.message}</p>}
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="email">Email</Label>
          <Input id="email" type="email" {...register("email")} />
          {errors.email && <p className="text-xs text-destructive">{errors.email.message}</p>}
        </div>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="company">Company</Label>
        <Input id="company" {...register("company")} />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="bio">Bio</Label>
        <Textarea id="bio" rows={3} {...register("bio")} />
        {errors.bio && <p className="text-xs text-destructive">{errors.bio.message}</p>}
      </div>
      <div className="flex justify-end">
        <Button type="submit" disabled={!isDirty || isSubmitting}>
          <Save className="size-4" /> {isSubmitting ? "Saving…" : "Save changes"}
        </Button>
      </div>
    </form>
  );
}

function AppearanceTab() {
  const { theme, setTheme } = useTheme();
  const options = [
    { value: "light", label: "Light", desc: "Clean and bright" },
    { value: "dark", label: "Dark", desc: "Optimized for focus" },
    { value: "system", label: "System", desc: "Follow your OS" },
  ] as const;

  return (
    <div className="space-y-5">
      <div>
        <Label>Theme</Label>
        <p className="mt-1 text-sm text-muted-foreground">Switch instantly, every component adapts.</p>
        <div className="mt-3 grid gap-2 sm:grid-cols-3">
          {options.map((o) => (
            <button
              key={o.value}
              onClick={() => setTheme(o.value)}
              className={`rounded-xl border p-3 text-left transition-all ${
                theme === o.value
                  ? "border-primary/60 bg-primary/5 shadow-sm"
                  : "hover:border-primary/30"
              }`}
            >
              <span className="block text-sm font-medium text-foreground">{o.label}</span>
              <span className="mt-0.5 block text-xs text-muted-foreground">{o.desc}</span>
            </button>
          ))}
        </div>
      </div>
      <Separator />
      <div className="flex items-center justify-between">
        <div>
          <Label>Reduce motion</Label>
          <p className="mt-1 text-sm text-muted-foreground">Minimize animations throughout the UI.</p>
        </div>
        <Switch defaultChecked={false} />
      </div>
    </div>
  );
}

function NotificationsTab() {
  const [settings, setSettings] = React.useState({
    workflow: true,
    approvals: true,
    failures: true,
    weekly: false,
  });

  const rows = [
    { key: "workflow" as const, title: "Workflow events", desc: "When agents start or complete a stage" },
    { key: "approvals" as const, title: "Approval requests", desc: "When the pipeline needs your review" },
    { key: "failures" as const, title: "Failures & errors", desc: "Immediately when a node fails" },
    { key: "weekly" as const, title: "Weekly digest", desc: "A summary of all project activity" },
  ];

  return (
    <div className="space-y-2">
      {rows.map((r) => (
        <div key={r.key} className="flex items-center justify-between rounded-xl border bg-card p-4">
          <div>
            <p className="text-sm font-medium text-foreground">{r.title}</p>
            <p className="text-xs text-muted-foreground">{r.desc}</p>
          </div>
          <Switch
            checked={settings[r.key]}
            onCheckedChange={(v) => setSettings((s) => ({ ...s, [r.key]: v }))}
          />
        </div>
      ))}
      <div className="flex justify-end pt-2">
        <Button onClick={() => toast.success("Notification preferences saved")}>Save preferences</Button>
      </div>
    </div>
  );
}

function ApiKeysTab() {
  const key = "vlf_live_9f2b1c7e4a8d3f6b5c0e1d9a";
  const [revealed, setRevealed] = React.useState(false);
  const copy = async () => {
    await navigator.clipboard.writeText(key);
    toast.success("API key copied");
  };
  return (
    <div className="space-y-5">
      <p className="text-sm text-muted-foreground">
        API keys let your own services trigger and observe SDLC workflows programmatically.
      </p>
      <div className="rounded-xl border bg-card p-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <KeyRound className="size-4 text-muted-foreground" />
            <span className="text-sm font-medium text-foreground">Production key</span>
            <Badge variant="success">Active</Badge>
          </div>
          <Badge variant="secondary">Created 2 days ago</Badge>
        </div>
        <div className="mt-3 flex items-center gap-2">
          <code className="flex-1 truncate rounded-lg bg-muted px-3 py-2 font-mono text-xs text-foreground">
            {revealed ? key : `${key.slice(0, 12)}${"•".repeat(28)}`}
          </code>
          <Button variant="ghost" size="icon-sm" onClick={() => setRevealed((r) => !r)} aria-label="Reveal key">
            <ShieldAlert className="size-4" />
          </Button>
          <Button variant="ghost" size="icon-sm" onClick={copy} aria-label="Copy key">
            <Copy className="size-4" />
          </Button>
        </div>
      </div>
      <Button variant="outline" size="sm" onClick={() => toast.success("New key generated")}>
        <KeyRound className="size-3.5" /> Generate new key
      </Button>
    </div>
  );
}

function IntegrationsTab() {
  const integrations = [
    { name: "Docker", desc: "Execute and package generated applications", available: true },
    { name: "Kubernetes", desc: "Deploy workflows to a cluster", available: true },
  ];
  return (
    <div className="space-y-2">
      <GithubPanel />
      <ObservabilityPanel />
      <McpServersPanel />
      {integrations.map((i) => (
        <div key={i.name} className="flex items-center justify-between rounded-xl border bg-card p-4">
          <div className="flex items-center gap-3">
            <span className="flex size-9 items-center justify-center rounded-lg bg-accent/70">
              <Plug2 className="size-4 text-muted-foreground" />
            </span>
            <div>
              <p className="text-sm font-medium text-foreground">{i.name}</p>
              <p className="text-xs text-muted-foreground">{i.desc}</p>
            </div>
          </div>
          {i.available ? (
            <Button variant="outline" size="sm" onClick={() => toast.info(`${i.name} is coming soon`)}>
              Connect
            </Button>
          ) : (
            <Badge variant="secondary">Planned</Badge>
          )}
        </div>
      ))}
    </div>
  );
}

function DangerZone() {
  return (
    <div className="rounded-xl border border-destructive/30 bg-destructive/5 p-4">
      <p className="text-sm font-medium text-destructive">Danger zone</p>
      <p className="mt-1 text-sm text-muted-foreground">
        Permanently delete this workspace and all associated projects and artifacts.
      </p>
      <Button
        variant="destructive"
        size="sm"
        className="mt-3"
        onClick={() => toast.error("Deletion requires confirmation in production")}
      >
        Delete workspace
      </Button>
    </div>
  );
}

export default function SettingsPage() {
  return (
    <AppShell>
      <div className="h-full overflow-y-auto">
        <div className="mx-auto max-w-2xl px-5 py-8 lg:px-8">
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">Settings</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Manage your profile, appearance and platform preferences.
          </p>

          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-6"
          >
            <Tabs defaultValue="profile">
              <TabsList className="h-auto flex-wrap justify-start gap-1 bg-transparent p-0">
                {[
                  { value: "profile", label: "Profile", icon: UserRound },
                  { value: "appearance", label: "Appearance", icon: Palette },
                  { value: "notifications", label: "Notifications", icon: Bell },
                  { value: "api", label: "API keys", icon: KeyRound },
                  { value: "integrations", label: "Integrations", icon: Plug2 },
                ].map((t) => (
                  <TabsTrigger
                    key={t.value}
                    value={t.value}
                    className="data-[state=active]:bg-primary/10 data-[state=active]:text-primary"
                  >
                    <t.icon className="size-3.5" /> {t.label}
                  </TabsTrigger>
                ))}
              </TabsList>

              <div className="mt-5">
                <TabsContent value="profile"><ProfileTab /></TabsContent>
                <TabsContent value="appearance"><AppearanceTab /></TabsContent>
                <TabsContent value="notifications"><NotificationsTab /></TabsContent>
                <TabsContent value="api"><ApiKeysTab /></TabsContent>
                <TabsContent value="integrations"><IntegrationsTab /></TabsContent>
              </div>
            </Tabs>

            <div className="mt-8">
              <DangerZone />
            </div>
          </motion.div>
        </div>
      </div>
    </AppShell>
  );
}
