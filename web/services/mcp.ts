import { isBackendConnected } from "./api";

/** Generic MCP connector endpoints on the FastAPI backend
 * (docs/BLUEPRINT_V3.md §7.2) — Slack/Postgres/Filesystem etc. GitHub has
 * its own dedicated flow in services/github.ts. */
const BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

export interface CredentialField {
  key: string;
  label: string;
  secret: boolean;
}

export interface McpCatalogEntry {
  server_type: string;
  display_name: string;
  description: string;
  credential_fields: CredentialField[];
}

export interface McpConnection {
  id: string;
  server_type: string;
  name: string;
  created_at: string;
}

export interface McpTestResult {
  ok: boolean;
  error: string | null;
}

async function mcpRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    ...init,
  });
  if (!res.ok) {
    let detail = `MCP API ${res.status}`;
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

export function getMcpCatalog(): Promise<McpCatalogEntry[]> {
  if (!isBackendConnected) return Promise.resolve([]);
  return mcpRequest<McpCatalogEntry[]>("/api/v1/integrations/mcp/catalog");
}

export function listMcpConnections(): Promise<McpConnection[]> {
  if (!isBackendConnected) return Promise.resolve([]);
  return mcpRequest<McpConnection[]>("/api/v1/integrations/mcp");
}

export function createMcpConnection(input: {
  server_type: string;
  name: string;
  credentials: Record<string, string>;
}): Promise<McpConnection> {
  return mcpRequest<McpConnection>("/api/v1/integrations/mcp", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function deleteMcpConnection(id: string): Promise<void> {
  return mcpRequest<void>(`/api/v1/integrations/mcp/${id}`, { method: "DELETE" });
}

export function testMcpConnection(id: string): Promise<McpTestResult> {
  return mcpRequest<McpTestResult>(`/api/v1/integrations/mcp/${id}/test`, { method: "POST" });
}
