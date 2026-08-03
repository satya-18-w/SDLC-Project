# SDLC Automation Platform

An AI-powered Software Development Lifecycle (SDLC) automation platform built with
**FastAPI** and **LangGraph**. It runs a human-in-the-loop workflow that takes a
project idea from requirements all the way to generated code, tests, a simulated
deployment, and downloadable artifacts.

## Workflow

```
Initialize Project
  → Get User Requirements
  → Generate User Stories → Review → (revise loop)
  → Create Design Documents → Review → (revise loop)
  → Generate Code → Code Review → (fix loop)
  → Security Review → (fix loop)
  → Generate Test Cases → Review → (revise loop)
  → QA Testing → QA Review
  → Deployment
  → Download Artifacts
```

Each `Review` step is a **human-in-the-loop gate**: the graph pauses (`interrupt_before`)
and waits for an `approved` / `feedback` decision from the API.

## Architecture

```
src/sdlc/
├── GRAPH/     graph_builder.py (StateGraph wiring), graph_executor.py (start/resume)
├── STATE/     state.py (SDLCState TypedDict + Pydantic sub-models + serializers)
├── NODES/     requirements_node, design_document_node, coding_node, markdown_node
├── LLMS/      gemini_llm, groq_llm, mock_llm, llm_factory
├── cache/     redis_cache.py (Redis store with in-memory fallback)
├── FORMAT/    request/response schemas
├── api/       FastAPI app, config, dependencies, routers
└── utils/     constants.py (single source of truth), Utility.py
```

- **State:** a typed `SDLCState` dict holds every stage's output. Pydantic models
  (`UserStoryList`, `DesignDocument`) serialize cleanly through the LangGraph
  checkpointer and Redis.
- **Persistence:** graph checkpoints use `MemorySaver`; workflow snapshots are saved
  to Upstash Redis (24h TTL) with an automatic in-memory fallback when Redis is absent.
- **LLMs:** provider-agnostic factory (`gemini`, `groq`) plus a `MockLLM` for offline
  development/testing.
- **Keys:** all state keys and node names live in `utils/constants.py` to avoid
  cross-module typos.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# configure (see .env.example)
cp .env.example .env
#   LLM_PROVIDER=groq
#   LLM_API_KEY=...
#   or MOCK_LLM=true for offline development
```

## Run

```bash
# start the API
uvicorn src.sdlc.api.main:app --reload --port 8000
# or MOCK_LLM=true uvicorn src.sdlc.api.main:app --reload --port 8000

# interactive docs: http://localhost:8000/docs
```

## API

| Method | Path                          | Description                              |
|--------|-------------------------------|------------------------------------------|
| POST   | `/api/v1/start`               | Create a workflow (`project_name`, optional `requirements`) |
| POST   | `/api/v1/requirements`        | Submit requirements (`task_id`, `requirements[]`) |
| POST   | `/api/v1/review`              | Review decision (`task_id`, `review_type`, `status`=approved/feedback, `feedback?`) |
| GET    | `/api/v1/status/{task_id}`    | Current workflow state                    |
| GET    | `/api/v1/artifacts/{task_id}/{artifact}` | Download a generated artifact file |
| GET    | `/health`                     | Liveness check                           |

`review_type` is one of: `review_user_stories`, `review_design_documents`,
`review_code`, `review_security_recommendations`, `review_test_cases`,
`review_qa_testing`.

### Example flow

```bash
# 1. start
curl -X POST localhost:8000/api/v1/start -H 'Content-Type: application/json' \
  -d '{"project_name":"Shop"}'
# → {"task_id":"sdlc-abc123","state":{"next_node":"get_user_requirements",...}}

# 2. submit requirements
curl -X POST localhost:8000/api/v1/requirements -H 'Content-Type: application/json' \
  -d '{"task_id":"sdlc-abc123","requirements":["browse products","checkout cart"]}'

# 3. review each gate
curl -X POST localhost:8000/api/v1/review -H 'Content-Type: application/json' \
  -d '{"task_id":"sdlc-abc123","review_type":"review_user_stories","status":"approved"}'

# 4. status / artifacts
curl localhost:8000/api/v1/status/sdlc-abc123
curl -OJ localhost:8000/api/v1/artifacts/sdlc-abc123/Generated_Code
```

## Tests

```bash
pytest -q
```

## Docker

```bash
docker build -t sdlc-platform .
docker run -p 8000:8000 --env-file .env sdlc-platform
```

## Roadmap

- Phase 1 — stabilize architecture (done: graph wiring, state contract, persistence)
- Phase 2 — complete missing nodes (review/fix loops now implemented)
- Phase 3 — improve code quality
- Phase 4 — testing
- Phase 5 — production readiness (Docker, observability)
- Later: Deep Agents, MCP servers, persistent memory, GitHub integration, Kubernetes.
