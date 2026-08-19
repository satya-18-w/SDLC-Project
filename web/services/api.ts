import type {
  ArtifactEntry,
  GeneratedFile,
  ProjectSummary,
  SessionSummary,
  StartWorkflowInput,
  SubmitReviewInput,
  WorkflowSnapshot,
} from "@/types/workflow";
import { MockWorkflowEngine } from "./mock/engine";
import {
  buildWorkflowSnapshot,
  toArtifactEntry,
  toProjectSummary,
  toSessionSummary,
  type BackendSdlcResponse,
} from "./backend-mapping";

/**
 * The ApiClient is the single contract between the UI and the workflow
 * backend. Point `NEXT_PUBLIC_API_URL` at the FastAPI service to swap the
 * in-browser mock simulator for the real LangGraph backend without touching
 * any UI code.
 */
export interface ApiClient {
  startWorkflow(input: StartWorkflowInput): Promise<WorkflowSnapshot>;
  submitRequirements(taskId: string, requirements: string[]): Promise<WorkflowSnapshot>;
  submitReview(taskId: string, input: SubmitReviewInput): Promise<WorkflowSnapshot>;
  getWorkflow(taskId: string): Promise<WorkflowSnapshot>;
  deleteTask(taskId: string): Promise<void>;
  listProjects(): Promise<ProjectSummary[]>;
  listSessions(): Promise<SessionSummary[]>;
  listArtifacts(): Promise<ArtifactEntry[]>;
  artifactDownloadUrl(taskId: string, artifact: string): string | null;
  listCodeFiles(taskId: string): Promise<GeneratedFile[]>;
  saveCodeFile(taskId: string, filename: string, content: string): Promise<GeneratedFile[]>;
}

/** Throws with a useful message for non-2xx backend responses. */
export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
  ) {
    super(`API ${status}: ${detail}`);
    this.name = "ApiError";
  }
}

/** Backend review types map to UI review types (see backend-mapping). */
const REVIEW_TYPE_MAP: Record<string, string> = {
  user_stories: "review_user_stories",
  design: "review_design_documents",
  code: "review_code",
  security: "review_security_recommendations",
  test_cases: "review_test_cases",
  qa: "review_qa_testing",
};

class HttpApiClient implements ApiClient {
  constructor(private baseUrl: string) {}

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
    const res = await fetch(`${this.baseUrl}${path}`, {
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      ...init,
    });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const body = (await res.json()) as { detail?: string };
        detail = body.detail ?? detail;
      } catch {
        /* non-JSON error body */
      }
      throw new ApiError(res.status, detail);
    }
    return res.json() as Promise<T>;
  }

  private async workflowResponse(response: BackendSdlcResponse): Promise<WorkflowSnapshot> {
    return buildWorkflowSnapshot(response);
  }

  startWorkflow(input: StartWorkflowInput) {
    return this.request<BackendSdlcResponse>("/api/v1/workflow/start", {
      method: "POST",
      body: JSON.stringify({
        project_name: input.projectName,
        description: input.description,
        requirements: input.requirements,
        github_repo: input.githubRepo,
      }),
    }).then((r) => this.workflowResponse(r));
  }

  submitRequirements(taskId: string, requirements: string[]) {
    return this.request<BackendSdlcResponse>(`/api/v1/workflow/${taskId}/requirements`, {
      method: "POST",
      body: JSON.stringify({ requirements }),
    }).then((r) => this.workflowResponse(r));
  }

  submitReview(taskId: string, input: SubmitReviewInput) {
    const reviewType = REVIEW_TYPE_MAP[input.type] ?? input.type;
    return this.request<BackendSdlcResponse>(`/api/v1/workflow/${taskId}/review`, {
      method: "POST",
      body: JSON.stringify({
        review_type: reviewType,
        status: input.decision,
        feedback: input.feedback,
      }),
    }).then((r) => this.workflowResponse(r));
  }

  getWorkflow(taskId: string) {
    return this.request<BackendSdlcResponse>(`/api/v1/workflow/${taskId}`).then((r) =>
      this.workflowResponse(r),
    );
  }

  deleteTask(taskId: string) {
    return this.request<void>(`/api/v1/workflow/${taskId}`, { method: "DELETE" });
  }

  listProjects() {
    return this.request<{ items?: BackendSdlcResponse[]; projects?: BackendSdlcResponse[] }>(
      "/api/v1/workflow",
    ).then((body) => {
      const items = body.items ?? body.projects ?? [];
      return items.map(toProjectSummary);
    });
  }

  listSessions() {
    return this.request<{ items?: BackendSdlcResponse[]; sessions?: BackendSdlcResponse[] }>(
      "/api/v1/workflow",
    ).then((body) => {
      const items = body.items ?? body.sessions ?? [];
      return items.map(toSessionSummary);
    });
  }

  listArtifacts() {
    return this.request<{ items?: BackendSdlcResponse[]; artifacts?: BackendSdlcResponse[] }>(
      "/api/v1/workflow",
    ).then((body) => {
      const items = body.items ?? body.artifacts ?? [];
      return items.flatMap((r) => {
        const state = r.state ?? {};
        return toArtifactEntry(state, r.task_id ?? "unknown", state.project_name ?? "Project");
      });
    });
  }

  artifactDownloadUrl(taskId: string, artifact: string): string | null {
    return `${this.baseUrl}/api/v1/workflow/${taskId}/artifacts/${encodeURIComponent(artifact)}`;
  }

  listCodeFiles(taskId: string) {
    return this.request<{ files: GeneratedFile[] }>(`/api/v1/workflow/${taskId}/files`).then(
      (r) => r.files,
    );
  }

  saveCodeFile(taskId: string, filename: string, content: string) {
    // Encode each path segment separately - a single encodeURIComponent
    // over the whole string would turn "/" into "%2F" and break the
    // backend's {filename:path} route match for nested names.
    const encodedPath = filename.split("/").map(encodeURIComponent).join("/");
    return this.request<{ files: GeneratedFile[] }>(
      `/api/v1/workflow/${taskId}/files/${encodedPath}`,
      { method: "POST", body: JSON.stringify({ content }) },
    ).then((r) => r.files);
  }
}

const engine = new MockWorkflowEngine(typeof window !== "undefined");

/** Mock client mirrors the same ApiClient contract (browser-only). */
const mockClient: ApiClient = {
  startWorkflow: (i) => engine.startWorkflow(i),
  submitRequirements: (id, r) => engine.submitRequirements(id, r),
  submitReview: (id, i) => engine.submitReview(id, i),
  getWorkflow: (id) => engine.getWorkflow(id),
  deleteTask: (id) => engine.deleteTask(id),
  listProjects: async () => engine.listProjects(),
  listSessions: async () => engine.listSessions(),
  listArtifacts: async () => engine.listArtifacts(),
  artifactDownloadUrl: () => null,
  listCodeFiles: (id) => engine.listCodeFiles(id),
  saveCodeFile: (id, filename, content) => engine.saveCodeFile(id, filename, content),
};

function createClient(): ApiClient {
  const apiUrl = process.env.NEXT_PUBLIC_API_URL;
  if (apiUrl) return new HttpApiClient(apiUrl.replace(/\/$/, ""));
  return mockClient;
}

export const api: ApiClient = createClient();

/** True when the app is talking to a real backend rather than the mock. */
export const isBackendConnected = Boolean(process.env.NEXT_PUBLIC_API_URL);
