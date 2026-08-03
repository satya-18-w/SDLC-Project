import { isBackendConnected } from "./api";

/** GitHub integration endpoints on the FastAPI backend (see docs/GITHUB_MCP.md). */
const BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

export interface GithubRepo {
  full_name: string;
  name: string;
  owner: string;
  private: boolean;
  default_branch: string;
}

export interface GithubStatus {
  connected: boolean;
  username?: string;
  scopes?: string[];
}

async function ghRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    ...init,
  });
  if (!res.ok) {
    throw new Error(`GitHub API ${res.status}`);
  }
  return res.json() as Promise<T>;
}

/** Redirect to backend GitHub OAuth consent (the backend then exchanges the
 * code and redirects back to `/settings?github=connected`). */
export function connectGithub() {
  if (!isBackendConnected) return false;
  window.location.href = `${BASE}/api/v1/integrations/github/login`;
  return true;
}

export function getGithubStatus(): Promise<GithubStatus> {
  if (!isBackendConnected) return Promise.resolve({ connected: false });
  return ghRequest<GithubStatus>("/api/v1/integrations/github/status").catch(() => ({
    connected: false,
  }));
}

export function listGithubRepos(): Promise<GithubRepo[]> {
  if (!isBackendConnected) return Promise.resolve([]);
  return ghRequest<{ repos?: GithubRepo[]; items?: GithubRepo[] }>(
    "/api/v1/integrations/github/repos",
  ).then((body) => body.repos ?? body.items ?? []);
}

export function revokeGithub(): Promise<void> {
  if (!isBackendConnected) return Promise.resolve();
  return ghRequest<void>("/api/v1/integrations/github", { method: "DELETE" });
}
