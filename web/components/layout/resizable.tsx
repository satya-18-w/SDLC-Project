"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

interface ResizablePanelProps {
  side?: "left" | "right";
  defaultWidth: number;
  minWidth?: number;
  maxWidth?: number;
  storageKey: string;
  className?: string;
  children: React.ReactNode;
}

/**
 * A simple drag-to-resize panel with pointer events. Width is persisted to
 * localStorage so layout preferences survive reloads.
 */
export function ResizablePanel({
  side = "right",
  defaultWidth,
  minWidth = 240,
  maxWidth = 520,
  storageKey,
  className,
  children,
}: ResizablePanelProps) {
  const [width, setWidth] = React.useState<number>(() => {
    if (typeof window === "undefined") return defaultWidth;
    const saved = Number(localStorage.getItem(storageKey));
    return Number.isFinite(saved) && saved >= minWidth ? Math.min(saved, maxWidth) : defaultWidth;
  });
  const [dragging, setDragging] = React.useState(false);

  React.useEffect(() => {
    try {
      localStorage.setItem(storageKey, String(width));
    } catch {
      /* ignore */
    }
  }, [width, storageKey]);

  const onPointerDown = (e: React.PointerEvent) => {
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    setDragging(true);
  };

  const onPointerMove = (e: React.PointerEvent) => {
    if (!dragging) return;
    const x = e.clientX;
    const next = side === "right" ? window.innerWidth - x : x;
    setWidth(Math.min(maxWidth, Math.max(minWidth, next)));
  };

  const onPointerUp = () => setDragging(false);

  return (
    <div
      className={cn(
        "relative h-full shrink-0 select-none",
        side === "right" ? "border-l" : "border-r",
        dragging && "cursor-col-resize",
        className,
      )}
      style={{ width }}
    >
      <div
        role="separator"
        aria-orientation="vertical"
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        className={cn(
          "absolute top-0 z-20 h-full w-1 -translate-x-1/2 cursor-col-resize touch-none outline-none",
          side === "right" ? "-left-1.5" : "-right-1.5",
          dragging ? "bg-primary/50" : "hover:bg-primary/25",
        )}
      />
      <div className="h-full overflow-hidden">{children}</div>
    </div>
  );
}
