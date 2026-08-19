"use client";

import * as React from "react";
import { usePathname, useRouter } from "next/navigation";
import Link from "next/link";
import {
  LayoutDashboard,
  FileText,
  History,
  Settings,
  BookOpen,
  Plus,
  ChevronsLeft,
  ChevronsRight,
  Boxes,
} from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import { api } from "@/services/api";
import { Logo, Wordmark } from "@/components/logo";
import { cn } from "@/lib/utils";
import { Separator } from "@/components/ui/separator";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useSession } from "@/providers/session-provider";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { ScrollArea } from "@/components/ui/scroll-area";
import { StatusDot } from "@/components/workflow/status-dot";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  match?: (pathname: string) => boolean;
}

const MAIN_NAV: NavItem[] = [
  { href: "/new", label: "New Project", icon: Plus, match: (p) => p === "/new" },
  { href: "/dashboard", label: "Projects", icon: LayoutDashboard, match: (p) => p === "/dashboard" },
  { href: "/artifacts", label: "Artifacts", icon: Boxes, match: (p) => p.startsWith("/artifacts") },
  { href: "/sessions", label: "History", icon: History, match: (p) => p === "/sessions" },
];

const MANAGE_NAV: NavItem[] = [
  { href: "/docs", label: "Documentation", icon: BookOpen, match: (p) => p === "/docs" },
  { href: "/settings", label: "Settings", icon: Settings, match: (p) => p === "/settings" },
];

export function Sidebar({
  collapsed,
  onToggle,
  onNavigate,
}: {
  collapsed: boolean;
  onToggle: () => void;
  onNavigate?: () => void;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { user } = useSession();
  const { data: sessions = [] } = useQuery({
    queryKey: ["sessions"],
    queryFn: () => api.listSessions(),
    refetchInterval: 8000,
  });

  const recent = sessions.slice(0, 6);

  const navigate = (href: string) => {
    onNavigate?.();
    router.push(href);
  };

  const renderNav = (items: NavItem[]) =>
    items.map((item) => {
      const active = item.match?.(pathname) ?? pathname.startsWith(item.href);
      const content = (
        <button
          onClick={() => navigate(item.href)}
          className={cn(
            "group relative flex w-full items-center gap-3 rounded-lg px-2.5 py-2 text-sm transition-colors",
            active
              ? "bg-primary/10 font-medium text-primary"
              : "text-muted-foreground hover:bg-accent hover:text-foreground",
          )}
        >
          <item.icon className={cn("size-4 shrink-0", active && "text-primary")} />
          <AnimatePresence initial={false}>
            {!collapsed && (
              <motion.span
                initial={{ opacity: 0, x: -6 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -6 }}
                transition={{ duration: 0.15 }}
                className="truncate"
              >
                {item.label}
              </motion.span>
            )}
          </AnimatePresence>
          {active && !collapsed && (
            <motion.span
              layoutId="sidebar-active"
              className="absolute right-2 size-1.5 rounded-full bg-primary"
            />
          )}
        </button>
      );
      return collapsed ? (
        <Tooltip key={item.href}>
          <TooltipTrigger asChild>{content}</TooltipTrigger>
          <TooltipContent side="right">{item.label}</TooltipContent>
        </Tooltip>
      ) : (
        <div key={item.href}>{content}</div>
      );
    });

  return (
    <aside
      className={cn(
        "relative hidden h-full shrink-0 flex-col border-r bg-sidebar text-sidebar-foreground transition-[width] duration-200 lg:flex",
        collapsed ? "w-[64px]" : "w-[240px]",
      )}
    >
      {/* Brand */}
      <div className={cn("flex h-14 items-center gap-2.5 px-4", collapsed && "justify-center px-0")}>
        <Link href="/dashboard" aria-label="Home" className="flex items-center gap-2.5">
          <Logo size={26} />
          {!collapsed && <Wordmark className="text-[15px]" />}
        </Link>
      </div>

      <ScrollArea className="flex-1 px-3">
        <div className="flex flex-col gap-1">{renderNav(MAIN_NAV)}</div>

        {!collapsed && (
          <div className="mt-6">
            <p className="px-2.5 pb-2 text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
              Manage
            </p>
            <div className="flex flex-col gap-1">{renderNav(MANAGE_NAV)}</div>
          </div>
        )}

        {!collapsed && (
          <div className="mt-6">
            <p className="px-2.5 pb-2 text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
              Recent sessions
            </p>
            <div className="flex flex-col gap-0.5">
              {recent.length === 0 && (
                <p className="px-2.5 py-1 text-xs text-muted-foreground/70">
                  No sessions yet
                </p>
              )}
              {recent.map((s) => (
                <button
                  key={s.id}
                  onClick={() => navigate(`/project/${s.taskId}`)}
                  className="group flex items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-left text-[13px] text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
                >
                  <StatusDot status={s.status} />
                  <span className="truncate">{s.projectName}</span>
                </button>
              ))}
            </div>
          </div>
        )}
      </ScrollArea>

      {/* Footer */}
      <div className="border-t p-3">
        <button
          onClick={onToggle}
          className={cn(
            "mb-2 flex w-full items-center gap-3 rounded-lg px-2.5 py-1.5 text-sm text-muted-foreground transition-colors hover:bg-accent hover:text-foreground",
            collapsed && "justify-center px-0",
          )}
        >
          {collapsed ? (
            <ChevronsRight className="size-4" />
          ) : (
            <>
              <ChevronsLeft className="size-4" />
              <span>Collapse</span>
            </>
          )}
        </button>

        {collapsed ? (
          <Tooltip>
            <TooltipTrigger asChild>
              <button
                onClick={() => navigate("/settings")}
                className="flex w-full justify-center rounded-full transition-colors hover:bg-accent"
              >
                <Avatar className="size-7">
                  <AvatarFallback>{user?.avatarInitials ?? "U"}</AvatarFallback>
                </Avatar>
              </button>
            </TooltipTrigger>
            <TooltipContent side="right">{user?.name ?? "Account"}</TooltipContent>
          </Tooltip>
        ) : (
          <button
            onClick={() => navigate("/settings")}
            className="flex w-full items-center gap-3 rounded-lg p-1.5 text-left transition-colors hover:bg-accent"
          >
            <Avatar className="size-7">
              <AvatarFallback>{user?.avatarInitials ?? "U"}</AvatarFallback>
            </Avatar>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[13px] font-medium text-foreground">
                {user?.name ?? "Guest"}
              </span>
              <span className="block truncate text-xs text-muted-foreground">{user?.role}</span>
            </span>
          </button>
        )}
      </div>
    </aside>
  );
}
