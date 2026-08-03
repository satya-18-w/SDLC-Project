import type {
  ArtifactEntry,
  ProjectSummary,
  SessionSummary,
  StartWorkflowInput,
  SubmitReviewInput,
  WorkflowSnapshot,
} from "@/types/workflow";
import { MockWorkflowEngine } from "./mock/engine";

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
}

class HttpApiClient implements ApiClient {
  constructor(private baseUrl: string) {}

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
    const res = await fetch(`${this.baseUrl}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...init,
    });
    if (!res.ok) throw new Error(`API ${res.status}: ${await res.text()}`);
    return res.json() as Promise<T>;
  }

  startWorkflow(input: StartWorkflowInput) {
    return this.request<WorkflowSnapshot>("/api/workflow/start", {
      method: "POST",
      body: JSON.stringify({ project_name: input.projectName, description: input.description, requirements: input.requirements }),
    });
  }

  submitRequirements(taskId: string, requirements: string[]) {
    return this.request<WorkflowSnapshot>(`/api/workflow/${taskId}/requirements`, {
      method: "POST",
      body: JSON.stringify({ requirements }),
    });
  }

  submitReview(taskId: string, input: SubmitReviewInput) {
    return this.request<WorkflowSnapshot>(`/api/workflow/${taskId}/review`, {
      method: "POST",
      body: JSON.stringify({ review_type: input.type, status: input.decision, feedback: input.feedback }),
    });
  }

  getWorkflow(taskId: string) {
    return this.request<WorkflowSnapshot>(`/api/workflow/${taskId}`);
  }

  deleteTask(taskId: string) {
    return this.request<void>(`/api/workflow/${taskId}`, { method: "DELETE" });
  }

  listProjects() {
    return this.request<ProjectSummary[]>("/api/projects");
  }

  listSessions() {
    return this.request<SessionSummary[]>("/api/sessions");
  }

  listArtifacts() {
    return this.request<ArtifactEntry[]>("/api/artifacts");
  }
}

const engine = new MockWorkflowEngine(typeof window !== "undefined");

const realClient: ApiClient = {
  startWorkflow: (i) => engine.startWorkflow(i),
  submitRequirements: (id, r) => engine.submitRequirements(id, r),
  submitReview: (id, i) => engine.submitReview(id, i),
  getWorkflow: (id) => engine.getWorkflow(id),
  deleteTask: (id) => engine.deleteTask(id),
  listProjects: async () => engine.listProjects(),
  listSessions: async () => engine.listSessions(),
  listArtifacts: async () => engine.listArtifacts(),
};

function createClient(): ApiClient {
  const apiUrl = process.env.NEXT_PUBLIC_API_URL;
  if (apiUrl) return new HttpApiClient(apiUrl);
  return realClient;
}

export const api: ApiClient = createClient();
