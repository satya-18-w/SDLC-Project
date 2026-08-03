import { isBackendConnected } from "./api";
import type { UserProfile } from "@/types/workflow";

/** Auth endpoints on the FastAPI backend (see docs/AUTH.md). */
const BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

export interface MeResponse {
  sub?: string;
  email?: string;
  name?: string;
  picture?: string;
}

function toProfile(me: MeResponse): UserProfile {
  const name = me.name ?? me.email?.split("@")[0] ?? "User";
  const initials = name
    .split(" ")
    .map((w) => w.charAt(0))
    .join("")
    .slice(0, 2)
    .toUpperCase();
  return {
    id: me.sub ?? me.email ?? "usr_unknown",
    name,
    email: me.email ?? "",
    role: "Engineering Lead",
    avatarInitials: initials || "GU",
  };
}

/** Redirect the browser to the backend Google OAuth entrypoint. */
export function startGoogleLogin() {
  if (!isBackendConnected) return false;
  window.location.href = `${BASE}/auth/login`;
  return true;
}

/** Fetch the current session profile from the backend. */
export async function fetchMe(): Promise<UserProfile | null> {
  if (!isBackendConnected) return null;
  const res = await fetch(`${BASE}/api/v1/me`, { credentials: "include" });
  if (!res.ok) return null;
  const me = (await res.json()) as MeResponse;
  return toProfile(me);
}

/** Log out: call backend to revoke + clear cookie. */
export async function logoutBackend(): Promise<void> {
  if (!isBackendConnected) return;
  try {
    await fetch(`${BASE}/api/auth/logout`, { method: "POST", credentials: "include" });
  } catch {
    /* best-effort */
  }
}
