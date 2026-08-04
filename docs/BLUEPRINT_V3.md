# SDLC Automation Platform — Feature Blueprint v3.0

> Planning only — no implementation yet. Layered on top of the completed v2.0
> blueprint ([`BLUEPRINT.md`](BLUEPRINT.md), [`ROADMAP.md`](ROADMAP.md),
> Phases 1-6, all delivered). Read those first; this doc assumes identity,
> GitHub MCP, the Docker sandbox, memory, and hardening already exist.

## 1. Context

v2.0 made the platform *work end-to-end for one person, one repo, one
language*: sign in, describe a Python project, review at six gates, get a
draft PR on GitHub. What it doesn't do yet:

- Talk to anything except GitHub (no ticketing, chat, cloud, or database
  connectors).
- Generate anything except a Python/FastAPI-shaped project.
- Actually deploy anywhere — "deployment" today means "open a PR."
- Support more than one person per project, or notify anyone who isn't
  actively watching the dashboard.
- Offer any non-browser way in (no CLI, no API keys, no webhooks).
- Meet enterprise requirements (SSO, data retention, exportable audit trail).

v3.0 groups the next round of work into five pillars, each independently
shippable and roughly ordered by value-to-effort. None of this is committed
scope — it's a menu. Section 6 asks the sequencing/priority questions this
plan can't answer on its own.

## 2. Feature Pillars

### 2.1 Connector & MCP expansion

The existing `src/sdlc/mcp/` (client, registry, fake transport) is already a
generic "MCP server + tool allowlist" pattern, built once for GitHub in
Phase 2. It generalizes directly:

| Connector | What it adds | Real MCP server available? |
|---|---|---|
| **Linear / Jira** | Push generated user stories as real tickets; pull existing tickets in as requirements input — closes the loop between "AI wrote stories" and "the team's actual backlog." | Yes (both have official/community MCP servers) |
| **Slack** | Post to a channel when a gate needs review, and a summary + PR link on completion. Today the only way to know a gate is waiting is to have the dashboard open. | Yes (`@modelcontextprotocol/server-slack`) |
| **Postgres / MySQL (read-only introspection)** | `generate_code` can target an *existing* schema instead of inventing tables from scratch — unlocks brownfield use, not just greenfield demos. | Yes (`@modelcontextprotocol/server-postgres`) |
| **Filesystem / local repo import** | Start a run against an uploaded or locally-mounted existing codebase instead of always starting blank. | Yes (`@modelcontextprotocol/server-filesystem`) |
| **Web search** (Exa/Tavily/Brave) | Design/security nodes can look up current library docs or CVEs instead of relying only on training data. | Yes |

Mechanically, each is: a `ServerConfig` entry in `mcp/registry.py`, a tool
allowlist, a fake transport for offline dev (same `MOCK_*` convention as
`MOCK_GITHUB_MCP`), and a call site in the relevant node. The pattern is
proven; this is mostly repetition plus per-connector UI (a connect panel per
integration, extending `components/integrations/`).

### 2.2 Real deployment targets

`deployment` today either simulates (MockLLM text) or opens a GitHub draft
PR. Neither produces a *running* application. Candidates, roughly in order
of integration simplicity:

- **Vercel / Railway / Fly.io** — all have simple deploy APIs or CLIs;
  natural fit for the generated FastAPI/Next.js shape.
- **AWS (ECS/App Runner) / GCP (Cloud Run)** — heavier, needs IAM/credential
  handling, but matches "enterprise" expectations.
- A `deploy_target` selection at project-start time (mirrors the existing
  `github_repo` optional field), with the sandbox's already-built container
  image as the deploy artifact where applicable.

### 2.3 Collaboration & notifications

- **Multi-user projects**: today `task_id` is `owner_sub`-scoped 1:1 —
  nobody but the starter can see or review a run. Add a `ProjectMember`
  model (owner + collaborators, reuses the existing `User`/`OAuthAccount`
  tables) and extend ownership checks from "exact match" to "is a member."
- **Multiple reviewers per gate**: currently first-approve-wins; no
  assignment, no discussion. Add reviewer assignment + comment threads on
  review gates.
- **Webhooks**: outbound POST on workflow events (started, gate reached,
  completed, failed) — the audit log (Phase 6) already captures these
  events; this is a delivery mechanism on top, not new instrumentation.
- **Email notifications**: "your review is needed" / "run complete" via a
  transactional provider (Resend/SES) — same trigger points as webhooks.

### 2.4 CLI & public API

- Auth today is cookie-only (`require_user` reads a session cookie) — fine
  for a browser, unusable from a script or CI job. Add an API-key auth path
  (`Authorization: Bearer sdlc_...`) alongside cookies, scoped per-user like
  GitHub PATs.
- A thin `sdlc` CLI (Python, calls the same REST API) for `sdlc start`,
  `sdlc review <task_id> approve`, `sdlc status` — enables "run this as a CI
  step" and terminal-first workflows without touching the frontend.

### 2.5 Enterprise & analytics

- **SSO/SAML** beyond Google OAuth (Okta/Azure AD) — `AUTH/oauth.py`'s
  provider-per-client pattern (mirrors the Google/GitHub split already in
  the codebase) generalizes; the harder part is SAML's XML/assertion
  handling versus OAuth's simpler code exchange.
- **Data retention/export**: `SECURITY.md` §10 already names this as a gap
  ("artifact and memory retention policies for deletion on account
  closure") — never implemented. Needs a retention-policy config +
  scheduled purge job, and a "export my data" endpoint.
- **Usage analytics dashboard**: Phase 6 already tracks LLM usage
  (`GET /api/v1/usage`) and every review decision (audit log) — this pillar
  is mostly a frontend surface (success rate per gate, time-to-approve,
  cost trends over time) plus a couple of aggregation queries, not new
  backend instrumentation.
- **Multi-language codegen**: `generate_code`'s prompt is hardcoded to
  "Generate a complete Python project." Add a `tech_stack` field (Node/
  Express, Next.js, Django, Go, ...) threaded through design → codegen →
  test-generation prompts. Also unlocks better `sandbox.run` targeting
  (different base image per stack, not just `python:3.12-slim`).
- **Multi-provider LLM**: `llm_factory.py`'s `ProviderName` is currently
  `Literal["gemini", "groq"]` — adding OpenAI/Anthropic direct is the same
  shape as the existing two, plus per-node model selection (cheap/fast for
  QA summarization, strongest available for code generation) as a cost
  lever.

## 3. Target Architecture (delta from v2.0)

```mermaid
flowchart LR
    UI[Next.js frontend] --> API[FastAPI API]
    CLI[sdlc CLI] --> API
    WEBHOOK_OUT[Outbound webhooks] --> EXT[External systems]
    API --> AUTH[Session + API-key auth]
    API --> EXEC[GraphExecutor]
    EXEC --> GRAPH[LangGraph SDLC graph]
    GRAPH --> NODES[Nodes]
    NODES --> SANDBOX[Docker sandbox]
    NODES --> MCP[MCP registry]
    MCP --> GH[GitHub]
    MCP --> TICKET[Linear/Jira]
    MCP --> CHAT[Slack]
    MCP --> DB[(Target DB introspection)]
    MCP --> DEPLOY[Deploy targets]
    NODES --> LLM[Multi-provider LLM factory]
    EXEC --> AUDIT[(Audit log)] --> WEBHOOK_OUT
    EXEC --> ANALYTICS[Usage/analytics service]
```

Nothing here replaces v2.0's core (graph, sandbox, memory, GitHub MCP) — it
all plugs into the same `mcp/registry.py` / node / executor seams that
already exist.

## 4. Explicitly NOT in this plan

Consistent with how v2.0 scoped things down (Deep Agents supervisor rewrite,
pgvector index, real OTel collector all deferred) — kept out here on
purpose, not overlooked:

- The full Deep Agents multi-agent rewrite (still deferred from Phase 3).
- Fine-grained RBAC beyond "project member" (roles/permissions systems are
  their own project).
- A plugin marketplace / third-party-authored connectors (2.1's connectors
  are all first-party).
- Self-hosted/on-prem deployment story (assumes hosted Postgres/Redis
  throughout, same as today).

## 5. Suggested phase ordering (if pursued in this order)

| Phase | Scope | Why here |
|---|---|---|
| 7 | Connector expansion (§2.1): Slack + Linear/Jira first (highest UX payoff, reuse the MCP pattern directly) | Fastest to ship, most visible improvement to the human-in-the-loop pain point |
| 8 | Real deployment targets (§2.2) | Turns "generates a PR" into "generates a running app" — the biggest credibility gap today |
| 9 | Multi-language codegen + multi-provider LLM (from §2.5) | Removes the "Python-only" ceiling; needed before pillar 2.1's DB/filesystem connectors are broadly useful |
| 10 | Collaboration & notifications (§2.3) | Needs real users beyond a single owner to matter; natural after 7-9 prove the core loop for more project types |
| 11 | CLI & public API (§2.4) | Benefits from a stable, multi-connector, multi-language API surface first |
| 12 | Enterprise & analytics (§2.5 remainder) | Typically the last mile before selling to organizations rather than individuals |

## 6. Open questions (need your call before any of this becomes a real roadmap)

1. **Which connector first?** Slack and Linear/Jira are both cheap to build
   on the existing MCP pattern — pick by what you'd actually use.
2. **Which deploy target?** Vercel/Railway (simple, fast) vs. AWS/GCP
   (heavier, more "enterprise") changes Phase 8's shape a lot.
3. **Is multi-user/collaboration actually needed**, or is this staying a
   single-operator tool for now? Changes whether Phase 10 is worth doing at
   all.
4. **CLI vs. deeper frontend investment** — is a terminal/CI workflow a real
   use case, or should that effort go into frontend polish instead?
5. **Any enterprise pressure right now** (a specific customer asking for
   SSO/data retention), or is §2.5 purely speculative for later?

Once you've picked a direction, the next step (mirroring how v2.0 worked) is
turning the chosen pillar into a `ROADMAP_V3.md`-style Scope/DoD writeup and
a `phase/7-...` branch — same process as Phases 1-6, not a new process.

## 7. Concrete plan: the four `Settings > Integrations` cards

The frontend's Integrations tab (`app/(workspace)/settings/page.tsx`) already
promises four things beyond GitHub — Docker, Kubernetes, MCP Servers,
Observability — currently decorative (`available: true` just toasts "coming
soon"; the other two show a static "Planned" badge). This section makes each
one concrete, in the order that's actually worth building them.

### 7.1 Observability — build this first (cheapest, backend's ~90% done)

Phase 6 already built the *backend* half of this: OpenTelemetry spans on the
graph/sandbox/MCP layers (`src/sdlc/observability/tracing.py`), per-user-ish
LLM usage tracking (`GET /api/v1/usage`), and a full audit log
(`GET /api/v1/audit`). None of it has a frontend surface, and no real trace
collector has ever been connected — `OTEL_EXPORTER_OTLP_ENDPOINT` has sat
empty since Phase 6. This card is mostly "finish what's already built,"
not new architecture:

- **Backend**: none needed to ship a v1 — `/usage` and `/audit` already
  exist. Optional: a `GET /api/v1/observability/summary` that combines both
  plus per-gate timing (time-to-approve per review type) for a dashboard.
- **Frontend**: a real panel in Settings > Integrations (or its own
  `/observability` page) showing usage trends, recent audit events, and —
  if `OTEL_EXPORTER_OTLP_ENDPOINT` is set — a link out to wherever traces
  actually land (Honeycomb/Grafana Cloud/self-hosted Jaeger; the app itself
  doesn't need to render traces, just point at them).
- **Connector choice**: recommend **Honeycomb** or **Grafana Cloud** (both
  have generous free tiers and take OTLP directly, zero backend code
  change) over self-hosting Jaeger, unless there's a reason to keep
  everything local.

### 7.2 MCP Servers — build this second (highest leverage, reusable)

This card shouldn't be "one integration" — it should be a **generic MCP
connector framework**, because `src/sdlc/mcp/` already has everything needed
to generalize (registry + tool allowlist + fake-transport convention, built
once for GitHub in Phase 2, see `BLUEPRINT_V3.md` §2.1 above). Ship this
instead of hand-building N one-off cards:

- **Backend**: extend `mcp/registry.py` from a hardcoded `REGISTRY` dict to
  user-configurable entries (a `McpConnection` model: owner, server name,
  command/args or hosted URL, encrypted credentials via the existing
  `INFRA/encryption.py`). A generic `POST /api/v1/integrations/mcp` +
  `GET .../mcp` + `DELETE .../mcp/{id}` mirrors the GitHub integration
  routes' shape almost exactly.
- **Frontend**: a card per *connected* server (reusing `GithubPanel`'s
  connect/status/disconnect pattern) plus an "Add MCP server" flow with a
  short list of first-party-recommended servers to one-click-add:

  | Server | Adds | Priority |
  |---|---|---|
  | **Slack** (`@modelcontextprotocol/server-slack`) | Notify a channel when a gate needs review / on completion — closes the "have to keep the dashboard open" gap | High |
  | **Linear or Jira** (community MCP servers) | Push generated stories as real tickets; pull existing tickets as requirements input | High |
  | **Postgres** (`@modelcontextprotocol/server-postgres`, read-only) | `generate_code` targets an existing schema instead of inventing one — unlocks brownfield use | Medium |
  | **Filesystem** (`@modelcontextprotocol/server-filesystem`) | Import an existing local codebase as starting context | Medium |
  | **Brave Search / Exa** | Design/security nodes look up current docs/CVEs instead of relying on training data alone | Low-medium |

  Once the framework exists, adding a sixth or tenth server is a config
  entry, not a new pillar — which is the actual point of MCP as a protocol.

### 7.3 Docker — build this third (real deploy target #1)

Today's `deployment` node (Phase 2) only opens a GitHub PR; nothing ever
actually *runs*. The sandbox's container tooling
(`src/sdlc/sandbox/docker_sandbox.py`) already knows how to build/run
containers — this reuses that muscle for a real artifact instead of a
throwaway test run:

- Generate a `Dockerfile` for the produced project (stack-aware once §2.5's
  multi-language codegen lands; Python/FastAPI-only for a v1).
  `docker/sandbox.Dockerfile` in this repo is a decent template for the
  "vetted base image" pattern to copy.
  - Build the image, tag it, push to a registry the user connects (Docker
    Hub or GHCR — GHCR is one PAT away from already-connected GitHub).
  - Optionally `docker run` it locally as a smoke test before declaring
    deployment successful (mirrors `SANDBOX.md`'s isolation posture — no
    network, resource-capped — for a stranger's generated Dockerfile).
- **New audit event**: `docker_publish`, matching the `github_publish`
  pattern already in `src/sdlc/audit/service.py`.

### 7.4 Kubernetes — build this last (heaviest, depends on 7.3)

Doesn't make sense before Docker images exist to deploy. Once 7.3 ships:

- Generate a minimal Helm chart or plain manifests (Deployment + Service +
  Ingress) from the built image.
- Deploy via an uploaded kubeconfig (encrypted at rest, same pattern as
  every other credential in this app) and the official `kubernetes` Python
  client — no MCP server needed here, it's a direct SDK call like the
  Docker sandbox already is.
- This is the one place where "enterprise" pressure (§2.5) and this card
  overlap — a team with a real cluster is a very different user than a solo
  developer clicking through a demo, worth confirming there's real demand
  before investing here.

### 7.5 Suggested order

Supersedes §5's generic ordering for these four specifically:
**Observability → MCP Servers → Docker → Kubernetes** — cheapest and most
reusable first, heaviest and most dependent last. This doesn't replace
picking a pillar from §2/§6; it's the answer if "finish what the UI already
promises" is the pillar you pick.
