# API Contract

## 1. Conventions

- Base path: `/api/v1`
- All workflow routes require the session cookie (`Depends(require_user)`).
- Errors use FastAPI problem-style JSON: `{"detail": ...}` with the standard status codes.
- Long-running work returns immediately with a `task_id`; progress streams over SSE.

## 2. Authentication

| Method | Path | Body / Query | Response |
|--------|------|--------------|----------|
| GET | `/auth/login` | — | 302 → Google |
| GET | `/auth/callback` | `code`, `state` | 302 + session cookie |
| POST | `/auth/logout` | — | 204 |
| GET | `/api/v1/me` | — | `{sub, email, name, picture}` |

## 3. Workflow

| Method | Path | Body | Description |
|--------|------|------|-------------|
| POST | `/api/v1/workflow/start` | `{project_name, requirements?, github_repo?}` | Create `task_id`; halts at requirements interrupt |
| POST | `/api/v1/workflow/{task_id}/requirements` | `{requirements: [str]}` | Submit requirements |
| POST | `/api/v1/workflow/{task_id}/review` | `{review_type, status, feedback?}` | Approve / send feedback at a gate |
| POST | `/api/v1/workflow/{task_id}/resume` | `{as_node?}` | Resume from stored checkpoint |
| GET | `/api/v1/workflow/{task_id}` | — | Full current state |
| GET | `/api/v1/workflow/{task_id}/status` | — | Lightweight progress summary |
| GET | `/api/v1/workflow/{task_id}/stream` | — | SSE progress events |
| GET | `/api/v1/workflow/{task_id}/artifacts/{artifact}` | — | Download artifact file |
| DELETE | `/api/v1/workflow/{task_id}` | — | Delete task + artifacts |

`review_type` values: `review_user_stories`, `review_design_documents`,
`review_code`, `review_security_recommendations`, `review_test_cases`,
`review_qa_testing`.

## 4. GitHub Integration

| Method | Path | Body | Description |
|--------|------|------|-------------|
| POST | `/api/v1/integrations/github/connect` | `{code}` | Exchange GitHub OAuth code |
| GET | `/api/v1/integrations/github/repos` | — | List repos via GitHub MCP |
| GET | `/api/v1/integrations/github/status` | — | Connection + scope status |
| DELETE | `/api/v1/integrations/github` | — | Revoke connection |

## 5. SSE Events

`GET /api/v1/workflow/{task_id}/stream` emits `text/event-stream`:

```
event: node.start
data: {"node":"generate_code","started_at":"..."}

event: node.done
data: {"node":"generate_code","status":"ok","duration_ms":3120}

event: agent.action
data: {"node":"generate_code","agent":"FixAgent","action":"exec","tool":"sandbox","status":"ok"}

event: interrupt
data: {"gate":"review_code","task_id":"sdlc-...","waiting":"human"}

event: state.update
data: {"keys":["code_generated","code_review_comments"]}

event: done
data: {"task_id":"sdlc-...","state":"completed","github_pr_url":"https://..."}
```

Events are published by the job runner subscribing to graph stream updates and
agent action hooks; heartbeat every 15s to keep connections alive.

## 6. State Shape (summary)

The `SDLCResponse.state` mirrors `SDLCState` serialized via `state_to_dict`
(see `ARCHITECTURE.md`). Key additions for new features:

- `github_pr_url: str | None`
- `sandbox_results: {gate: SandboxResult}`
- `memory: {facts_retrieved: int}` (debug)

## 7. Errors

| Status | Meaning |
|--------|---------|
| 400 | Invalid review type / status / feedback required |
| 401 | Missing or expired session |
| 403 | Resource owned by another user |
| 404 | Unknown `task_id` / artifact |
| 409 | Invalid resume transition (no pending interrupt) |
| 422 | Validation failure |
| 503 | Sandbox / GitHub / LLM temporarily unavailable |
