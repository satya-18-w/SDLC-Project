"use client";

import * as React from "react";

type KeyCombo = {
  key: string;
  ctrl?: boolean;
  meta?: boolean;
  alt?: boolean;
  shift?: boolean;
};

function matches(e: KeyboardEvent, combo: KeyCombo): boolean {
  const key = e.key.toLowerCase();
  if (key !== combo.key.toLowerCase()) return false;
  const ctrl = e.ctrlKey || e.metaKey;
  if (combo.ctrl && !ctrl) return false;
  if (!combo.ctrl && (combo.meta ? !e.metaKey : false)) return false;
  if (combo.meta && !e.metaKey) return false;
  if (combo.alt && !e.altKey) return false;
  if (combo.shift && !e.shiftKey) return false;
  return true;
}

/**
 * Register global keyboard shortcuts. Combos are disabled while typing in
 * inputs/textarea unless `allowWhenTyping` is true.
 */
export function useHotkeys(
  combos: KeyCombo[],
  handler: (e: KeyboardEvent) => void,
  deps: React.DependencyList = [],
  options: { allowWhenTyping?: boolean } = {},
) {
  const handlerRef = React.useRef(handler);
  React.useEffect(() => {
    handlerRef.current = handler;
  });

  React.useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (!options.allowWhenTyping) {
        const target = e.target as HTMLElement;
        if (
          target &&
          (target.tagName === "INPUT" ||
            target.tagName === "TEXTAREA" ||
            target.isContentEditable)
        ) {
          return;
        }
      }
      if (combos.some((c) => matches(e, c))) {
        e.preventDefault();
        handlerRef.current(e);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(combos), options.allowWhenTyping, ...deps]);
}

export const modKey = () =>
  typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform)
    ? "⌘"
    : "Ctrl";
