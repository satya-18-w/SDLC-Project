import { isBackendConnected } from "./api";

/** Docker registry connect/status/publish endpoints on the FastAPI backend
 * (docs/BLUEPRINT_V3.md §7.3). */
const BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

export type DockerRegistry = "dockerhub" | "ghcr";

export interface DockerConnection {
  registry: DockerRegistry;
  username: string;
}

export interface DockerPublishResult {
  ok: boolean;
  image: string | null;
  smoke_test_passed: boolean | null;
  error: string | null;
}

async function dockerRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    ...init,
  });
  if (!res.ok) {
    let detail = `Docker API ${res.status}`;
    try {
      const body = (await res.json()) as { detail?: string };
      detail = body.detail ?? detail;
    } catch {
      /* non-JSON error body */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export function getDockerStatus(): Promise<DockerConnection[]> {
  if (!isBackendConnected) return Promise.resolve([]);
  return dockerRequest<DockerConnection[]>("/api/v1/integrations/docker/status");
}

export function connectDockerRegistry(input: {
  registry: DockerRegistry;
  username: string;
  token: string;
}): Promise<DockerConnection> {
  return dockerRequest<DockerConnection>("/api/v1/integrations/docker/connect", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function disconnectDockerRegistry(registry: DockerRegistry): Promise<void> {
  return dockerRequest<void>(`/api/v1/integrations/docker/${registry}`, { method: "DELETE" });
}

export function publishToDocker(
  taskId: string,
  registry: DockerRegistry,
  tag = "latest",
): Promise<DockerPublishResult> {
  return dockerRequest<DockerPublishResult>(`/api/v1/integrations/docker/publish/${taskId}`, {
    method: "POST",
    body: JSON.stringify({ registry, tag }),
  });
}
