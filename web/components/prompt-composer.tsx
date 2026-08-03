"use client";

import * as React from "react";
import { motion } from "framer-motion";
import { ArrowUp, Paperclip, Sparkles, Command } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Kbd } from "@/components/ui/kbd";
import { Spinner } from "@/components/ui/spinner";

const SUGGESTED_PROMPTS = [
  {
    title: "Inventory Management System",
    hint: "Multi-warehouse, low-stock alerts, audit trail",
  },
  {
    title: "SaaS Billing Platform",
    hint: "Subscription tiers, usage metering, invoicing",
  },
  {
    title: "Customer Support Chatbot",
    hint: "Ticket routing, knowledge base, sentiment analysis",
  },
];

export function PromptComposer({
  onSubmit,
  loading,
  disabled,
}: {
  onSubmit: (text: string) => void;
  loading?: boolean;
  disabled?: boolean;
}) {
  const [value, setValue] = React.useState("");
  const ref = React.useRef<HTMLTextAreaElement>(null);

  const autoResize = React.useCallback(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 360)}px`;
  }, []);

  const submit = React.useCallback(() => {
    const text = value.trim();
    if (!text || loading || disabled) return;
    onSubmit(text);
  }, [value, loading, disabled, onSubmit]);

  React.useEffect(() => {
    autoResize();
  }, [value, autoResize]);

  const useSuggested = (text: string) => {
    setValue(text);
    ref.current?.focus();
    autoResize();
  };

  return (
    <div className="w-full max-w-3xl">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35, ease: "easeOut" }}
        className="overflow-hidden rounded-2xl border bg-card shadow-sm transition-shadow focus-within:border-primary/40 focus-within:shadow-md"
      >
        <div className="px-5 pt-5">
          <label htmlFor="composer" className="text-sm font-medium text-muted-foreground">
            Describe your software project
          </label>
          <textarea
            ref={ref}
            id="composer"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                e.preventDefault();
                submit();
              }
            }}
            placeholder="I want to build an Inventory Management System…"
            className="mt-2 w-full resize-none bg-transparent text-base leading-relaxed text-foreground outline-none placeholder:text-muted-foreground/60"
            rows={2}
            disabled={disabled}
          />
        </div>
        <div className="flex items-center justify-between px-4 pb-3.5">
          <div className="flex items-center gap-1">
            <Button variant="ghost" size="icon-sm" disabled aria-label="Attach files">
              <Paperclip className="size-4" />
            </Button>
            <Button variant="ghost" size="icon-sm" disabled aria-label="Use slash command">
              <Command className="size-4" />
            </Button>
          </div>
          <div className="flex items-center gap-3">
            <span className="hidden items-center gap-1.5 text-xs text-muted-foreground sm:flex">
              <Sparkles className="size-3.5 text-primary" />
              8 autonomous agents
            </span>
            <Kbd>⌘↵</Kbd>
            <Button
              size="sm"
              onClick={submit}
              disabled={!value.trim() || loading || disabled}
              className="h-8 w-8 rounded-full p-0"
              aria-label="Start planning"
            >
              {loading ? <Spinner className="size-4" /> : <ArrowUp className="size-4" />}
            </Button>
          </div>
        </div>
      </motion.div>

      {!value && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.15 }}
          className="mt-8"
        >
          <p className="mb-3 text-center text-xs font-medium uppercase tracking-wider text-muted-foreground/70">
            Suggested projects
          </p>
          <div className="grid gap-2.5 sm:grid-cols-3">
            {SUGGESTED_PROMPTS.map((p, i) => (
              <motion.button
                key={p.title}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.2 + i * 0.08 }}
                onClick={() => useSuggested(`I want to build ${p.title}. ${p.hint}.`)}
                className="group rounded-xl border bg-card p-3.5 text-left transition-all hover:border-primary/40 hover:shadow-sm"
              >
                <span className="flex items-center gap-1.5 text-sm font-medium text-foreground group-hover:text-primary">
                  <Sparkles className="size-3.5 text-primary/70" />
                  {p.title}
                </span>
                <span className="mt-1 block text-xs text-muted-foreground">{p.hint}</span>
              </motion.button>
            ))}
          </div>
        </motion.div>
      )}
    </div>
  );
}
