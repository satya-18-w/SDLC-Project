import type { ReviewType, StageKey, WorkflowNode, WorkflowStage } from "@/types/workflow";

/** Names of the eight high-level stages shown in the timeline. */
export const STAGE_ORDER: StageKey[] = [
  "requirements",
  "stories",
  "design",
  "code",
  "code_review",
  "security",
  "qa",
  "deploy",
];

export const STAGE_LABEL: Record<StageKey, string> = {
  requirements: "Requirements",
  stories: "User Stories",
  design: "Design",
  code: "Code Generation",
  code_review: "Code Review",
  security: "Security Review",
  qa: "QA & Testing",
  deploy: "Deployment",
};

export const STAGE_SUBTITLE: Record<StageKey, string> = {
  requirements: "Capture and validate the project brief",
  stories: "Break the brief into testable user stories",
  design: "Functional and technical design documents",
  code: "Generate application source code",
  code_review: "Automated code quality review",
  security: "Dependency and vulnerability scanning",
  qa: "Test cases, execution and QA review",
  deploy: "Ship and collect deployment reports",
};

export interface Step {
  id: string;
  label: string;
  agent: string;
  working: string;
  gate?: ReviewType;
}

export const STEPS: Record<StageKey, Step[]> = {
  requirements: [
    { id: "initialize_project", label: "Initialize project", agent: "Planner", working: "Setting up project context…", gate: "requirements" },
  ],
  stories: [
    { id: "generate_user_stories", label: "Generate user stories", agent: "Story", working: "Generating user stories…" },
    { id: "review_user_stories", label: "Review user stories", agent: "Review", working: "Waiting for your approval", gate: "user_stories" },
    { id: "revise_user_stories", label: "Revise user stories", agent: "Story", working: "Incorporating your feedback…" },
  ],
  design: [
    { id: "create_design_documents", label: "Create design documents", agent: "Design", working: "Drafting design documents…" },
    { id: "review_design_documents", label: "Review design", agent: "Review", working: "Waiting for your approval", gate: "design" },
    { id: "revise_design_documents", label: "Revise design", agent: "Design", working: "Revising the design…" },
  ],
  code: [
    { id: "generate_code", label: "Generate code", agent: "Code", working: "Implementing application code…" },
  ],
  code_review: [
    { id: "code_review", label: "Review code", agent: "Review", working: "Waiting for your approval", gate: "code" },
    { id: "fix_code", label: "Fix code", agent: "Code", working: "Addressing review comments…" },
  ],
  security: [
    { id: "security_recommendations", label: "Security analysis", agent: "Security", working: "Scanning dependencies…" },
    { id: "security_review", label: "Security review", agent: "Review", working: "Waiting for your approval", gate: "security" },
    { id: "fix_code_after_security_review", label: "Patch vulnerabilities", agent: "Code", working: "Patching vulnerabilities…" },
  ],
  qa: [
    { id: "write_test_cases", label: "Write test cases", agent: "QA", working: "Writing test cases…" },
    { id: "review_test_cases", label: "Review test cases", agent: "Review", working: "Waiting for your approval", gate: "test_cases" },
    { id: "revise_test_cases", label: "Revise test cases", agent: "QA", working: "Revising test cases…" },
    { id: "qa_testing", label: "Execute QA tests", agent: "QA", working: "Running test suite…" },
    { id: "qa_review", label: "QA review", agent: "Review", working: "Waiting for your approval", gate: "qa" },
  ],
  deploy: [
    { id: "deployment", label: "Deploy application", agent: "Deploy", working: "Provisioning environment…" },
    { id: "download_artifacts", label: "Collect artifacts", agent: "Planner", working: "Generating deliverables…" },
  ],
};

export interface ReviewMeta {
  type: ReviewType;
  title: string;
  agent: string;
}

export const REVIEW_META: Record<ReviewType, ReviewMeta> = {
  requirements: { type: "requirements", title: "Requirements Generated", agent: "Planner" },
  user_stories: { type: "user_stories", title: "User Stories Generated", agent: "Story" },
  design: { type: "design", title: "Design Documents Generated", agent: "Design" },
  code: { type: "code", title: "Code Review Complete", agent: "Review" },
  security: { type: "security", title: "Security Review Complete", agent: "Security" },
  test_cases: { type: "test_cases", title: "Test Cases Generated", agent: "QA" },
  qa: { type: "qa", title: "QA Testing Complete", agent: "QA" },
};

export const AGENT_META: Record<string, { role: string; color: string }> = {
  Planner: { role: "Orchestrates the pipeline", color: "primary" },
  Story: { role: "Requirements & stories", color: "primary" },
  Design: { role: "Architecture & design", color: "primary" },
  Code: { role: "Implementation", color: "primary" },
  Review: { role: "Human-in-the-loop reviewer", color: "primary" },
  Security: { role: "Threat & dependency scanning", color: "primary" },
  QA: { role: "Testing & quality", color: "primary" },
  Deploy: { role: "Release & deployment", color: "primary" },
};

/** Expand the step map into a full stage tree with default "pending" statuses. */
export function buildStages(partial?: Partial<Record<StageKey, "pending" | "active" | "complete">>): WorkflowStage[] {
  return STAGE_ORDER.map((key) => ({
    key,
    label: STAGE_LABEL[key],
    subtitle: STAGE_SUBTITLE[key],
    status: partial?.[key] ?? "pending",
    nodes: STEPS[key].map((s): WorkflowNode => ({
      id: s.id,
      label: s.label,
      stage: key,
      agent: s.agent,
      workingLabel: s.working,
      status: "pending",
    })),
  }));
}

export function flattenSteps(): Step[] {
  return STAGE_ORDER.flatMap((key) => STEPS[key]);
}
