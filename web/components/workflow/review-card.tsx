"use client";

import * as React from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Check,
  PencilLine,
  Send,
  Sparkles,
  ThumbsDown,
  MessageSquare,
  Clock,
} from "lucide-react";
import type { Review } from "@/types/workflow";
import { cn, formatRelativeTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Textarea } from "@/components/ui/textarea";
import { Markdown } from "@/components/markdown/markdown";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";

interface ReviewCardProps {
  review: Review;
  submitting?: boolean;
  /** For the requirements gate, allow editing the requirement bullets. */
  editableRequirements?: boolean;
  requirements?: string[];
  onApprove: (content?: string) => void;
  onFeedback: (feedback: string, content?: string) => void;
}

export function ReviewCard({
  review,
  submitting,
  editableRequirements,
  requirements,
  onApprove,
  onFeedback,
}: ReviewCardProps) {
  const [mode, setMode] = React.useState<"idle" | "feedback" | "edit">("idle");
  const [feedback, setFeedback] = React.useState("");
  const [edited, setEdited] = React.useState(review.content);
  // Frozen once per mount via lazy useState initial state (React's blessed
  // one-time-impure-call mechanism) rather than read fresh on every render -
  // Date.now() directly in the render body, or inside useMemo, is flagged as
  // an impure call (react-hooks/purity).
  const [mountedAt] = React.useState(() => Date.now());

  const isRequirements = review.type === "requirements";

  const handleApprove = () => {
    if (mode === "edit") onApprove(edited);
    else onApprove();
  };

  const handleFeedback = () => {
    if (!feedback.trim()) return;
    onFeedback(feedback.trim(), mode === "edit" ? edited : undefined);
  };

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 12, scale: 0.99 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
      className="overflow-hidden rounded-2xl border bg-card shadow-sm"
    >
      {/* Header */}
      <div className="flex items-center justify-between gap-3 border-b bg-muted/40 px-5 py-4">
        <div className="flex items-center gap-3">
          <Avatar className="size-9 rounded-lg">
            <AvatarFallback className="rounded-lg bg-primary/10 text-primary">
              <Sparkles className="size-4" />
            </AvatarFallback>
          </Avatar>
          <div>
            <p className="text-sm font-semibold text-foreground">{review.title}</p>
            <p className="text-xs text-muted-foreground">
              {review.agent} agent · {formatRelativeTime(review.resolvedAt ?? mountedAt)}
            </p>
          </div>
        </div>
        <Badge variant="warning" className="animate-pulse">
          <Clock className="size-3" />
          Awaiting your review
        </Badge>
      </div>

      <div className="px-5 py-4">
        {/* Summary */}
        <p className="text-sm leading-relaxed text-muted-foreground">{review.summary}</p>

        {/* Requirements editor mode */}
        {isRequirements && editableRequirements && (
          <div className="mt-4 rounded-xl border bg-muted/30 p-4">
            <p className="mb-2 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
              <PencilLine className="size-3.5" /> Requirements
            </p>
            {requirements?.map((req, i) => (
              <div key={i} className="flex items-center gap-2 py-1 text-sm text-foreground">
                <span className="size-1.5 shrink-0 rounded-full bg-primary" />
                <span>{req}</span>
              </div>
            ))}
          </div>
        )}

        {/* Artifact body */}
        <AnimatePresence mode="wait" initial={false}>
          {mode === "edit" ? (
            <motion.div
              key="edit"
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
            >
              <Textarea
                value={edited}
                onChange={(e) => setEdited(e.target.value)}
                className="mt-4 min-h-[220px] font-mono text-xs leading-relaxed"
                aria-label="Edit artifact content"
              />
            </motion.div>
          ) : (
            <motion.div key="body" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
              <div className="mt-4 max-h-96 overflow-y-auto rounded-xl border bg-background/60 p-4">
                <Markdown content={review.content} compact />
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Inline feedback editor */}
        <AnimatePresence initial={false}>
          {mode === "feedback" && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              className="overflow-hidden"
            >
              <div className="mt-4 rounded-xl border border-primary/30 bg-accent/30 p-3">
                <label
                  htmlFor={`feedback-${review.type}`}
                  className="flex items-center gap-1.5 text-xs font-medium text-primary"
                >
                  <MessageSquare className="size-3.5" /> Your feedback
                </label>
                <Textarea
                  id={`feedback-${review.type}`}
                  value={feedback}
                  onChange={(e) => setFeedback(e.target.value)}
                  placeholder="e.g. Please support multiple warehouses and per-warehouse stock levels."
                  className="mt-2 min-h-[90px]"
                  autoFocus
                />
                <p className="mt-2 text-xs text-muted-foreground">
                  The workflow resumes automatically once you submit.
                </p>
                <div className="mt-3 flex justify-end gap-2">
                  <Button variant="ghost" size="sm" onClick={() => setMode("idle")}>
                    Cancel
                  </Button>
                  <Button size="sm" onClick={handleFeedback} disabled={!feedback.trim() || submitting}>
                    <Send className="size-3.5" />
                    Submit feedback
                  </Button>
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Actions */}
        {mode === "idle" && (
          <div className="mt-5 flex flex-wrap items-center justify-end gap-2 border-t pt-4">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setEdited(review.content);
                setMode("edit");
              }}
              disabled={submitting}
            >
              <PencilLine className="size-3.5" /> Edit
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setMode("feedback")}
              disabled={submitting}
            >
              <ThumbsDown className="size-3.5" /> Request changes
            </Button>
            <Button
              size="sm"
              onClick={handleApprove}
              disabled={submitting}
            >
              <Check className="size-3.5" />
              {isRequirements ? "Approve requirements" : "Approve"}
            </Button>
          </div>
        )}
      </div>
    </motion.div>
  );
}
