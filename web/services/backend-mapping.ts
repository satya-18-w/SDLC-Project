import type {
  AgentActivity,
  Artifact,
  ArtifactEntry,
  ProjectSummary,
  Review,
  ReviewType,
  SessionSummary,
  StageKey,
  WorkflowSnapshot,
  WorkflowStatus,
} from "@/types/workflow";
import { STAGE_ORDER, STAGE_LABEL, STAGE_SUBTITLE, STEPS, REVIEW_META } from "@/lib/workflow-definition";

/**
 * Maps backend SDLCState (src/sdlc/STATE/state.py) responses into the
 * frontend WorkflowSnapshot. The backend returns `SDLCResponse`:
 *
 *   { status, message, task_id, state }
 *
 * where `state` is a JSON-safe dict mirroring SDLCState (node keys match
 * constants in src/sdlc/utils/constants.py). This module is the single place
 * that knows about that shape so the rest of the UI stays mock-agnostic.
 */

export interface BackendSdlcState {
  next_node?: string;
  project_name?: string;
  requirements?: string[];
  user_stories?: unknown;
  user_stories_review_status?: string;
  user_stories_feedback?: string;
  design_documents?: unknown;
  design_documents_review_status?: string;
  design_documents_feedback?: string;
  code_generated?: string;
  code_review_comments?: string;
  code_review_status?: string;
  code_review_feedback?: string;
  security_recommendations?: string;
  security_review_status?: string;
  test_cases?: string;
  test_cases_review_status?: string;
  test_cases_review_feedback?: string;
  qa_testing_comments?: string;
  qa_testing_status?: string;
  qa_testing_feedback?: string;
  deployment_status?: string;
  deployment_feedback?: string;
  github_pr_url?: string;
  artifacts?: Record<string, string | null>;
  [key: string]: unknown;
}

export interface BackendSdlcResponse {
  status: string;
  message: string;
  task_id?: string;
  state?: BackendSdlcState;
  error?: string;
}

const GATE_TO_REVIEW: Partial<Record<string, ReviewType>> = {
  get_user_requirements: "requirements",
  review_user_stories: "user_stories",
  review_design_documents: "design",
  code_review: "code",
  security_review: "security",
  review_test_cases: "test_cases",
  qa_review: "qa",
};

/** Review gates in the backend in the order they appear. */
const BACKEND_NODE_ORDER: string[] = [
  "initialize_project",
  "get_user_requirements",
  "generate_user_stories",
  "review_user_stories",
  "revise_user_stories",
  "create_design_documents",
  "review_design_documents",
  "revise_design_documents",
  "generate_code",
  "code_review",
  "fix_code",
  "security_recommendations",
  "security_review",
  "fix_code_after_security_review",
  "write_test_cases",
  "review_test_cases",
  "revise_test_cases",
  "qa_testing",
  "qa_review",
  "deployment",
  "download_artifacts",
];

/** Map a backend node name to the frontend stage key it belongs to. */
function stageForNode(node: string): StageKey {
  if (node === "get_user_requirements" || node === "initialize_project") return "requirements";
  if (node === "generate_user_stories" || node === "review_user_stories" || node === "revise_user_stories") return "stories";
  if (node === "create_design_documents" || node === "review_design_documents" || node === "revise_design_documents") return "design";
  if (node === "generate_code" || node === "fix_code") return "code";
  if (node === "code_review") return "code_review";
  if (node === "security_recommendations" || node === "security_review" || node === "fix_code_after_security_review") return "security";
  if (node === "write_test_cases" || node === "review_test_cases" || node === "revise_test_cases" || node === "qa_testing" || node === "qa_review") return "qa";
  if (node === "deployment" || node === "download_artifacts") return "deploy";
  return "code";
}

function backendStatusToWorkflowStatus(state: BackendSdlcState, completed: boolean): WorkflowStatus {
  if (completed) return "complete";
  const next = state.next_node;
  if (next && GATE_TO_REVIEW[next]) return "awaiting_review";
  if (next === "__end__") return "complete";
  return "running";
}

function buildReviews(state: BackendSdlcState, awaitingNode?: string): Review[] {
  const reviews: Review[] = [];
  const push = (node: string, type: ReviewType, title: string, agent: string, awaiting: boolean, content: string) => {
    const statusKey =
      node === "code_review"
        ? "code_review_status"
        : node === "security_review"
          ? "security_review_status"
          : node === "review_user_stories"
            ? "user_stories_review_status"
            : node === "review_design_documents"
              ? "design_documents_review_status"
              : node === "review_test_cases"
                ? "test_cases_review_status"
                : "qa_testing_status";
    const feedbackKey =
      node === "code_review"
        ? "code_review_feedback"
        : node === "review_user_stories"
          ? "user_stories_feedback"
          : node === "review_design_documents"
            ? "design_documents_feedback"
            : node === "review_test_cases"
              ? "test_cases_review_feedback"
              : "qa_testing_feedback";
    const rawStatus = (state as Record<string, string>)[statusKey] ?? "";
    const decision = rawStatus === "feedback" ? "feedback" : rawStatus === "approved" ? "approved" : undefined;
    reviews.push({
      type,
      title,
      agent,
      summary: `The ${title.toLowerCase()} has been produced. Review the artifact below and approve to continue, or request changes to iterate.`,
      content: content || `# ${title}\n\n> Generated by the ${agent} agent.`,
      awaiting: awaiting && !decision,
      decision,
      feedback: (state as Record<string, string>)[feedbackKey] || undefined,
    });
  };

  // The requirements gate doesn't have a `*_review_status`/`*_feedback` pair
  // on the backend state the way every other gate does - it's submitted via
  // a dedicated `POST /requirements`, not `POST /review` - so it can't go
  // through the generic `push()` helper above, which assumes that shape.
  // Handled directly instead.
  const requirementsAwaiting = awaitingNode === "get_user_requirements";
  if (requirementsAwaiting || (state.requirements?.length ?? 0) > 0) {
    reviews.push({
      type: "requirements",
      title: "Requirements Generated",
      agent: "Planner",
      summary: "Review the captured requirements and approve to continue, or edit them to iterate.",
      content:
        (state.requirements ?? []).map((r) => `- ${r}`).join("\n") ||
        "# Requirements\n\n> None captured yet.",
      awaiting: requirementsAwaiting,
      decision: requirementsAwaiting ? undefined : "approved",
      feedback: undefined,
    });
  }

  const storyContent = state.user_stories
    ? JSON.stringify(state.user_stories, null, 2)
    : "";
  const design = state.design_documents as { functional?: string; technical?: string } | undefined;
  const designContent =
    design?.functional || design?.technical
      ? `# Functional Design\n\n${design.functional ?? ""}\n\n# Technical Design\n\n${design.technical ?? ""}`
      : "";

  push("review_user_stories", "user_stories", "User Stories Generated", "Story", awaitingNode === "review_user_stories", storyContent);
  push("review_design_documents", "design", "Design Documents Generated", "Design", awaitingNode === "review_design_documents", designContent);
  push("code_review", "code", "Code Review Complete", "Review", awaitingNode === "code_review", state.code_generated ?? "");
  push("security_review", "security", "Security Review Complete", "Security", awaitingNode === "security_review", state.security_recommendations ?? "");
  push("review_test_cases", "test_cases", "Test Cases Generated", "QA", awaitingNode === "review_test_cases", state.test_cases ?? "");
  push("qa_review", "qa", "QA Testing Complete", "QA", awaitingNode === "qa_review", state.qa_testing_comments ?? "");

  return reviews.filter((r) => r.awaiting || r.decision);
}

function buildArtifacts(state: BackendSdlcState, taskId: string, projectName: string): Artifact[] {
  const raw = state.artifacts ?? {};
  return Object.entries(raw)
    .filter(([, path]) => Boolean(path))
    .map(([name, path]) => ({
      id: slugify(name),
      key: name,
      stage: "deploy" as StageKey,
      name: name.replace(/_/g, " "),
      filename: path ?? name,
      type: name.includes("Code") ? "code" : "markdown",
      language: name.includes("Code") ? "python" : undefined,
      content: "",
      bytes: 0,
      version: 1,
      status: "complete" as const,
      createdAt: Date.now(),
      updatedAt: Date.now(),
    }));
}

/** Compute which node is currently awaiting human input, if any. */
export function awaitingNodeFromState(state: BackendSdlcState): string | undefined {
  const next = state.next_node;
  return next && GATE_TO_REVIEW[next] ? next : undefined;
}

export function buildWorkflowSnapshot(
  response: BackendSdlcResponse,
  fallback: { createdAt?: number; description?: string } = {},
): WorkflowSnapshot {
  const state = response.state ?? {};
  const taskId = response.task_id ?? "unknown";
  const projectName = state.project_name ?? "Untitled Project";
  const completed = state.next_node === "__end__";
  const awaitingNode = awaitingNodeFromState(state);
  const status = backendStatusToWorkflowStatus(state, completed);

  const nodes = BACKEND_NODE_ORDER.map((id) => {
    const stage = stageForNode(id);
    const meta = STEPS[stage]?.find((s) => s.id === id);
    return {
      id: `${stage}:${id}`,
      label: meta?.label ?? id.replace(/_/g, " "),
      stage,
      agent: meta?.agent ?? "Planner",
      workingLabel: meta?.working ?? "Working…",
      status: "pending" as const,
    };
  });

  const currentIdx = awaitingNode ? BACKEND_NODE_ORDER.indexOf(awaitingNode) : completed ? -1 : 0;
  const stages = STAGE_ORDER.map((stage) => {
    const stageNodes = nodes.filter((n) => n.stage === stage);
    const idx = stageNodes.length ? BACKEND_NODE_ORDER.indexOf(stageNodes[0].id.split(":")[1]) : -1;
    const reached = idx >= 0 && (currentIdx === -1 || idx <= currentIdx);
    const done = reached && (completed || idx < currentIdx);
    return {
      key: stage,
      label: STAGE_LABEL[stage],
      subtitle: STAGE_SUBTITLE[stage],
      status: (done ? "complete" : reached ? "active" : "pending") as "complete" | "active" | "pending",
      nodes: stageNodes.map((n) => ({
        ...n,
        status: (done ? "complete" : n.id.endsWith(`:${awaitingNode ?? ""}`) ? "active" : "pending") as "complete" | "active" | "pending",
      })),
    };
  });

  const activity: AgentActivity[] = completed
    ? [
        {
          id: "act-done",
          agent: "Planner",
          role: "Orchestrates the pipeline",
          message: "Workflow complete — all artifacts generated",
          stage: "deploy",
          status: "done",
          timestamp: Date.now(),
        },
      ]
    : [];

  return {
    taskId,
    projectName,
    description: fallback.description ?? "",
    requirements: state.requirements ?? [],
    status,
    currentStage: completed ? "deploy" : (awaitingNode ? stageForNode(awaitingNode) : "requirements"),
    currentNodeId: awaitingNode ?? null,
    stages,
    reviews: buildReviews(state, awaitingNode),
    activity,
    artifacts: buildArtifacts(state, taskId, projectName),
    deploymentStatus: state.deployment_status,
    deploymentFeedback: state.deployment_feedback,
    githubPrUrl: state.github_pr_url,
    createdAt: fallback.createdAt ?? Date.now(),
    updatedAt: Date.now(),
  };
}

/** Map a backend SDLCState into the summary shapes used by the dashboard. */
export function toProjectSummary(response: BackendSdlcResponse): ProjectSummary {
  const state = response.state ?? {};
  const completed = state.next_node === "__end__";
  return {
    id: response.task_id ?? "unknown",
    name: state.project_name ?? "Untitled Project",
    description: "",
    status: backendStatusToWorkflowStatus(state, completed),
    stage: completed ? "deploy" : state.next_node ? stageForNode(state.next_node) : "requirements",
    createdAt: Date.now(),
    updatedAt: Date.now(),
    artifactCount: Object.keys(state.artifacts ?? {}).length,
  };
}

export function toSessionSummary(response: BackendSdlcResponse): SessionSummary {
  const state = response.state ?? {};
  const completed = state.next_node === "__end__";
  return {
    id: response.task_id ?? "unknown",
    taskId: response.task_id ?? "unknown",
    projectName: state.project_name ?? "Untitled Project",
    stage: completed ? "deploy" : state.next_node ? stageForNode(state.next_node) : "requirements",
    status: backendStatusToWorkflowStatus(state, completed),
    createdAt: Date.now(),
    updatedAt: Date.now(),
  };
}

export function toArtifactEntry(state: BackendSdlcState, taskId: string, projectName: string): ArtifactEntry[] {
  return buildArtifacts(state, taskId, projectName).map((a) => ({
    ...a,
    taskId,
    projectName,
    workflowStatus: "complete",
  }));
}

function slugify(input: string): string {
  return input
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

export { REVIEW_META };
