"use client";

import * as React from "react";
import type { UserProfile } from "@/types/workflow";

interface SessionState {
  user: UserProfile | null;
  loading: boolean;
  signIn: (user: UserProfile) => void;
  signOut: () => void;
}

const SessionContext = React.createContext<SessionState | null>(null);

const STORAGE_KEY = "sdlc.session.user";

const DEFAULT_USER: UserProfile = {
  id: "usr_01",
  name: "Alex Morgan",
  email: "alex@example.com",
  role: "Engineering Lead",
  avatarInitials: "AM",
};

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = React.useState<UserProfile | null>(null);
  const [loading, setLoading] = React.useState(true);

  // One-time hydration from localStorage, which isn't available during SSR -
  // this has to be an effect (can't be a lazy useState initializer without a
  // server/client markup mismatch on first paint).
  /* eslint-disable react-hooks/set-state-in-effect */
  React.useEffect(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) setUser(JSON.parse(raw) as UserProfile);
    } catch {
      /* ignore */
    }
    setLoading(false);
  }, []);
  /* eslint-enable react-hooks/set-state-in-effect */

  const signIn = React.useCallback((u: UserProfile) => {
    setUser(u);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(u));
    } catch {
      /* ignore */
    }
  }, []);

  const signOut = React.useCallback(() => {
    setUser(null);
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      /* ignore */
    }
  }, []);

  return (
    <SessionContext.Provider value={{ user, loading, signIn, signOut }}>
      {children}
    </SessionContext.Provider>
  );
}

export function useSession(): SessionState {
  const ctx = React.useContext(SessionContext);
  if (!ctx) throw new Error("useSession must be used within SessionProvider");
  return ctx;
}

/** Mock credentials used by the auth screens. */
export function demoSignIn(email: string): UserProfile {
  const namePart = email.split("@")[0].replace(/[._-]+/g, " ");
  const name = namePart
    .split(" ")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
  const initials = name
    .split(" ")
    .map((w) => w.charAt(0))
    .join("")
    .slice(0, 2)
    .toUpperCase();
  return {
    id: `usr_${Math.random().toString(36).slice(2, 8)}`,
    name: name || "Guest",
    email,
    role: "Engineering Lead",
    avatarInitials: initials || "GU",
  };
}

export { DEFAULT_USER };
