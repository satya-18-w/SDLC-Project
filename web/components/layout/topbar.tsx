"use client";

import * as React from "react";
import { usePathname, useRouter } from "next/navigation";
import Link from "next/link";
import { Search, Bell, Menu } from "lucide-react";
import { Logo, Wordmark } from "@/components/logo";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Kbd } from "@/components/ui/kbd";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { useCommand } from "@/lib/command-context";
import { useSession } from "@/providers/session-provider";
import { modKey } from "@/hooks/use-hotkeys";
import { Badge } from "@/components/ui/badge";

function Breadcrumbs() {
  const pathname = usePathname();
  const segments = pathname.split("/").filter(Boolean);

  const labelFor = (seg: string, idx: number): string => {
    if (seg === "dashboard") return "Projects";
    if (seg === "artifacts") return "Artifacts";
    if (seg === "project") return "Project";
    if (seg === "sessions") return "History";
    if (seg === "settings") return "Settings";
    if (seg === "docs") return "Documentation";
    if (seg === "new") return "New Project";
    if (seg === "login" || seg === "signup") return "Auth";
    if (idx > 0 && segments[idx - 1] === "project") return "Workflow";
    return seg.charAt(0).toUpperCase() + seg.slice(1);
  };

  return (
    <nav className="flex items-center gap-1.5 text-sm" aria-label="Breadcrumb">
      {segments.length === 0 ? (
        <span className="text-muted-foreground">Home</span>
      ) : (
        segments.map((seg, i) => {
          const isLast = i === segments.length - 1;
          return (
            <React.Fragment key={`${seg}-${i}`}>
              {i > 0 && <span className="text-muted-foreground/50">/</span>}
              {isLast ? (
                <span className="font-medium text-foreground">{labelFor(seg, i)}</span>
              ) : (
                <Link
                  href={`/${segments.slice(0, i + 1).join("/")}`}
                  className="text-muted-foreground transition-colors hover:text-foreground"
                >
                  {labelFor(seg, i)}
                </Link>
              )}
            </React.Fragment>
          );
        })
      )}
    </nav>
  );
}

export function Topbar({ onMenu }: { onMenu: () => void }) {
  const { setOpen } = useCommand();
  const { user, signOut } = useSession();
  const router = useRouter();

  return (
    <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center gap-3 border-b bg-background/80 px-4 backdrop-blur-md">
      <Button variant="ghost" size="icon-sm" className="lg:hidden" onClick={onMenu} aria-label="Open menu">
        <Menu className="size-4" />
      </Button>
      <Link href="/dashboard" className="flex items-center gap-2 lg:hidden">
        <Logo size={22} />
        <Wordmark className="text-sm" />
      </Link>
      <div className="hidden lg:block">
        <Breadcrumbs />
      </div>

      <div className="ml-auto flex items-center gap-1.5">
        <button
          onClick={() => setOpen(true)}
          className="flex h-8 w-56 items-center gap-2 rounded-lg border border-input bg-card/60 px-2.5 text-xs text-muted-foreground transition-colors hover:bg-accent sm:w-64"
        >
          <Search className="size-3.5" />
          <span className="flex-1 text-left">Search…</span>
          <Kbd>{modKey()} K</Kbd>
        </button>

        <ThemeToggle />

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon-sm" aria-label="Notifications">
              <Bell className="size-4" />
              <span className="absolute right-1.5 top-1.5 size-1.5 rounded-full bg-primary" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-72">
            <DropdownMenuLabel>Notifications</DropdownMenuLabel>
            <DropdownMenuSeparator />
            <div className="px-2 py-4 text-center text-xs text-muted-foreground">
              No new notifications
            </div>
          </DropdownMenuContent>
        </DropdownMenu>

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button className="ml-1 rounded-full transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
              <Avatar className="size-7">
                <AvatarFallback>{user?.avatarInitials ?? "U"}</AvatarFallback>
              </Avatar>
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-56">
            <DropdownMenuLabel>
              <span className="block text-sm font-medium text-foreground">{user?.name}</span>
              <span className="block text-xs font-normal text-muted-foreground">{user?.email}</span>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem onClick={() => router.push("/settings")}>Settings</DropdownMenuItem>
            <DropdownMenuItem onClick={() => router.push("/docs")}>Documentation</DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem
              className="text-destructive focus:text-destructive"
              onClick={() => {
                signOut();
                router.push("/login");
              }}
            >
              Sign out
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
