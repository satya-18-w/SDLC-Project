# Frontend Implementation Plan — VelaFlow UI

Branch: `feature/advanced-sdlc`
Companion to [`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md) (backend) and
[`API.md`](API.md) (API contract).

## Goal

Turn the existing, feature-rich but mock-first Next.js UI into a real client of
the FastAPI backend while preserving the rich workflow/agent UI and keeping the
in-browser mock as a dev fallback.

## Current state (audited)

- Complete UI: login/signup shell, dashboard, project detail, artifacts center,
  sessions, settings, docs; rich workflow timeline, review cards, agent activity.
- `services/api.ts` exposes an `ApiClient` interface with an `HttpApiClient`
  (real) and a `MockWorkflowEngine` (browser, default).
- **Problems:**
  1. `HttpApiClient` hits `/api/workflow/start`, `/api/projects`,
     `/api/sessions`, `/api/artifacts` — **these routes do not exist** on the
     backend (real prefix is `/api/v1`, workflow routes are
     `/api/v1/workflow/...`, and list/artifact routes are not implemented).
  2. Response shape mismatch: backend returns `SDLCResponse`
     `{status, message, task_id, state}` where `state` mirrors `SDLCState`;
     the UI expects a `WorkflowSnapshot`. No adapter exists.
  3. No auth, GitHub integration, or SSE streaming wired to the backend.
- Data model already mirrors the backend (node ids, stage keys, review types).

## Plan (phases, each leaves the app runnable with mock)

### Phase F1 — API contract adapter
- Rewrite `HttpApiClient` to call the real routes:
  - `POST /api/v1/workflow/start`
  - `POST /api/v1/workflow/{id}/requirements`
  - `POST /api/v1/workflow/{id}/review`
  - `GET /api/v1/workflow/{id}`
  - `DELETE /api/v1/workflow/{id}`
  - `GET /api/v1/workflow/{id}/artifacts/{artifact}` (download)
  - `GET /api/v1/me` (auth profile)
- Add helpers `buildWorkflowSnapshot(state)` and `stateToSnapshot()` that map
  backend `SDLCState` → frontend `WorkflowSnapshot` (stages, nodes, reviews,
  artifacts). Put them in `services/backend-mapping.ts`.
- `ApiClient.start` remains the swap point: `NEXT_PUBLIC_API_URL` set ⇒ HTTP
  client; unset ⇒ mock engine.

### Phase F2 — Auth (FastAPI OAuth backend)
- `POST`-less: login is a redirect. Add an `auth` service:
  - `loginGoogle()` → redirect to `NEXT_PUBLIC_API_URL/auth/login`.
  - `getMe()` → `GET /api/v1/me` with `credentials: "include"`.
  - `logout()` → `POST /api/auth/logout`.
- Extend `SessionProvider`: boot-time fetch of `/api/v1/me` when a backend is
  configured; fall back to the existing mock session otherwise.
- Wire `HttpApiClient` requests with `credentials: "include"` to carry cookies.
- Landed route on `/dashboard`; unauth'd backend-API calls return 401 → prompt
  to sign in.

### Phase F3 — GitHub integration UI
- New `services/github.ts` calling backend integration routes
  (`.../integrations/github/{connect,repos,status}`).
- New `components/integrations/github-panel.tsx`: connect button (OAuth),
  repo picker, current connection status; shown in project context panel and
  "new project" when opted in.
- Start payload gains optional `githubRepo`; completion card surfaces
  `github_pr_url`.

### Phase F4 — SSE live progress
- New `hooks/use-workflow-stream.ts` using `EventSource` over
  `GET /api/v1/workflow/{id}/stream`; reconcile `node.start`/`node.done`/
  `agent.action` events into the `WorkflowSnapshot` optimistically.
- Keep the existing poll fallback in `use-workflow` when streaming is
  unavailable.

### Phase F5 — Artifacts + download wiring
- `ArtifactsPage` uses real download endpoints when backend is configured,
  falling back to in-browser `downloadText`.

### Phase F6 — Verification & cleanup
- Run `npm run build` (type check) and `npm run lint`.
- Update `README` with `NEXT_PUBLIC_API_URL` instructions.

## Definition of Done (cross-cutting)
- `npm run build` and `npm run lint` pass.
- With `NEXT_PUBLIC_API_URL` set, the UI points at real backend routes and
  carries session cookies; with it unset, the in-browser mock still works.
- New code is typed, reuses existing UI components, and adds no new runtime deps.