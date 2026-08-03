"use client";

import * as React from "react";
import { Check, Copy, Download } from "lucide-react";
import { cn, downloadText } from "@/lib/utils";
import { highlightCode } from "@/lib/highlight";

interface CodeBlockProps {
  code: string;
  language?: string;
  filename?: string;
  className?: string;
  showLineNumbers?: boolean;
  maxHeight?: number;
}

export function CodeBlock({
  code,
  language,
  filename,
  className,
  showLineNumbers = true,
  maxHeight,
}: CodeBlockProps) {
  const [copied, setCopied] = React.useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* ignore */
    }
  };

  const highlighted = React.useMemo(() => {
    const html = highlightCode(code, language);
    return html.split("\n");
  }, [code, language]);

  return (
    <div
      className={cn(
        "code-scroll overflow-hidden rounded-xl border border-border/50",
        className,
      )}
    >
      <div className="flex h-9 shrink-0 items-center justify-between border-b border-white/5 px-3">
        <div className="flex items-center gap-2">
          <span className="flex gap-1.5">
            <span className="size-2.5 rounded-full bg-[oklch(0.62_0.2_25)]/90" />
            <span className="size-2.5 rounded-full bg-[oklch(0.78_0.14_70)]/90" />
            <span className="size-2.5 rounded-full bg-[oklch(0.6_0.14_150)]/90" />
          </span>
          <span className="ml-2 font-mono text-[11px] text-white/50">
            {filename ?? language ?? "code"}
          </span>
        </div>
        <div className="flex items-center gap-1">
          <button
            onClick={copy}
            className="rounded-md p-1 text-white/60 transition-colors hover:bg-white/10 hover:text-white"
            aria-label="Copy code"
          >
            {copied ? <Check className="size-3.5 text-emerald-400" /> : <Copy className="size-3.5" />}
          </button>
          <button
            onClick={() =>
              downloadText(filename ?? `code.${language ?? "txt"}`, code, "text/plain")
            }
            className="rounded-md p-1 text-white/60 transition-colors hover:bg-white/10 hover:text-white"
            aria-label="Download code"
          >
            <Download className="size-3.5" />
          </button>
        </div>
      </div>
      <div
        className="overflow-auto p-3"
        style={maxHeight ? { maxHeight } : undefined}
        dir="ltr"
      >
        <pre className="hljs">
          <code>
            {highlighted.map((line, i) => (
              <div key={i} className="table-row">
                {showLineNumbers && (
                  <span className="table-cell select-none pr-4 text-right font-mono text-[11px] leading-[1.7] text-white/20">
                    {i + 1}
                  </span>
                )}
                <span
                  className="table-cell font-mono text-[13px] leading-[1.7]"
                  dangerouslySetInnerHTML={{ __html: line || " " }}
                />
              </div>
            ))}
          </code>
        </pre>
      </div>
    </div>
  );
}
