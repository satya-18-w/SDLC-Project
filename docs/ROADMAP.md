# Roadmap

Phased plan. Each phase lists scope and a **Definition of Done (DoD)**. Phases are
sequenced so each stays runnable with `MOCK_LLM=1`.

## Phase 1 — Foundation

**Scope**
- Complete the stub nodes: `review_user_stories`, `revise_user_stories`,
  `review_design_documents`, `revise_design_documents`, `code_review`,
  `fix_code`, `security_review`, `fix_code_after_security_review`,
  `review_test_cases`, `revise_test_cases`, `qa_review`.
- Unify `thread_id` naming and user-namespace the store keys.
- `users`, `sessions`, `oauth_accounts` schemas + FastAPI Google OAuth
  (`AUTH.md`).
- Postgres + pgvector scaffolding; `memory_facts` migration.
- Docker sandbox util with resource limits (`SANDBOX.md`).
- Dependency manifest (`requirements.txt` / `pyproject.toml`).

**DoD**
- End-to-end run with `MOCK_LLM=1`; all nodes produce real state transitions.
- `POST /auth/login` + `/auth/callback` issued working sessions locally.
- `sandbox.run(...)` executes a hello-world script and returns results.
- Migration applies cleanly against a fresh Postgres.

## Phase 2 — GitHub MCP

**Scope**
- MCP client + GitHub MCP server wiring (`GITHUB_MCP.md`).
- `POST /integrations/github` connect + repo picker endpoints.
- Repo context clone used by codegen.
- `GitHubPublishAgent` node: stage files, sandbox verify, commit to
  `sdlc-<task_id>`, open draft PR with artifacts.

**DoD**
- Connect a GitHub account, select a repo, and publish a completed SDLC run as a
  draft PR whose body contains design / tests / security report.
- Deployment node no longer simulates; it reports `github_pr_url`.

## Phase 3 — Deep Agents

**Scope**
- Node → supervisor + sub-agent refactor (`DEEP_AGENTS.md`).
- Tool registry with per-node allowlists; sandbox-backed exec tools.
- QA node runs generated tests in Docker; Security node runs scans.
- Iteration guardrails (max revisions, token budget).

**DoD**
- A `qa_testing` run executes the generated test suite in a container and writes
  pass/fail per case into state (no LLM simulation).
- Security review runs at least one real static scan tool in the sandbox.
- Revise loops terminate via guardrails, not `pass`.

## Phase 4 — Memory

**Scope**
- Short-term: fix `thread_id` keying; Redis checkpoint + resume (`MEMORY.md`).
- Long-term: `memory_facts` writes from each node; RAG retrieval injection at
  node start; cross-project user lessons.

**DoD**
- Resuming a `task_id` restores full graph state and injects relevant prior facts.
- A node prompt demonstrably includes retrieved long-term context.

## Phase 5 — Frontend

**Scope**
- Google sign-in page; dashboard of user projects / threads.
- Project detail with SSE progress stream (`API.md` events).
- GitHub connect modal + repo picker.
- Review / feedback UI per gate; artifact download.

**DoD**
- A user can sign in, start an SDLC run, approve / reject at each gate, and
  publish to GitHub entirely from the UI.

## Phase 6 — Hardening

**Scope**
- Tests (unit: state, graph, auth; integration: sandbox, MCP, memory).
- OpenTelemetry + LangSmith / Langfuse tracing.
- Rate limits, per-user cost budgets, encrypted secrets store.
- Audit log, Dockerfile, CI pipeline.

**DoD**
- CI green; secrets encrypted at rest; traced graph runs; audit log captured for
  every review decision and push.
