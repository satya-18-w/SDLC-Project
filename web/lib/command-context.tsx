"use client";

import * as React from "react";

interface CommandContextValue {
  open: boolean;
  setOpen: (open: boolean) => void;
  toggle: () => void;
}

const CommandContext = React.createContext<CommandContextValue | null>(null);

export function CommandProvider({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = React.useState(false);
  const toggle = React.useCallback(() => setOpen((o) => !o), []);
  return (
    <CommandContext.Provider value={{ open, setOpen, toggle }}>
      {children}
    </CommandContext.Provider>
  );
}

export function useCommand() {
  const ctx = React.useContext(CommandContext);
  if (!ctx) throw new Error("useCommand must be used within CommandProvider");
  return ctx;
}
