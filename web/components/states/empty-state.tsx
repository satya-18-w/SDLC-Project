"use client";

import * as React from "react";
import { motion } from "framer-motion";
import { Sparkles, type LucideIcon } from "lucide-react";
import { Button } from "@/components/ui/button";

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
  suggestions?: string[];
  onSuggest?: (s: string) => void;
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  actionLabel,
  onAction,
  suggestions,
  onSuggest,
}: EmptyStateProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="mx-auto flex max-w-md flex-col items-center px-6 py-16 text-center"
    >
      <div className="relative">
        <div className="flex size-16 items-center justify-center rounded-2xl border bg-card shadow-sm">
          <Icon className="size-7 text-primary" />
        </div>
        <motion.span
          animate={{ y: [-2, 3, -2] }}
          transition={{ repeat: Infinity, duration: 3, ease: "easeInOut" }}
          className="absolute -right-1.5 -top-1.5 flex size-6 items-center justify-center rounded-full bg-primary/15"
        >
          <Sparkles className="size-3.5 text-primary" />
        </motion.span>
      </div>
      <h3 className="mt-5 text-base font-semibold text-foreground">{title}</h3>
      <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">{description}</p>
      {actionLabel && onAction && (
        <Button className="mt-5" size="sm" onClick={onAction}>
          {actionLabel}
        </Button>
      )}
      {suggestions && suggestions.length > 0 && onSuggest && (
        <div className="mt-6 w-full">
          <p className="mb-2 text-xs font-medium uppercase tracking-wider text-muted-foreground/70">
            Suggested prompts
          </p>
          <div className="flex flex-col gap-1.5">
            {suggestions.map((s) => (
              <button
                key={s}
                onClick={() => onSuggest(s)}
                className="rounded-lg border bg-card px-3 py-2 text-left text-[13px] text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground"
              >
                {s}
              </button>
            ))}
          </div>
        </div>
      )}
    </motion.div>
  );
}
