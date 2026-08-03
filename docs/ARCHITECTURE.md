# Architecture

## 1. Current Component Map

```
src/sdlc/
├── API/
│   ├── main.py            FastAPI app factory: CORS, exception handler, /health
│   ├── config.py          Settings dataclass (env-driven)
│   ├── dependencies.py    get_executor() singleton (builds graph once)
│   └── routers/workflow.py  /api/v1/{start,requirements,review,status,artifacts}
├── FORMAT/
│   ├── sdlc_request.py    SDLCRequest, RequirementInput, ReviewInput
│   └── sdlc.response.py   SDLCResponse DTO
├── GRAPH/
│   ├── graph_builder.py   StateGraph registration + compile (MemorySaver checkpointer)
│   └── graph_executor.py  start / submit / resume / persist driver
├── NODES/
│   ├── requirements_node.py       init, requirements, stories (+ review gate)
│   ├── design_document_node.py    functional + technical design (+ review gate)
│   ├── coding_node.py             code, review, security, tests, QA, deploy
│   └── markdown_node.py           artifact writing
├── LLMS/
│   ├── llm_factory.py     build_llm() provider dispatch
│   ├── gemini_llm.py / groq_llm.py / mock_llm.py
├── STATE/state.py          SDLCState TypedDict + Pydantic sub-models + (de)serialization
├── cache/redis_cache.py    StateStore interface: _MemoryStore / _RedisStore (Upstash)
└── utils/
    ├── constants.py        single source of truth for node names + state keys
    └── Utility.py          formatting helpers
```

Frontend (`web/`) is a default Next.js 16 / React 19 template with no API client.

## 2. Data Flow (current)

```mermaid
sequenceDiagram
    participant C as Client
    participant A as FastAPI
    participant E as GraphExecutor
    participant G as LangGraph
    participant S as StateStore

    C->>A: POST /api/v1/start
    A->>E: start_workflow(name, requirements)
    E->>G: stream(initial, {thread_id})
    G-->>E: state (halts at get_user_requirements interrupt)
    E->>S: save_state_to_store(task_id, state)
    E-->>A: {task_id, state}
    C->>A: POST /api/v1/requirements
    A->>E: submit_requirements(task_id, reqs)
    E->>G: update_state(...) + stream(None)
    E->>S: persist
    E-->>A: updated state
    C->>A: POST /api/v1/review  (approved/feedback)
    A->>E: submit_review(task_id, review_type, status, feedback)
    E->>G: resume at review node
    E-->>A: state
```

## 3. State Contract

`SDLCState` is a `TypedDict` (see `src/sdlc/STATE/state.py`) with structured
Pydantic sub-objects:

- `user_stories: UserStoryList`
- `design_documents: DesignDocument`
- scalar fields for feedback / status / code / tests / QA / deployment / artifacts.

Serialization helpers (`state_to_dict`, `state_from_dict`, `CustomEncoder`) keep
Pydantic models JSON-safe for the graph and Redis. `thread_id` is the LangGraph
checkpoint key; `task_id` is the storage key (currently the same string).

## 4. Thread / Session Identity

- `task_id` (e.g. `sdlc-<hex>`) is created in `start_workflow`.
- `GraphExecutor.get_thread(task_id)` builds `{"configurable": {"thread_id": task_id}}`.
- All reads (`get_updated_state`) and resumes (`_update_and_resume`) use the same key.
- Persistence uses the same `task_id` in `StateStore`.

**Target change:** the executor + store keys must be namespaced by the owning
user (`user.sub:task_id`) once auth lands.

## 5. Target Architecture Additions

New modules to introduce:

```
src/sdlc/
├── AUTH/            oauth.py, jwt.py, schemas.py, deps.py
├── MCP/             client.py, servers.py, registry.py, github_agent.py
├── AGENTS/          base_agent.py, supervisor.py, role_agents.py, tools.py
├── SANDBOX/         docker.py, images.py, results.py
├── MEMORY/          schemas.py, store.py, vector.py, embedding.py
├── JOBS/            runner.py, events.py (SSE)
└── INFRA/           db.py, models.py, migrate.py, observability.py
```

Each new layer depends only on the public interfaces below it:

```
API/AUTH → JOBS/EXECUTOR → GRAPH/AGENTS → MCP + SANDBOX + MEMORY + LLMS
```

## 6. Non-Functional Constraints

- LLM provider swaps via `llm_factory.build_llm` — new providers register here.
- No shared mutable singletons except the dependency-injected executor.
- All external calls (GitHub, Docker, Postgres) go through thin service abstractions
  so the graph nodes stay testable.
