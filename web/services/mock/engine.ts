import type {
  AgentActivity,
  Artifact,
  ArtifactEntry,
  GeneratedFile,
  ProjectSummary,
  Review,
  ReviewType,
  SessionSummary,
  StageKey,
  StartWorkflowInput,
  SubmitReviewInput,
  WorkflowSnapshot,
  WorkflowStatus,
} from "@/types/workflow";
import {
  STAGE_LABEL,
  STAGE_ORDER,
  STAGE_SUBTITLE,
  STEPS,
  REVIEW_META,
  type Step,
} from "@/lib/workflow-definition";
import {
  buildArtifact,
  buildGeneratedFiles,
  requirementsMarkdown,
  requirementsSummary,
} from "./content";

/* ------------------------------------------------------------------ */
/* Internal engine state                                               */
/* ------------------------------------------------------------------ */

interface StepRun {
  id: string;
  status: "pending" | "active" | "complete" | "skipped";
  /** Offset (ms) from workflow.createdAt when the step started. */
  startAtOffset: number | null;
  duration: number;
  remaining: number;
}

interface StageRun {
  stage: StageKey;
  steps: StepRun[];
}

interface EngineWorkflow {
  taskId: string;
  projectName: string;
  description: string;
  requirements: string[];
  status: WorkflowStatus;
  createdAt: number;
  updatedAt: number;
  runs: StageRun[];
  reviews: Review[];
  activity: AgentActivity[];
  artifacts: Artifact[];
  files: GeneratedFile[];
  activitySeq: number;
  activeStepId: string | null;
  error?: string;
}

const rand = (min: number, max: number) => min + Math.random() * (max - min);

const STEP_DURATION: Record<string, [number, number]> = {
  initialize_project: [900, 1600],
  generate_user_stories: [1800, 3200],
  create_design_documents: [2200, 3600],
  generate_code: [2400, 4200],
  security_recommendations: [1600, 2800],
  write_test_cases: [1800, 3000],
  qa_testing: [2000, 3600],
  deployment: [2000, 3400],
  download_artifacts: [900, 1500],
  default: [1200, 2200],
};

function deriveRequirements(description: string): string[] {
  const lines = description
    .split("\n")
    .map((l) => l.replace(/^[-*\d.\s)]+/, "").trim())
    .filter((l) => l.length > 6 && l.length < 200);
  if (lines.length >= 2) return lines.slice(0, 12);
  return [
    "Admins can create and manage core entities",
    "Users can search, filter and view records",
    "Role-based access with authentication",
    "Audit logging for every mutation",
    "Operators can export reports",
  ];
}

function stepMeta(id: string): Step {
  for (const stage of STAGE_ORDER) {
    const found = STEPS[stage].find((s) => s.id === id);
    if (found) return found;
  }
  return { id, label: id, agent: "Planner", working: "Working…" };
}

function roleFor(agent: string): string {
  const roles: Record<string, string> = {
    Planner: "Orchestrates the pipeline",
    Story: "Requirements & stories",
    Design: "Architecture & design",
    Code: "Implementation",
    Review: "Human-in-the-loop reviewer",
    Security: "Threat & dependency scanning",
    QA: "Testing & quality",
    Deploy: "Release & deployment",
  };
  return roles[agent] ?? "Agent";
}

function pushActivity(wf: EngineWorkflow, partial: Omit<AgentActivity, "id" | "timestamp">) {
  wf.activity.push({
    ...partial,
    id: `act-${++wf.activitySeq}`,
    timestamp: Date.now(),
  });
  if (wf.activity.length > 200) wf.activity.splice(0, wf.activity.length - 200);
}

function newRun(stage: StageKey): StageRun {
  return {
    stage,
    steps: STEPS[stage].map((s) => ({
      id: s.id,
      status: "pending",
      startAtOffset: null,
      duration: 0,
      remaining: 0,
    })),
  };
}

/* ------------------------------------------------------------------ */
/* Simulation engine                                                   */
/* ------------------------------------------------------------------ */

export class MockWorkflowEngine {
  private store = new Map<string, EngineWorkflow>();

  constructor(private persistEnabled: boolean) {
    if (persistEnabled) this.hydrate();
  }

  async startWorkflow(input: StartWorkflowInput): Promise<WorkflowSnapshot> {
    const requirements = input.requirements?.length
      ? input.requirements
      : deriveRequirements(input.description);
    const taskId = `sdlc-${Math.random().toString(36).slice(2, 12)}`;
    const wf: EngineWorkflow = {
      taskId,
      projectName: input.projectName || "Untitled Project",
      description: input.description,
      requirements,
      status: "running",
      createdAt: Date.now(),
      updatedAt: Date.now(),
      runs: [newRun(STAGE_ORDER[0])],
      reviews: [],
      activity: [],
      artifacts: [],
      files: [],
      activitySeq: 0,
      activeStepId: null,
    };
    pushActivity(wf, {
      agent: "Planner",
      role: roleFor("Planner"),
      message: "Kicking off the SDLC workflow…",
      stage: "requirements",
      status: "working",
    });
    this.store.set(taskId, wf);
    return this.getWorkflow(taskId);
  }

  async submitRequirements(taskId: string, requirements: string[]): Promise<WorkflowSnapshot> {
    const wf = this.require(taskId);
    wf.requirements = requirements;
    const gate = wf.reviews.find((r) => r.type === "requirements" && r.awaiting);
    if (gate) {
      gate.awaiting = false;
      gate.decision = "approved";
      gate.resolvedAt = Date.now();
    }
    this.resolveGateRun(wf, "requirements", "approved");
    wf.status = "running";
    pushActivity(wf, {
      agent: "Planner",
      role: roleFor("Planner"),
      message: "Requirements confirmed — starting user stories",
      stage: "stories",
      status: "done",
    });
    this.persist();
    return this.getWorkflow(taskId);
  }

  async submitReview(
    taskId: string,
    input: SubmitReviewInput,
  ): Promise<WorkflowSnapshot> {
    const wf = this.require(taskId);
    const review = wf.reviews.find((r) => r.type === input.type && r.awaiting);
    if (!review) return this.getWorkflow(taskId);

    review.awaiting = false;
    review.decision = input.decision;
    review.feedback = input.feedback || undefined;
    review.resolvedAt = Date.now();
    if (input.content) review.content = input.content;

    const stage = this.gateStage(input.type);
    if (stage) {
      if (input.content) {
        const art = wf.artifacts.find((a) => a.id === stage);
        if (art) {
          art.content = input.content;
          art.updatedAt = Date.now();
        }
      }
      if (input.decision === "approved") {
        this.resolveGateRun(wf, stage, "approved");
        pushActivity(wf, {
          agent: "Review",
          role: roleFor("Review"),
          message: `${REVIEW_META[input.type].title} approved — continuing pipeline`,
          stage,
          status: "done",
        });
      } else {
        this.applyFeedback(wf, stage, input.type, input.feedback ?? "");
        pushActivity(wf, {
          agent: "Review",
          role: roleFor("Review"),
          message: `Feedback received — reworking ${STAGE_LABEL[stage]}`,
          stage,
          status: "working",
        });
      }
    }
    wf.status = "running";
    this.persist();
    return this.getWorkflow(taskId);
  }

  async getWorkflow(taskId: string): Promise<WorkflowSnapshot> {
    const wf = this.require(taskId);
    this.advance(wf);
    wf.updatedAt = Date.now();
    this.persist();
    return this.snapshot(wf);
  }

  async deleteTask(taskId: string): Promise<void> {
    this.store.delete(taskId);
    this.persist();
  }

  async listCodeFiles(taskId: string): Promise<GeneratedFile[]> {
    return this.require(taskId).files.map((f) => ({ ...f }));
  }

  async saveCodeFile(taskId: string, filename: string, content: string): Promise<GeneratedFile[]> {
    const wf = this.require(taskId);
    const file = wf.files.find((f) => f.name === filename);
    if (!file) throw new Error(`Unknown file: ${filename}`);
    file.content = content;
    this.persist();
    return wf.files.map((f) => ({ ...f }));
  }

  listProjects(): ProjectSummary[] {
    const projects: ProjectSummary[] = [];
    this.store.forEach((wf) => projects.push(this.toProject(wf)));
    return projects.sort((a, b) => b.updatedAt - a.updatedAt);
  }

  listSessions(): SessionSummary[] {
    const sessions: SessionSummary[] = [];
    this.store.forEach((wf) => {
      sessions.push({
        id: wf.taskId,
        taskId: wf.taskId,
        projectName: wf.projectName,
        stage: this.currentStageKey(wf),
        status: wf.status,
        createdAt: wf.createdAt,
        updatedAt: wf.updatedAt,
      });
    });
    return sessions.sort((a, b) => b.updatedAt - a.updatedAt);
  }

  listArtifacts(): ArtifactEntry[] {
    const entries: ArtifactEntry[] = [];
    this.store.forEach((wf) => {
      for (const art of wf.artifacts) {
        entries.push({
          ...art,
          taskId: wf.taskId,
          projectName: wf.projectName,
          workflowStatus: wf.status,
        });
      }
    });
    return entries.sort((a, b) => b.updatedAt - a.updatedAt);
  }

  /* -------------------------------------------------------------- */

  private require(taskId: string): EngineWorkflow {
    const wf = this.store.get(taskId);
    if (!wf) throw new Error(`Unknown task: ${taskId}`);
    return wf;
  }

  private currentStageKey(wf: EngineWorkflow): StageKey | null {
    return wf.runs[wf.runs.length - 1]?.stage ?? null;
  }

  /** Fresh read of the status flag so TS doesn't over-narrow it. */
  private isAwaiting(wf: EngineWorkflow): boolean {
    return wf.status === "awaiting_review";
  }

  private gateStage(type: ReviewType): StageKey | null {
    if (type === "test_cases" || type === "qa") return "qa";
    for (const [stage, gate] of Object.entries(GATE_AT_STAGE)) {
      if (gate === type) return stage as StageKey;
    }
    return null;
  }

  private versionOf(wf: EngineWorkflow, stage: StageKey): number {
    const art = wf.artifacts.find((a) => a.id === stage);
    return art ? art.version + 1 : 1;
  }

  private finalizeArtifact(wf: EngineWorkflow, stage: StageKey, version: number) {
    const existing = wf.artifacts.find((a) => a.id === stage);
    const built = buildArtifact(stage, wf.projectName, wf.taskId, version);
    if (existing) {
      existing.content = built.content;
      existing.bytes = built.bytes;
      existing.version = version;
      existing.updatedAt = Date.now();
    } else {
      wf.artifacts.push(built);
    }
    if (stage === "code") {
      wf.files = buildGeneratedFiles(wf.projectName, built.content);
    }
  }

  /** Mark a resolved gate's rework steps as skipped so we flow to the next stage. */
  private resolveGateRun(wf: EngineWorkflow, stage: StageKey, decision: "approved") {
    const run = wf.runs.find((r) => r.stage === stage);
    if (!run) return;
    const gateIdx = run.steps.findIndex((s) => stepMeta(s.id).gate && s.status === "complete");
    if (gateIdx === -1) return;
    // Skip pending steps until the next gate (the revision steps for this gate).
    for (let i = gateIdx + 1; i < run.steps.length; i++) {
      if (run.steps[i].status !== "pending") continue;
      if (stepMeta(run.steps[i].id).gate) break;
      run.steps[i].status = "skipped";
    }
  }

  /** Insert a rework pass immediately after the current gate. */
  private applyFeedback(wf: EngineWorkflow, stage: StageKey, type: ReviewType, feedback: string) {
    const run = wf.runs[wf.runs.length - 1];
    const stageSteps = STEPS[stage];
    const gateId = stageSteps.find((s) => s.gate)?.id;
    const gateIdx = run.steps.findIndex((s) => s.id === gateId && s.status === "complete");

    const rework: StepRun[] = [];
    const pushStep = (id: string) => {
      rework.push({
        id,
        status: "pending",
        startAtOffset: null,
        duration: 0,
        remaining: 0,
      });
    };

    if (stage === "code_review") {
      pushStep("fix_code");
      pushStep("generate_code");
      pushStep("code_review");
    } else if (stage === "security") {
      pushStep("fix_code_after_security_review");
      pushStep("generate_code");
      pushStep("security_recommendations");
      pushStep("security_review");
    } else if (type === "test_cases") {
      pushStep("revise_test_cases");
      pushStep("write_test_cases");
      pushStep("review_test_cases");
    } else if (type === "qa") {
      pushStep("qa_testing");
      pushStep("qa_review");
    } else {
      const revise = stageSteps.find((s) => s.id.startsWith("revise_"));
      if (revise) pushStep(revise.id);
      for (const s of stageSteps) {
        if (s.gate || s.id.startsWith("revise_")) continue;
        pushStep(s.id);
      }
      if (gateId) pushStep(gateId);
    }

    const insertAt = gateIdx === -1 ? run.steps.length : gateIdx + 1;
    run.steps.splice(insertAt, 0, ...rework);
  }

  private startStep(wf: EngineWorkflow, step: StepRun, stage: StageKey) {
    const meta = stepMeta(step.id);
    step.status = "active";
    step.startAtOffset = Date.now() - wf.createdAt;
    step.duration = Math.round(rand(...(STEP_DURATION[step.id] ?? STEP_DURATION.default)));
    step.remaining = step.duration;
    wf.activeStepId = step.id;

    if (meta.gate) {
      // Gate reached: publish the review card and pause execution.
      step.status = "complete";
      step.duration = 0;
      step.remaining = 0;
      this.raiseGate(wf, stage, meta.gate, step.id);
      return;
    }
    pushActivity(wf, {
      agent: meta.agent,
      role: roleFor(meta.agent),
      message: meta.working,
      stage,
      status: "working",
    });
  }

  private raiseGate(wf: EngineWorkflow, stage: StageKey, type: ReviewType, stepId: string) {
    wf.activeStepId = stepId;
    const meta = REVIEW_META[type];
    const content =
      type === "requirements"
        ? requirementsMarkdown(wf.projectName, wf.requirements)
        : (wf.artifacts.find((a) => a.id === stage)?.content ??
          `# ${meta.title}\n\n> Generated by the ${meta.agent} agent.`);
    const summary =
      type === "requirements"
        ? requirementsSummary(wf.projectName, wf.requirements)
        : `The ${meta.title.toLowerCase()} has been produced by the ${meta.agent} agent. Review the artifact below and approve to continue, or request changes to iterate.`;

    wf.reviews.push({ type, title: meta.title, agent: meta.agent, summary, content, awaiting: true });
    wf.status = "awaiting_review";
    pushActivity(wf, {
      agent: "Review",
      role: roleFor("Review"),
      message: `${meta.title} — awaiting your review`,
      stage,
      status: "waiting",
    });
  }

  private advance(wf: EngineWorkflow) {
    if (wf.status !== "running") return;
    let guard = 0;
    while (guard++ < 64) {
      const run = wf.runs[wf.runs.length - 1];
      const step = run?.steps.find((s) => s.status === "pending" || s.status === "active");
      if (!step) {
        if (!this.advanceStage(wf, run)) return;
        continue;
      }
      if (step.status === "pending") {
        this.startStep(wf, step, run.stage);
        if (this.isAwaiting(wf)) return;
        return; // long-running work step in flight
      }
      // active
      const elapsed = Date.now() - wf.createdAt - (step.startAtOffset ?? 0);
      step.remaining = Math.max(0, step.duration - elapsed);
      if (elapsed < step.duration) return;
      step.status = "complete";
      wf.activeStepId = null;
      const meta = stepMeta(step.id);
      if (!meta.gate) {
        pushActivity(wf, {
          agent: meta.agent,
          role: roleFor(meta.agent),
          message: `${meta.label} complete`,
          stage: run.stage,
          status: "done",
        });
        this.finalizeArtifact(wf, run.stage, this.versionOf(wf, run.stage));
      }
    }
  }

  /** Transition to the next stage, or finish the whole workflow. */
  private advanceStage(wf: EngineWorkflow, run: StageRun): boolean {
    const idx = STAGE_ORDER.indexOf(run.stage);
    if (idx === -1 || idx === STAGE_ORDER.length - 1) {
      wf.status = "complete";
      wf.activeStepId = null;
      pushActivity(wf, {
        agent: "Planner",
        role: roleFor("Planner"),
        message: "Workflow complete — all artifacts generated",
        stage: "deploy",
        status: "done",
      });
      return false;
    }
    wf.runs.push(newRun(STAGE_ORDER[idx + 1]));
    return true;
  }

  private toProject(wf: EngineWorkflow): ProjectSummary {
    return {
      id: wf.taskId,
      name: wf.projectName,
      description: wf.description,
      status: wf.status,
      stage: this.currentStageKey(wf),
      createdAt: wf.createdAt,
      updatedAt: wf.updatedAt,
      artifactCount: wf.artifacts.length,
    };
  }

  private snapshot(wf: EngineWorkflow): WorkflowSnapshot {
    return {
      taskId: wf.taskId,
      projectName: wf.projectName,
      description: wf.description,
      requirements: wf.requirements,
      status: wf.status,
      currentStage: this.currentStageKey(wf),
      currentNodeId: wf.activeStepId,
      stages: buildStagesSnapshot(wf),
      reviews: wf.reviews,
      activity: wf.activity,
      artifacts: wf.artifacts,
      createdAt: wf.createdAt,
      updatedAt: wf.updatedAt,
    };
  }

  private persist() {
    if (!this.persistEnabled) return;
    try {
      const payload: Record<string, unknown> = {};
      this.store.forEach((wf, key) => {
        payload[key] = serialize(wf);
      });
      localStorage.setItem("sdlc.mock.workflows", JSON.stringify(payload));
    } catch {
      /* storage unavailable */
    }
  }

  private hydrate() {
    try {
      const raw = localStorage.getItem("sdlc.mock.workflows");
      if (!raw) return;
      const payload = JSON.parse(raw) as Record<string, unknown>;
      for (const [key, value] of Object.entries(payload)) {
        this.store.set(key, hydrate(value as Record<string, unknown>));
      }
    } catch {
      /* ignore corrupt storage */
    }
  }
}

/* ------------------------------------------------------------------ */
/* Serialization helpers (preserve step pacing across reloads)        */
/* ------------------------------------------------------------------ */

function serialize(wf: EngineWorkflow): Record<string, unknown> {
  const now = Date.now();
  return {
    ...wf,
    runs: wf.runs.map((run) => ({
      ...run,
      steps: run.steps.map((s) => {
        if (s.status === "active") {
          const elapsed = now - wf.createdAt - (s.startAtOffset ?? 0);
          return { ...s, remaining: Math.max(0, s.duration - elapsed) };
        }
        return s;
      }),
    })),
  };
}

function hydrate(data: Record<string, unknown>): EngineWorkflow {
  const wf = { ...data } as unknown as EngineWorkflow;
  const now = Date.now();
  wf.runs = (data.runs as unknown as StageRun[]).map((run) => ({
    ...run,
    steps: run.steps.map((s) => {
      if (s.status === "active") {
        return { ...s, startAtOffset: now - wf.createdAt - (s.duration - s.remaining) };
      }
      return s;
    }),
  }));
  return wf;
}

/* ------------------------------------------------------------------ */
/* Snapshot stage builder                                              */
/* ------------------------------------------------------------------ */

function buildStagesSnapshot(wf: EngineWorkflow): WorkflowSnapshot["stages"] {
  return STAGE_ORDER.map((key) => {
    const runs = wf.runs.filter((r) => r.stage === key);
    const last = runs[runs.length - 1];
    const nodes = runs.flatMap((run) =>
      run.steps.map((s) => {
        const meta = stepMeta(s.id);
        return {
          id: `${key}:${s.id}`,
          label: meta.label,
          stage: key,
          agent: meta.agent,
          workingLabel: meta.working,
          status: s.status,
        };
      }),
    );
    let status: "pending" | "active" | "complete";
    if (!last) {
      status = "pending";
    } else if (last.steps.some((s) => s.status === "active" || s.status === "pending")) {
      status = "active";
    } else if (last.steps.every((s) => s.status === "complete" || s.status === "skipped")) {
      status = "complete";
    } else {
      status = "active";
    }
    return {
      key,
      label: STAGE_LABEL[key],
      subtitle: STAGE_SUBTITLE[key],
      status,
      nodes,
    };
  });
}

const GATE_AT_STAGE: Partial<Record<StageKey, ReviewType>> = {
  requirements: "requirements",
  stories: "user_stories",
  design: "design",
  code_review: "code",
  security: "security",
};
