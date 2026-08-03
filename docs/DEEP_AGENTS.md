# Deep Agents

## 1. Motivation

Most review / revise nodes are currently `pass` stubs or single flat LLM calls.
Deep Agents promote each node into a small LangGraph **subgraph**: a supervisor
delegates work to role-specialized sub-agents that have real tools (file ops,
Docker-gated terminal, GitHub MCP, sandbox exec, search). Human-in-the-loop
remains at the node boundary.

## 2. Node Topology

```mermaid
flowchart TD
    MAIN[Main SDLC graph node] -->|run| SUP[Supervisor]
    SUP --> R[ReviewAgent]
    SUP --> F[FixAgent]
    SUP --> T[TestAuthorAgent]
    SUP --> S[SecurityAgent]
    SUP --> Q[QAExecAgent]
    SUP --> D[DeployAgent]
    SUP --> MEM[MemoryAgent]
    MEM --> R
    MEM --> T
    MEM --> S
```

Per node, only a subset of role agents is enabled (e.g. code review enables
Review + Fix; QA enables TestAuthor + QAExec).

## 3. Agent Roles

| Agent | Responsibility | Tools | Enabled at |
|-------|----------------|-------|-----------|
| ReviewAgent | Critique stories / design / code against rubric | read_file, search, LLM | all review gates |
| FixAgent | Apply review feedback before regeneration | read/write_file, sandbox exec | revise/fix nodes |
| TestAuthorAgent | Generate `unittest` / `pytest` suites | read/write_file, sandbox exec | write_test_cases |
| SecurityAgent | Vulnerability scan + recommendations | read_file, sandbox scan tools | security_recommendations |
| QAExecAgent | Run tests in sandbox, collect results | sandbox exec | qa_testing |
| DeployAgent | Build / verify / publish (→ GitHub MCP) | GitHub MCP, sandbox | deployment |
| MemoryAgent | Persist + retrieve long-term facts | memory store | every node start |

## 4. Supervisor Contract

- Input: current `SDLCState` slice + node-specific prompt context.
- Selects the plan (sequence of sub-agent calls), executes them with tool
  results feeding the next call, and returns an updated state slice.
- Emits structured `{action, agent, status, output}` events for the SSE stream.

## 5. Tool Registry & Allowlisting

Each tool has a declared capability namespace; each agent declares an allowlist:

```python
TOOL_CAPS = {
    "fs.read":  Tool(read_file,   sandboxed=False),
    "fs.write": Tool(write_file,  sandboxed=True),
    "exec":     Tool(shell,       sandboxed=True),
    "gh.*":     Tool(github_mcp,  sandboxed=False),
    "mem.*":    Tool(memory,      sandboxed=False),
}
```

Enforcement:
- `fs.write` and `exec` always go through the Docker sandbox (`SANDBOX.md`).
- `gh` tools go through the MCP registry allowlist (`GITHUB_MCP.md`).
- No agent holds unrestricted access; capability union is per node.

## 6. Sandboxed Execution

The `exec` tool never runs on the host. It wraps a command into the sandbox
image for the task's repo checkout:

```
sandbox.run(task_id, cmd="python -m pytest tests", workdir=checkout, limits={mem:512m, cpu:1, net:none})
```

Exit code, stdout, stderr, and trace files come back as `ToolResult` and are
stored in state (`qa_testing_comments`, per-case results).

## 7. Iteration Guardrails

Revise loops must terminate deterministically:

- `max_revisions` per gate (default 3; configurable).
- Token / cost budget per agent run.
- Convergence check: if feedback between iterations is unchanged, stop.
- On budget exhaustion: emit a "needs human" event instead of silently looping.

These replace the current `pass`-based revise stubs with bounded, observable loops.

## 8. Wiring into Existing Nodes

Each node function in `NODES/` becomes a thin adapter:

```python
def generate_code(self, state):
    return self.supervisor.run(
        node=C.GENERATE_CODE,
        state=state,
        agents=["ReviewAgent", "FixAgent"],
        budget=self.budget,
    )
```

The main graph topology (edges + routers + interrupts) is unchanged; only node
bodies change, preserving the API contract and resume behavior.
