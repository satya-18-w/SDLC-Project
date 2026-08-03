# Memory

## 1. Two-Tier Model

| Tier | Store | Content | Lifetime | Key |
|------|-------|---------|----------|-----|
| Short-term | Redis `StateStore` + LangGraph `MemorySaver` | Live workflow state, checkpoints, pending interrupt | Until TTL / task deletion | `thread_id` (= user-scoped `task_id`) |
| Long-term | Postgres + pgvector | Normalized "facts": decisions, conventions, lessons, prior warnings | Indefinite | `(user_id, project_id, fact_type)` + vector |

```mermaid
flowchart LR
    GRAPH[Graph node] -->|checkpoint| LG[MemorySaver]
    LG --> REDIS[(Redis StateStore)]
    GRAPH -->|emit fact| MEM[Memory service]
    MEM --> PG[(Postgres + pgvector)]
    PG -->|retrieve| MEM
    MEM -->|inject context| GRAPH
```

## 2. Short-Term Memory

- Already present: `StateStore` (`_MemoryStore` / `_RedisStore`) and
  `MemorySaver` compiled into the graph.
- Fix `thread_id` keying so checkpoint keys match storage keys and are namespaced
  by user (`user.sub:task_id`).
- `POST /workflow/{task_id}/resume` restores the checkpoint, then continues from
  the pending interrupt.

## 3. Long-Term Schema

```sql
CREATE TABLE projects (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id    UUID REFERENCES users(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    github_repo TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE memory_facts (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id  UUID REFERENCES projects(id) ON DELETE CASCADE,
    thread_id   TEXT,
    fact_type   TEXT NOT NULL,             -- decision | convention | lesson | warning
    node        TEXT NOT NULL,             -- node that wrote it
    content     TEXT NOT NULL,
    metadata    JSONB NOT NULL DEFAULT '{}',
    embedding   vector(1536),              -- pgvector
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ON memory_facts USING hnsw (embedding vector_cosine_ops);
CREATE INDEX ON memory_facts (project_id, fact_type);
```

## 4. Fact Emission

A `MemoryAgent` (see `DEEP_AGENTS.md`) runs at the start and end of each node:

- **Write** (end of node): structured facts from node output —
  - design decisions from `design_documents`
  - code conventions observed in `code_generated`
  - security warnings from `security_recommendations`
  - QA lessons from `qa_testing_comments`
- **Read** (start of node): retrieval by embedding similarity on
  `project_id` (+ optionally across the user's other projects for cross-project
  lessons), filtered by `fact_type` and recency.

## 5. Retrieval Injection

Node prompts receive a `CONTEXT_FACTS` block built by the memory service:

```text
Relevant prior context for this project:
- [decision] Chose SQLAlchemy async over sync for DB access (from create_design_documents)
- [warning]  Previous security review flagged SQL string interpolation (from security_recommendations)
```

- Max N facts per node (configurable, default 6), sorted by similarity.
- Facts are inserted into prompts via the shared prompt builder, keeping raw
  state untouched.

## 6. Resume Flow

1. `POST /workflow/{task_id}/resume`
2. Load checkpoint from `StateStore`; hydrate into `MemorySaver`.
3. MemoryAgent retrieves context and injects it.
4. `graph.stream(None, thread)` continues from the interrupt.

## 7. Privacy & Retention

- Facts are owner-scoped; cross-project retrieval is opt-in per user.
- PII-bearing facts (emails, keys) are filtered before embedding.
- Retention / anonymization policy configurable per deployment.
