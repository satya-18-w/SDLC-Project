"use client";

import * as React from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeSlug from "rehype-slug";
import { cn } from "@/lib/utils";
import { CodeBlock } from "./code-block";

function extractText(node: React.ReactNode): string {
  if (node == null) return "";
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(extractText).join("");
  if (React.isValidElement(node)) {
    return extractText((node.props as { children?: React.ReactNode }).children);
  }
  return "";
}

const components: Components = {
  pre({ children }) {
    // Fenced code blocks are handled by the `code` renderer which returns a
    // full CodeBlock; prevent the default <pre> wrapper.
    const el = children as React.ReactElement;
    if (el && el.type === "code") return el;
    return <pre>{children}</pre>;
  },
  code({ className, children }) {
    const langMatch = /language-([\w-]+)/.exec(className ?? "");
    const isBlock = Boolean(langMatch);
    const raw = extractText(children);

    if (isBlock) {
      return <CodeBlock code={raw} language={langMatch![1]} />;
    }
    return (
      <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-[0.85em] text-foreground">
        {children}
      </code>
    );
  },
  a({ href, children }) {
    return (
      <a
        href={href}
        target={href?.startsWith("http") ? "_blank" : undefined}
        rel="noreferrer"
        className="font-medium text-primary underline underline-offset-2 transition-colors hover:text-primary/80"
      >
        {children}
      </a>
    );
  },
  table({ children }) {
    return (
      <div className="overflow-x-auto rounded-lg border">
        <table className="w-full border-collapse text-sm">{children}</table>
      </div>
    );
  },
  th({ children }) {
    return <th className="bg-muted px-3 py-2 text-left font-semibold">{children}</th>;
  },
  td({ children }) {
    return <td className="border-t border-border px-3 py-2">{children}</td>;
  },
  blockquote({ children }) {
    return (
      <blockquote className="my-3 border-l-2 border-primary/40 pl-4 text-muted-foreground">
        {children}
      </blockquote>
    );
  },
  hr() {
    return <hr className="my-6 border-border" />;
  },
};

export function Markdown({
  content,
  className,
  compact = false,
}: {
  content: string;
  className?: string;
  compact?: boolean;
}) {
  return (
    <div
      className={cn(
        "markdown-body prose prose-neutral max-w-none dark:prose-invert",
        "prose-headings:scroll-mt-24 prose-headings:font-semibold prose-headings:tracking-tight",
        "prose-h1:text-xl prose-h1:font-semibold prose-h2:text-lg prose-h2:font-semibold prose-h3:text-base prose-h3:font-medium",
        compact ? "prose-p:my-2 prose-li:my-0.5" : "prose-p:my-2.5",
        "prose-code:font-normal prose-a:no-underline",
        className,
      )}
    >
      <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeSlug]} components={components}>
        {content}
      </ReactMarkdown>
    </div>
  );
}
