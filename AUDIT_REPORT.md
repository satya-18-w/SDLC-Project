# SDLC Automation Platform — Phase 0 Engineering Audit

**Audited by:** Principal Software Engineer (onboarding audit)
**Scope:** Read-only inspection of the existing implementation.
**Guiding instruction:** No production code, no refactoring, no placeholder implementation, documentation only.

---

## 1. Repository Summary

### 1.1 High-Level Architecture

The project is a **LangGraph-orchestrated SDLC automation engine** wrapped around LLM calls (Gemini/Groq) with a persistent graph state, an in-memory checkpointer, and a Redis upstash layer intended to persist workflow state between human-in-the-loop review steps.

The current topology is:

```
src/sdlc/
├── GRAPH/          graph_builder.py (agent graph) + graph_executor.py (resume/persistence)
├── STATE/          state.py (SDLCState TypedDict + Pydantic sub-models + JSON encoder)
├── NODES/          requirements_node, design_document_node, coding_node, markdown_node
├── LLMS/           gemini_llm.py, groq_llm.py
├── cache/          redis_cache.py
├── FORMAT/         sdlc_request.py, sdlc.response.py (Pydantic request/response DTOs)
├── UI/             uiconfigfile.py (ConfigParser helpers) + uiconfigfile.ini
└── utils/          constants.py, Utility.py
```

There is **no FastAPI application layer**. The `FORMAT` DTOs exist but are not wired to any HTTP server, dependency injection, router, or lifecycle management. The prompt describes a FastAPI + LangGraph platform; the FastAPI half is absent.

### 1.2 Current Implementation Status

| Area | Status |
|------|--------|
| Graph topology definition | Present (`graph_builder.py`), but contains multiple runtime-breaking defects |
| State model | Present, but under-specified and misused |
| Node implementations | ~6 of ~20 nodes have real logic; most review/fix nodes are `pass` stubs |
| Persistence | Redis layer present but **non-functional** (never actually writes) |
| LLM integration | Gemini + Groq wrappers present |
| API / FastAPI | **Missing entirely** |
| UI | Only a config reader; no Streamlit/server UI application |
| Tests | **None present** |
| Docker / deployment | **None present** |
| Documentation | **None present** (no README) |
| Dependency manifest | **Missing** (`setup.py` declares packaging but no install_requires) |

### 1.3 Overall Health

**Pre-alpha / non-runnable.** The codebase has a sensible skeleton and a reasonable workflow idea, but it cannot execute from end to end because of several **hard runtime errors** (undefined attributes, typo'd method names, invalid LangGraph parameters, non-updating persistence). It is a scaffolding prototype that a Principal engineer would treat as "design intent, not working software."

---

## 2. Node Status Report

Per the target workflow. `Implemented` = performs a real LLM transformation. `Partial` = does some real work but has a defect. `Placeholder` = stub/empty. `Missing` = not defined at all.

| # | Node | Status | What it actually does | Dependencies | Risks |
|---|------|--------|----------------------|--------------|-------|
| 1 | `initialize_project` | Partial | Constructor returns input state unchanged (`requirements_node.py:14`); does no zeroing/normalization | None | Not a real initializer; no defaults set |
| 2 | `get_user_requirements` | Placeholder | `pass` (`requirements_node.py:17`) — note that it is also an `interrupt_before` target, so being empty is partly intentional | interrupt | No validation of requirement format |
| 3 | `generate_user_stories` | Implemented | Structured-output LLM call to `UserStoryList` (`requirements_node.py:23-63`). Produces state key `/user_stories/` | `with_structured_output` support in LLM | Prompt output format mismatched vs. `UserStory.pydantic` (title inconsistency); full story text ordering |
| 4 | `review_user_stories` | Placeholder | Returns state unchanged; router reads `/user_stories_review_status` (`:66`,`:73`) | executor writes status | Router default silently approves |
| 5 | `revise_user_stories` | Missing | `pass` (`requirements_node.py:69`) | — | On "feedback", DBP refiner never runs same is writing feedback text from a different stub |
| 6 | `create_design_documents` | Partial | Builds functional + technical markdown via two LLM calls (`design_document_node.py:15`); returns `{ **state, design_documents, technical_documents }` | requirements, user_stories | **`technical_documents` is not a defined state field; `user_stories` is a Pydantic model and will crash `Utility.format_user_stories` (iterates the container)** |
| 7 | `review_design_documents` | Placeholder | Returns state; router reads `/design_documents_review_status` (`:146`) | executor | — |
| 8 | `revise_design_documents` | Missing | `pass` (`:148`) | — | No refinement loop on feedback |
| 9 | `generate_code` | Partial | LLM code generation + calls internal `get_code_review_comments` (`coding_node.py:17`). Writes `/code_generated` and `/code_review_comments`. | design docs, user stories, requirements | `state["design_documents"]["functional"]` on a Pydantic model → `TypeError`; reads `state["project_name"]` directly; prompt uses EXPLICIT f-string but a different hard-coded title |
| 10 | `code_review` | Placeholder | Returns state; router uses `/code_review_status` (`:93`) | executor | Comments are a separate generation side-effect |
| 11 | `fix_code` | Missing | `pass` (`:96`) | — | No real auto-fix loop |
| 12 | `security_recomendations` | Implemented | LLM security review, returns `/security_recomendations` (`coding_node.py:106`). **Typos: key name `security_recomendations` vs. consumer `security_recomentaions` in markdown_node** | code_generated | Key-name mismatch guaranteed a `None` downstream |
| 13 | `security_review` | Placeholder | Empty; router on `/security_review_status` (`:129,135`) | — | — |
| 14 | `fix_code_after_security_review` | Missing | `pass` (`:132`) | — | — |
| 15 | `write_test_cases` | Implemented | LLM `unittest` generation, returns `/test_cases` (`coding_node.py:135`) | code, code_review_comments | Uses LLM simulation, not real execution |
| 16 | `review_test_cases` | Placeholder | Empty; router on `/test_case_review_status` (`:176,182`) | — | Status key name inconsistency (`test_case_review_status` in code vs `test_cases_review_status` in state key) |
| 17 | `revise_test_cases` | Missing | `pass` (`:399`) | — | — |
| 18 | `qa_testing` | Implemented | LLM *simulation* of running tests, returns `/qa_testing_comments` (`coding_node.py:189`) | code, test_cases | Simulated, not real execution |
| 19 | `qa_review` | Missing | `pass` (`:228`) | — | Its router `qa_review_router` is **never defined** → uniform use in graph builder raises `AttributeError` |
| 20 | `deployment` | Implemented | LLM deployment simulation, returns `/deployment_status` + `/deployment_feedback` (`coding_node.py:237`) | code_generated | Status inferred by substring `"SUCCESS"`; flaky |
| 21 | `download_artifacts` | Implemented | Writes MD files, returns `/artifacts` dict (`markdown_node.py:22`) | many state fields | Reads misspelled keys (`security_recomentaions`); artifact paths may be `None`; hard-coded `artifacts/` dir; `logger.error` arg passing bug |

---

## 3. Architecture Issues

### Critical (will block execution / data integrity

1. **Graph builder will not compile/execute** — several defects:
   - `graph_builder.py:83-84` calls `self.add_conditional_edge(...)` and `self.add_edge(...)` (should be `self.builder.add_...`). `AttributeError` at build time → the graph cannot even start.
   - `graph_builder.py:68` references `self.design_documents_node.review_design_documents_router()` but the attribute is `self.design_document_node` (`:23`). `AttributeError`.
   - `graph_builder.py:97` references `self.coding_node.qa_review_router()` — **method does not exist** in `coding_node` (only `qa_testing_router`). `AttributeError`.

2. **GraphExecutor thread-key method typo** — `graph_executor.py:13` defines `get_tread(...)`, but `:19` and `:92` call `self.get_thread(...)` → `AttributeError`. Moreover it returns a dict `{"configurable":{"tread_id":...}}`; LangGraph's `MemorySaver` keys on `thread_id`, so even fixing the name, checkpointing would fail silently.

3. **`save_state_to_redis` never writes** — `redis_cache.py:20-25` only calls `redis_client.expire(...)` and never `redis_client.set(...)`, and the signature has a typo `stateLSDLCState`. The state is never persisted, so the whole human-in-the-loop resume flow is broken end-to-end.

4. **State is consumed as model but indexed as dict** — `coding_node.py` does `state["design_documents"]["functional"]` but `design_documents` is a Pydantic `DesignDocument`. LangGraph state values are plain dicts at runtime but the node treats them ambiguously; either use `.model_dump()` or read `.functional`. Current code throws `TypeError`/`KeyError`.

5. **`Get started` means impossible resume** — `graph_executor.py:32-38`: `generate_stories` reads redis (which is empty), sets local `saved_state` then unconditionally calls `update_and_resume_graph(saved_state, ...)` even when `saved_state is None`; that path dereferences a null state. Also `:98` `graph.stream(..., stream_node="values")` is an unknown parameter (should be `stream_mode`).

### High
6. **Misspelled state keys cascade** (`security_recomendations` in `coding_node.py:128` vs `security_recomentaions` in `markdown_node.py:40`; `test_case_review_status` vs state field `test_cases_review_status`; `test_case_review_feedback` vs `test_cases_review_feedback`). Guaranteed data drop.
7. **Missing state field referenced** — node code adds `technical_documents` (extra key not in `SDLCState` TypedDict), while other reads assume a single `design_documents`.
8. **No persistence of the memory checkpointer to durable storage.** `MemorySaver` is ephemeral; if the Redis save worked, it is never rehydrated back into the graph via a `checkpointer`.
9. **No FastAPI app.** The target is FastAPI; currently there are only DTOs with no router, startup/shutdown, dependency injection, or response wiring.
10. **No LLM abstraction interface.** Node classes hard-code `llm` and assume `.invoke`/`.with_structured_output`; swapping providers is brittle.

### Medium
11. Status-driven router defaults to `"approved"` everywhere, meaning a halt step automatically continues unless the executor explicitly sets feedback status. Fragile.
12. Code-review comments are generated as a *side effect* of `generate_code` (`get_code_review_comments`), conflating "generate" and "review" responsibilities, and its prompt is not an f-string (the `{code}` literal is passed through).

### Low
13. `setup.py` has no `install_requires`, no entry points; `name="setup"` is misleading.
14. `.gitignore` is empty; committed files include build artifacts (`test.ipynb`, `uiconfigfile.ini` may be intended), and a workflow PNG.
15. Redundant `Formatter` DTOs without a use.

---

## 4. Technical Debt Report

- **Code smells**
  - Dead/stub methods: `get_user_requirements`, `review_user_stories` (panel), `revise_user_stories` (`pass`), `review_design_documents`, `revise_design_documents`, `fix_code`, `fix_code_after_security_review`, `review_test_cases`, `revise_test_cases`, `qa_review`.
  - No methods: `qa_review_router` referenced but not defined.
  - Misnaming/typo: `get_tf` vs `get_thread`, `save_state_to_redis(state: str, state:...)`, `security_recomentions` vs `security_recomendations`.
  - Whole-code triple-nest f-strings inside prompts with inconsistent markdown prompt keys (`design_document_node.py`).
- **Duplication**
  - Review router pattern duplicated 6× (read status, default approved) with minor variations.
  - Prompt boilerplate repeated (list formatting, margins in every design/code prompt).
- **Tight coupling**
  - `NODES` import specific LLM; nodes read/write raw dict state instead of a service facade.
  - `RedisCache` is a module-level singleton with implicit config from `.env` (no dependency injection).
- **Missing abstractions**
  - No prompt store, no service/responsible layer, no model-agnostic LLM interface, no checkpoint/repository abstraction, no API schema router.
- **Future bottlenecks**
  - Entire state (`code_generated`, huge design docs) stored as one blob in the graph and Redis; will explode with any longer session; serialize inefficiently.
  - Markdown artifacts written to a fixed, shared `artifacts/` directory with fixed filenames → collisions across concurrent sessions.

---

## 4. Missing Features (current workflow only — no Deep Agents / MCP / memory)

- [ ] A runnable FastAPI application: app factory, lifespan (startup/shutdown), routers, DI container, request/response models, error handling (custom exception handlers), and a health endpoint.
- [ ] Real persistence (write to Redis) and checkpoint rehydration when resuming.
- [ ] Correct variable naming (`get_thread`) and configurable LangGraph thread key.
- [ ] Implement auto-fix/revise loops for user stories, design docs, code, security, and tests (currently `pass`).
- [ ] A QA step that actually executes tests (pytest/subprocess) rather than simulating them.
- [ ] A deployment node with a concrete strategy (currently a substring-based simulation).
- [ ] Artifact download endpoint serving files (per `download_artifacts` goal) with per-session directories.
- [ ] Consistent named keys in `SDLCState` + `constants.py` and single spelling paths via one source of truth.
- [ ] Dependency manifest (`requirements.txt`/`pyproject.toml`) and reproducible env.
- [ ] Configuration manager (env `.env`, typed config, model/API selection with validation).

---

## 5. Recommended Refactorings (recommendations only — do not implement)

1. **Fix first-blocking graph wiring** before any feature work: correct `self.add_/self.builder.`, `design_documents_node` → `design_document_node`, define/correct `qa_review_router`.
2. **Introduce a typed state contract** and a dedicated `GatewayService` that owns state-mutation, serialization (Pydantic `.model_dump()` for any value handed to the graph), and a proper checkpointing/repository.
3. **Persist via `redis_cache.save_state_to_redis`** — add `set`, fix signature, index correctly, wire into `graph_executor` at each check `iamy_before`.
4. **Introduce an LLM provider interface** (`BaseLLM` with `invoke`/`invoke_structured`) so nodes depend on the abstraction.
5. **Move prompts into a prompts module** (constant templates) and parameterize; add guardrails (explicit APPROVED/NEEDS_FEEDBACK parsing, retries).
6. **Centralize key names** in `constants.py` and replace all magic strings, eliminating the typing mismatches across nodes/utils/Redis.
7. **Split the fat `coding_node`** into cohesive services (codegen, code-review, security-review, testing, qa, deploy) sharing a `Prompt`/`Context` model.
8. **Replace error-handling**: add FastAPI exception handlers, structured log metadata, and validation on user input.

---

## 6. Roadmap

Note: after Phase 1-5, Deep Agents / MCP are still out of scope per instructions.

### Phase 1 — Stabilize architecture (do this first)
- Fix the graph wiring defects (Section 3.1.1 –3.5).
- Introduce state contract + consistency of keys (constants, spelling audit).
- Add an LLM provider interface and a small config module.

### Phase 2 — Complete missing nodes
- Implement all `pass`/missing revise/fix loops (user stories, design docs, code, security, test-cases, QA).
- Fix `generate_code` and `create_design_documents` to use structured state correctly.
- Real persistence in Redis, and resume path.

### Phase 3 — Improve code quality
- De-duplicate prompts, review routers, and the fat `coding_node`.
- Extract helpers, unify naming/tac single source of truth.
- Eliminate the unused/dead fields and placeholder returns.

### Phase 4 — Testing
- Add unit tests: state serialization, graph build/compile, each node's state I/O, router/conditional edges.
- Integration tests with a fake `invoke`-style LLM; add end-to-end workflow seeding test fixtures.
- Test the persistence/resume subscription in `graph_executor` and `redis_cache`.

### Phase 5 — Production readiness
- FastAPI lifecycle, error handling, validation, health, artifact download endpoints.
- Dependency manifest, Dockerfile, deployment config, observability (structured logging).
- Row retention / state size control, multi-session isolation for artifacts.

---

## 7. Open Questions / Uncertainties

- The intended API contract (endpoints, auth, streaming) is not documented anywhere; `FORMAT` DTOs imply `/start`, `/user-stories`, `/review`, `/status`, `/artifacts` but none are implemented. **State explicitly as assumption**.
- The `ui/uiconfigfile*` files suggest a Streamlit UI was planned/partial, but no UI application source exists. UI scope unclear.
- Whether the graph should run in `execution` fashion with one interrupt per review or auto-run is not decided — current code mixes both (`interrupt_before` + manual resume).

---

*This audit is read-only; no files were modified.*