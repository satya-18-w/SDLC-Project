import hljs from "highlight.js/lib/core";

import python from "highlight.js/lib/languages/python";
import typescript from "highlight.js/lib/languages/typescript";
import javascript from "highlight.js/lib/languages/javascript";
import bash from "highlight.js/lib/languages/bash";
import json from "highlight.js/lib/languages/json";
import markdown from "highlight.js/lib/languages/markdown";
import yaml from "highlight.js/lib/languages/yaml";
import sql from "highlight.js/lib/languages/sql";
import dockerfile from "highlight.js/lib/languages/dockerfile";
import xml from "highlight.js/lib/languages/xml";
import css from "highlight.js/lib/languages/css";

const REGISTERED = new Set<string>();

function ensureRegistered() {
  if (REGISTERED.has("core")) return;
  hljs.registerLanguage("python", python);
  hljs.registerLanguage("typescript", typescript);
  hljs.registerLanguage("tsx", typescript);
  hljs.registerLanguage("javascript", javascript);
  hljs.registerLanguage("jsx", javascript);
  hljs.registerLanguage("bash", bash);
  hljs.registerLanguage("sh", bash);
  hljs.registerLanguage("shell", bash);
  hljs.registerLanguage("json", json);
  hljs.registerLanguage("markdown", markdown);
  hljs.registerLanguage("md", markdown);
  hljs.registerLanguage("yaml", yaml);
  hljs.registerLanguage("sql", sql);
  hljs.registerLanguage("dockerfile", dockerfile);
  hljs.registerLanguage("xml", xml);
  hljs.registerLanguage("css", css);
  REGISTERED.add("core");
}

/** Maps common aliases to registered languages. */
const ALIASES: Record<string, string> = {
  py: "python",
  ts: "typescript",
  js: "javascript",
  mjs: "javascript",
  cjs: "javascript",
  md: "markdown",
  sh: "bash",
  zsh: "bash",
  docker: "dockerfile",
  html: "xml",
  svg: "xml",
};

export function highlightCode(code: string, language?: string): string {
  ensureRegistered();
  const lang = (language ? ALIASES[language] ?? language : "").toLowerCase();
  try {
    if (lang && hljs.getLanguage(lang)) {
      return hljs.highlight(code, { language: lang, ignoreIllegals: true }).value;
    }
  } catch {
    /* fall through to auto */
  }
  try {
    return hljs.highlightAuto(code).value;
  } catch {
    return escapeHtml(code);
  }
}

/** Guesses a `highlightCode` language string from a file's name/extension -
 * `ALIASES` above already resolves things like "py" -> "python". */
export function languageFromFilename(filename: string): string | undefined {
  const base = filename.split("/").pop() ?? filename;
  if (/^dockerfile$/i.test(base)) return "dockerfile";
  const dot = base.lastIndexOf(".");
  return dot > 0 ? base.slice(dot + 1).toLowerCase() : undefined;
}

function escapeHtml(input: string): string {
  return input
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}
