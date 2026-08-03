"use client";

import { Toaster as Sonner, type ToasterProps } from "sonner";
import { useTheme } from "next-themes";

function Toaster(props: ToasterProps) {
  const { resolvedTheme } = useTheme();
  return (
    <Sonner
      theme={resolvedTheme as ToasterProps["theme"]}
      position="top-right"
      toastOptions={{
        style: {
          borderRadius: "0.75rem",
          border: "1px solid var(--border)",
          background: "var(--card)",
          color: "var(--card-foreground)",
          boxShadow: "0 8px 30px rgba(0,0,0,0.12)",
        },
      }}
      className="toaster group"
      {...props}
    />
  );
}

export { Toaster };
