"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import { Sidebar } from "@/components/layout/sidebar";
import { Topbar } from "@/components/layout/topbar";
import { ResizablePanel } from "@/components/layout/resizable";
import { Sheet, SheetContent } from "@/components/ui/sheet";
import { useSession } from "@/providers/session-provider";
import { Logo } from "@/components/logo";
import { Spinner } from "@/components/ui/spinner";

interface AppShellProps {
  children: React.ReactNode;
  rightPanel?: React.ReactNode;
  rightPanelStorageKey?: string;
}

export function AppShell({
  children,
  rightPanel,
  rightPanelStorageKey = "sdlc.panel.width",
}: AppShellProps) {
  const router = useRouter();
  const { user, loading } = useSession();
  const [collapsed, setCollapsed] = React.useState(false);
  const [mobileOpen, setMobileOpen] = React.useState(false);

  // Auth guard (client-side; routes are also guarded by layout metadata).
  React.useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  if (loading) {
    return (
      <div className="flex h-screen w-full items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <Logo size={36} />
          <Spinner className="size-4 text-muted-foreground" />
        </div>
      </div>
    );
  }

  if (!user) return null;

  return (
    <div className="flex h-screen w-full overflow-hidden">
      {/* Desktop sidebar */}
      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed((c) => !c)} />

      {/* Mobile sidebar */}
      <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
        <SheetContent side="left" className="w-[260px] gap-0 p-0">
          <Sidebar collapsed={false} onToggle={() => {}} onNavigate={() => setMobileOpen(false)} />
        </SheetContent>
      </Sheet>

      {/* Main column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar onMenu={() => setMobileOpen(true)} />
        <main className="relative flex min-h-0 flex-1">
          <AnimatePresence mode="popLayout" initial={false}>
            <motion.div
              key={rightPanel ? "with-panel" : "full"}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="h-full min-w-0 flex-1"
            >
              {children}
            </motion.div>
          </AnimatePresence>
          {rightPanel && (
            <ResizablePanel
              side="right"
              defaultWidth={320}
              minWidth={260}
              maxWidth={480}
              storageKey={rightPanelStorageKey}
              className="hidden lg:block"
            >
              {rightPanel}
            </ResizablePanel>
          )}
        </main>
      </div>
    </div>
  );
}
