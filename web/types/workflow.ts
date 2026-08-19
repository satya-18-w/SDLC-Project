/**
 * Core domain types for the SDLC workflow.
 *
 * These mirror the backend LangGraph state (src/sdlc/STATE/state.py) and are
 * deliberately backend-agnostic so the service layer can be swapped between
 * the mock simulator and a real FastAPI client without UI changes.
 */

export type WorkflowStatus =
  | "idle"
  | "running"
  | "awaiting_review"
  | "complete"
  | "error";

export type StageKey =
  | "requirements"
  | "stories"
  | "design"
  | "code"
  | "code_review"
  | "security"
  | "qa"
  | "deploy";

export type NodeStatus = "pending" | "active" | "complete" | "skipped";

export type ReviewType =
  | "requirements"
  | "user_stories"
  | "design"
  | "code"
  | "security"
  | "test_cases"
  | "qa";

export type ReviewDecision = "approved" | "feedback";

export interface WorkflowNode {
  /** Stable node key, matches backend graph node names where possible. */
  id: string;
  label: string;
  stage: StageKey;
  agent: string;
  /** Human description shown while running. */
  workingLabel: string;
  status: NodeStatus;
}

export interface WorkflowStage {
  key: StageKey;
  label: string;
  subtitle: string;
  status: "pending" | "active" | "complete";
  nodes: WorkflowNode[];
}

export interface Review {
  type: ReviewType;
  title: string;
  agent: string;
  summary: string;
  /** Markdown artifact awaiting review. */
  content: string;
  /** True while this gate is awaiting human input. */
  awaiting: boolean;
  decision?: ReviewDecision;
  feedback?: string;
  resolvedAt?: number;
}

export interface AgentActivity {
  id: string;
  agent: string;
  role: string;
  message: string;
  stage: StageKey;
  status: "thinking" | "working" | "done" | "waiting" | "error";
  timestamp: number;
}

export type ArtifactType = "markdown" | "code" | "report";

export interface Artifact {
  id: string;
  /** Raw backend `state.artifacts` dict key (e.g. `"User_Stories"`) - what
   * `GET /workflow/{id}/artifacts/{key}` expects, distinct from the
   * human-readable `name` and the server-side `filename` path. */
  key: string;
  stage: StageKey;
  name: string;
  filename: string;
  type: ArtifactType;
  language?: string;
  content: string;
  bytes: number;
  version: number;
  status: "complete" | "draft";
  createdAt: number;
  updatedAt: number;
}

export interface WorkflowSnapshot {
  taskId: string;
  projectName: string;
  description: string;
  requirements: string[];
  status: WorkflowStatus;
  currentStage: StageKey | null;
  currentNodeId: string | null;
  stages: WorkflowStage[];
  reviews: Review[];
  activity: AgentActivity[];
  artifacts: Artifact[];
  deploymentStatus?: string;
  deploymentFeedback?: string;
  githubPrUrl?: string;
  createdAt: number;
  updatedAt: number;
}

export interface StartWorkflowInput {
  projectName: string;
  description: string;
  requirements?: string[];
  /** `owner/repo` to publish generated code to on deployment (optional). */
  githubRepo?: string;
}

export interface SubmitReviewInput {
  type: ReviewType;
  decision: ReviewDecision;
  feedback?: string;
  /** Optional edited artifact content to persist on approval. */
  content?: string;
}

export interface ProjectSummary {
  id: string;
  name: string;
  description: string;
  status: WorkflowStatus;
  stage: StageKey | null;
  createdAt: number;
  updatedAt: number;
  artifactCount: number;
}

export interface SessionSummary {
  id: string;
  taskId: string;
  projectName: string;
  stage: StageKey | null;
  status: WorkflowStatus;
  createdAt: number;
  updatedAt: number;
}

/** An artifact with enough context to be browsed across projects. */
export interface ArtifactEntry extends Artifact {
  taskId: string;
  projectName: string;
  workflowStatus: WorkflowStatus;
}

/** One file parsed out of the backend's `state.code_generated` "# FILE:"
 * blob (`GET`/`POST .../files`). `name` is a full relative path and may
 * contain `/` (e.g. "models/user.py"). */
export interface GeneratedFile {
  name: string;
  content: string;
}

export interface UserProfile {
  id: string;
  name: string;
  email: string;
  role: string;
  avatarInitials: string;
}
