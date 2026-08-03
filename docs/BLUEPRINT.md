# SDLC Automation Platform — Feature Blueprint v2.0

> Additive feature plan layered on the existing FastAPI + LangGraph SDLC engine.
> Baseline reference: [`AUDIT_REPORT.md`](../AUDIT_REPORT.md).

## 1. Context

The current codebase implements a 20-node LangGraph SDLC workflow with a FastAPI
HTTP layer, an in-memory / Upstash-Redis `StateStore`, an LLM provider factory
(Gemini / Groq / Mock), and a default Next.js frontend. Several core
review/revise nodes are still `pass` stubs, so the engine is not end-to-end
complete.

This blueprint layers four feature pillars on top:

1. **Identity** — Google OAuth2/OIDC in FastAPI, user-scoped resources.
2. **GitHub MCP** — connect a repository, work on a branch, push / open a PR on completion.
3. **Deep Agents** — every node becomes an orchestrator of sub-agents with tools and a Docker sandbox.
4. **Memory** — short-term (Redis checkpoints per `thread_id`) and long-term (Postgres + pgvector) retrieval-augmented memory.

## 2. Decision Log

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Auth owner | FastAPI OAuth backend | Single auth boundary; Next.js stays a thin client; session cookie to frontend |
| Token strategy | JWT access + httpOnly refresh cookie | Simple, stateless, frontend-agnostic |
| Repo integration | GitHub MCP server (official MCP SDK) | Standard tool surface; agent-friendly; future MCP servers reusable |
| Output strategy | Branch + draft PR (not raw push) | Natural review gate; PR body embeds SDLC artifacts |
| Agent architecture | LangGraph subgraphs per node | Reuses existing graph runtime; per-node supervisor |
| Sandbox | Docker containers (resource-limited) | Local, portable; replaces simulated QA with real execution |
| Long-term memory | Postgres + pgvector | Embedding retrieval + relational metadata in one system |
| Short-term memory | Existing Redis `StateStore` + `MemorySaver` | Already present; fix `thread_id` keying |
| Delivery | GitHub PR + Docker deploy target | Pushed repo is the artifact; deployment reuses CI |
| Observability | OpenTelemetry + LangSmith / Langfuse | Trace agent sub-graphs; structured logs keyed by `thread_id` |

## 3. Target Architecture

```mermaid
flowchart LR
    UI[Next.js frontend] -->|SSE / REST + cookie session| API[FastAPI API]
    API --> AUTH[OAuth2/OIDC module]
    API --> EXEC[GraphExecutor]
    EXEC --> GRAPH[LangGraph SDLC graph]
    GRAPH --> NODES[Deep Agent nodes]
    NODES --> SANDBOX[Docker sandbox]
    NODES --> GHMCP[GitHub MCP server]
    NODES --> LLM[LLM factory]
    EXEC --> REDIS[(Redis StateStore)]
    MEM[Memory service] --> PG[(Postgres + pgvector)]
    MEM --> REDIS
    GRAPH --> MEM
    GHMCP --> GIT[(GitHub repo)]
```

## 4. Feature Pillars

### 4.1 Identity (`AUTH.md`)
Google login redirect → PKCE/OIDC callback → JWT access + refresh cookie →
`require_user` dependency scoping every SDLC resource (`task_id` ↔ `user.sub`).

### 4.2 GitHub MCP (`GITHUB_MCP.md`)
MCP client to the GitHub MCP server. Connect repo, list / select repo, clone
context, and a final **GitHubPublishAgent** that stages files, sandbox-verifies,
commits to a `sdlc-<task_id>` branch and opens a draft PR with artifacts.

### 4.3 Deep Agents (`DEEP_AGENTS.md`)
Refactor each node into an agent node with a supervisor + role sub-agents
(Review / Fix / TestAuthor / Security / QAExec / Deploy). Tools are
namespace-whitelisted; sandboxed execution is the source of truth for QA.

### 4.4 Sandbox (`SANDBOX.md`)
Docker container abstraction (`--memory`, `--cpus`, `--network=none`,
`--read-only`, scoped bind-mount). Runs generated tests for real; feeds exit
code / stdout / stderr / traces back into graph state.

### 4.5 Memory (`MEMORY.md`)
- **Short-term:** Redis `StateStore` + LangGraph `MemorySaver` keyed on a real
  `thread_id`; live workflow state + checkpoints + resume.
- **Long-term:** `memory_facts` table with a `vector` embedding; node start
  performs retrieval and injects project / user lessons into prompts.

## 5. Additional Capabilities (beyond the four pillars)

| Capability | Value |
|------------|-------|
| SDLC-as-an-MCP-server | Other agents can call `sdlc.start` / `sdlc.review` |
| SSE streaming progress | Live node / progress events instead of a single status |
| Observability (OTel + Langfuse) | Trace sub-agents; log with `thread_id` |
| Audit log | Immutable append-only record of review decisions + pushes |
| Rate limiting + cost control | Per-user LLM budget; max revise iterations |
| CI gate sync | GitHub Actions `check_suite` events feed QA back into the graph |
| Prompt registry (versioned) | Store / version / A-B prompts in DB |
| Deployment targets | Vercel / GKE via the pushed repository |
| Plugin / template registry | Declarative SDLC node definitions |
| Encrypted secrets store | Repo tokens + API keys out of `.env` |

## 6. Delivery Phases

See [`ROADMAP.md`](ROADMAP.md) for the full phase-by-phase plan. Summary:

1. **Foundation** — finish stub nodes, fix `thread_id`, users schema + FastAPI OAuth, Postgres / vector scaffolding, Docker sandbox util. Runs with `MOCK_LLM=1`.
2. **GitHub MCP** — connect / publish node replaces simulated deployment.
3. **Deep Agents** — sub-agent refactor + real sandboxed execution in QA / Security.
4. **Memory** — short + long-term wired into prompts and resume.
5. **Frontend** — login, dashboard, SSE progress, artifact download.
6. **Hardening** — tests, OTel, rate limits, encryption, Dockerfile / CI.
