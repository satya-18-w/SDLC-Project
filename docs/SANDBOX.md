# Sandbox — Docker Isolation

## 1. Goals

- Execute LLM-generated code and tests **for real** instead of simulating.
- Prevent generated code from touching the host: no network, no host FS, bounded
  CPU / memory, read-only root.
- Feed structured results (exit code, stdout, stderr, traces) back into graph
  state for QA review.

## 2. Container Contract

Every run uses:

```
docker run --rm \
  --memory=512m --cpus=1 \
  --network=none \
  --read-only \
  --tmpfs /tmp \
  -v <checkout>:/workspace:ro \
  -w /workspace \
  <sandbox-image> <command>
```

- `--network=none` — no outbound access (a known-proxy flag can be added later
  for package installs via an approved mirror).
- `--read-only` + scoped `:ro` bind-mount — generated code cannot mutate the host.
- `/tmp` as tmpfs — transient scratch only.
- Default image per language (e.g. `python:3.12-slim`); user images are vetted.

## 3. Sandbox Service

```python
@dataclass
class SandboxResult:
    exit_code: int
    stdout: str
    stderr: str
    duration_s: float
    traces: dict  # pytest junit etc.

class Sandbox:
    async def run(
        self,
        task_id: str,
        image: str,
        cmd: list[str],
        checkout: Path,
        limits: ResourceLimits = DEFAULT_LIMITS,
        timeout_s: int = 120,
    ) -> SandboxResult: ...
```

The service is the **only** code path that touches `docker`; nodes and agents
call `sandbox.run(...)`.

## 4. Usage in the Workflow

| Node | Sandbox use |
|------|-------------|
| `generate_code` | syntax / import smoke test after generation |
| `write_test_cases` | verify the test file imports and collects |
| `qa_testing` | run `python -m pytest -x --junitxml`; parse into per-case results |
| `security_recommendations` | run static scanners (e.g. `bandit`, `pip-audit`) |
| `deployment` / publish | build + test verification before GitHub commit |

`qa_testing` no longer asks the LLM to "simulate running tests". It executes the
real suite and the results are summarized by an LLM for the human review gate.

## 5. Build / Caching

- Language base images are pulled once and pinned by digest in config.
- A per-task image is built from a generated `Dockerfile` (dependencies from the
  project) and cached by task; rebuild only when dependencies change.
- Build logs are captured into the artifact set for auditing.

## 6. Resource Limits & Abuse Prevention

- Per-task limits from `ResourceLimits` (memory, cpus, disk via tmpfs size).
- Hard `timeout_s` kills the container (`docker kill` after SIGKILL grace).
- Concurrency cap per user to prevent resource exhaustion.
- Logs truncated to a fixed byte budget before entering state.

## 7. Failure Semantics

- Non-zero exit → result stored; QA review sees failures, not an exception.
- Timeout / OOM → marked as `sandbox_error`; the graph routes to `fix_code`
  with the sandbox output as feedback (deterministic revise trigger).
- Docker daemon unavailable → graph halts with an explicit operational error
  (never silently falls back to simulation).

## 8. Security Notes

- Container run as non-root user; no capabilities (`--cap-drop=ALL`).
- Host mounts are read-only and limited to the task's checkout.
- Secrets are never mounted into the sandbox.
- See `SECURITY.md` for the full isolation posture.
