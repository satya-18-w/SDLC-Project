# SDLC Automation Platform — Implementation Plan (Advanced Features)

Branch: `feature/advanced-sdlc`
Baseline: `main` (pre-alpha per `AUDIT_REPORT.md`, several audit bugs since fixed).

This plan is the step-by-step implementation companion to
[`BLUEPRINT.md`](BLUEPRINT.md). It is divided into **Phases of work**, each with
explicit tasks and a Definition of Done (DoD). Commits are made after each phase.

---

## Conventions

- Every phase must leave the app runnable with `MOCK_LLM=1` (no external API).
- New code is typed; nodes depend on abstracts where a provider can vary.
- `logs/` and any generated artifacts are git-ignored.
- A single source of truth in `src/sdlc/utils/constants.py` is preserved; new
  keys are added there, not inlined.

---

## Phase 1 — Stabilize the Core (`phase/1-core`)

Objective: make the SDLC graph complete and correct end-to-end before layering
new features.

### Tasks
1. **Fix graph correctness**
   - Confirm `graph_builder.py` wiring (nodes/edges/routers/`interrupt_before`).
   - Confirm `qa_review_router` + all review routers exist and are registered.
   - Add a compile-time self-check that every router referenced by a
     `add_conditional_edge` exists on its node.
2. **Complete stub nodes** (real, bounded, deterministic revise loops):
   - `review_user_stories`, `revise_user_stories`
   - `review_design_documents`, `revise_design_documents`
   - `code_review`, `fix_code`
   - `security_review`, `fix_code_after_security_review`
   - `review_test_cases`, `revise_test_cases`
   - `qa_review`
   Each `revise_*`/`fix_*` node records feedback into state and sets the
   regeneration path so `generate_*` consumes it. Add `max_revisions` guardrail
   (default 3) so loops terminate.
3. **State contract hardening** — ensure `SDLCState` keys match `REGION_FIELDS`
   in `constants.py`; add helper `new_state(state, **updates)`.
4. **thread_id keying** — make `thread_id` = user-scoped `task_id`; executor +
   store share one canonical key helper.
5. **Dependency manifest** — add `requirements.txt` (or `pyproject.toml`) with
   pinned deps; git-ignore `requirements.lock` if generated.
6. **Test scaffolding** — pytest config; smoke test that builds the graph and
   runs an end-to-end mock-SDLC run; unit test for state (de)serialization.

### Definition of Done
- `python -c "import src.sdlc; ..."` and a smoke run complete with `MOCK_LLM=1`.
- All stub nodes either do real work or are explicitly documented as pass-through
  review gates with a bound loop.
- `pytest` passes a graph-build + mock-run test.
- Commit: `Phase 1 core scaffolding`.

---

## Phase 2 — GitHub MCP (phase/2-github)

Objective: connect a GitHub account, work on a selected repo, publish a PR.

### Tasks
1. Add `src/sdlc/mcp/` — client, server registry, GitHub server.
2. Add `GitHubPublishAgent` and a terminal node that writes files to the checked
   out branch, commits, and opens a draft PR.
3. Encrypted token storage in DB (see Phase 5 for real secrets; Phase 2 can use
   a placeholder `Encryptor`).
4. Routes: `POST /integrations/github/connect`, `GET /integrations/github/repos`,
   `GET .../status`, `DELETE ...`.
5. In flow: accept `github_repo` on `/start`; inject repo context into codegen;
   final `deployment` node reports `github_pr_url`.

### Definition of Done
- MCP client can list repos (mock transport in tests).
- A completed run publishes a draft PR with artifacts as the PR body.
- Commit: `Phase 2 GitHub MCP`.

---

## Phase 3 — Deep Agents + Docker Sandbox (phase/3-agents)

Objective: run generated code/tests for real and promote nodes to supervisors.

### Tasks
1. Add `src/sdlc/sandbox/` — `docker.py` (resource-limited run), `images.py`,
   `results.py`.
2. Wire `qa_testing` to execute real `pytest` and parse results (junit).
3. Refactor review nodes into lightweight supervisors/role agents with a tool
   allowlist; keep node boundaries/edges/interrupts.
4. Add revision/token budgets.

### Definition of Done
- `sandbox.run` unit-tested (skipped if daemon unavailable).
- QA node returns real pass/fail from an executed suite.
- `pytest` green.

---

## Phase 4 — Memory (phase/4-memory)

Objective: short-term Redis checkpoints + long-term Postgres/pgvector.

### Tasks
1. Migrations: `projects`, `memory_facts` (embedding vector).
2. Short-term: connect Redis `StateStore` to real checkpoints keyed by thread_id.
3. Long-term: `MemoryStore` write/ro retrieve; inject `CONTEXT_FACTS` into node
   prompts via prompt builder.
4. Resume endpoint.

### Definition of Done
- Resume restores graph state.
- A node prompt contains retrieved facts.
- Tests green.

---

## Phase 5 — Frontend (phase/5-frontend)

Objective: usable Next.js UI (login, dashboard, progress, review).

### Tasks
1. API client + session cookie handling.
2. Login page (Google), dashboard, project detail with SSE progress.
3. Review/feedback UI at each gate; artifact download.

### Definition of Done
- Sign in, start run, review, publish — all from the UI.

---

## Phase 6 — Hardening & Observability (phase/6

/6-hardening)

### Tasks
1. Tests across phases; CI (GitHub Actions); Dockerfile.
2. OTel + Langfuse tracing.
3. Rate limiting, cost budgets, encrypted secrets, audit log.

### Definition of Done
- CI green; secrets encrypted; traces emitted; audit log captured.