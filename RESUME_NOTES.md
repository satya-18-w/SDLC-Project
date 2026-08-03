# Resume Bullet Points — AI-Powered SDLC Automation Platform

## Senior / Lead AI Engineer (strongest)

- Architected an AI-powered **Software Development Lifecycle (SDLC) automation platform** using **FastAPI + LangGraph**, automating a 20-node workflow across requirements → user stories → design → code generation → code/security review → test generation → QA → deployment → artifact delivery, with human-in-the-loop gates at each review step.
- Designed a hybrid **multi-LLM provider layer** (Gemini, Groq, Mock) with a factory pattern, enabling hot-swappable LLM backends and offline `MOCK_LLM=1` execution for CI and demos.
- Built a **persistence architecture** with a `StateStore` abstraction (Upstash Redis backend + in-memory fallback), JSON-safe Pydantic state (de)serialization, and LangGraph `MemorySaver` checkpoints enabling **mid-workflow resume and state recovery**.
- Implemented **human-in-the-loop orchestration** using LangGraph `interrupt_before` gates + conditional routers (`APPROVED`/`FEEDBACK`) so reviewers approve or iterate on stories, designs, code, tests, and QA while the graph auto-routes through revise loops.
- Designed and documented a **6-phase production roadmap** (core stabilization, GitHub MCP, deep sub-agents, Docker sandboxing, Postgres/pgvector memory, observability) with per-phase Definition-of-Done, delivering a complete architecture/design doc set.

## Full-Stack / Backend Engineer (system design focus)

- Engineered a **RESTful FastAPI backend** (`/api/v1`) for workflow start, requirements submission, review decisions, status, and artifact download with dependency injection, CORS, centralized exception handling, and health/liveness endpoints.
- Refactored a fat monolithic node into **cohesive, typed node modules** (`requirements`, `design_document`, `coding`, `markdown`) plus a single-source-of-truth constants module, eliminating cascading state-key typos and runtime graph errors.
- Standardized cross-node **structured output** with Pydantic models (`UserStory`, `DesignDocument`) and a custom JSON encoder for safe serialization to Redis.
- Wrote an **engineering audit** that triaged critical/high/medium defects across the graph, state, persistence, and API layers, and converted findings into an actionable, phase-wise refactor plan.

## Deep Agents / Advanced Features (high-demand skills)

- **Deep agent design:** architecting each SDLC node as a **supervisor with specialized sub-agents** (Review, Fix, TestAuthor, Security, QA, Deploy) sharing a whitelisted tool registry and iteration guardrails (`max_revisions`, token/cost budgets).
- **GitHub MCP integration:** connecting to the **GitHub MCP server** to let users link a repo, injecting repository context into code-gen, and a `GitHubPublishAgent` that commits to a task branch and opens a **draft PR** embedding SDLC artifacts.
- **Sandboxing:** designed **Docker-based** isolated execution (memory/CPU caps, `--network=none`, read-only FS) to actually run generated tests and static security scans instead of LLM simulation.
- **Memory systems:** two-tier memory — **short-term** Redis checkpoints and **long-term** Postgres + pgvector embeddings with RAG retrieval injecting relevant facts into prompts for cross-project learning.

## Short skimmable version (top 3-4 lines)

- Built a 20-node **LangGraph + FastAPI** SDLC automation engine with multi-LLM support (Gemini/Groq/mock), Redis persistence, and human-in-the-loop review gates.
- Leading build-out of **deep sub-agents, GitHub MCP integration, Docker sandboxed test execution, and Postgres/pgvector memory**.
- Delivered a production engineering audit and a phased roadmap plus a full documentation suite (architecture, auth, MCP, sandbox, memory, API, security).