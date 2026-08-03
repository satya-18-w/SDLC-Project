# Security

## 1. Threat Model Summary

| Threat | Mitigation |
|--------|-----------|
| LLM-generated code executes malicious actions | Docker sandbox (`SANDBOX.md`): no network, read-only FS, resource caps |
| Prompt injection via repo content / requirements | Tool allowlists, sandbox isolation, output-to-state validation |
| Cross-user data access | Ownership namespacing (`user.sub`-scoped task ids), ownership checks |
| Stolen session cookie | HttpOnly + Secure + SameSite cookies, short TTL, rotation, revocation |
| Secret leakage (GitHub tokens, API keys) | Encrypted at-rest secrets store; never logged; never mounted into sandbox |
| Supply chain (base images, MCP servers) | Digest-pinned images; centrally managed MCP registry |

## 2. Authentication & Session Security

- Google OIDC: verify `iss`, `aud`, `nonce`, signature on every login.
- PKCE required; state parameter prevents CSRF on the callback.
- Session cookie: `HttpOnly`, `Secure`, `SameSite=Lax`, random UUID, 30-day TTL,
  rotated on use, revocable.
- Rate limit login attempts and OAuth callback abuse.

## 3. Authorization & Isolation

- Every workflow / integration route requires `require_user`.
- `task_id = f"{user.sub}:{uuid}"`; `StateStore` and artifact paths are keyed by
  this namespace; ownership is verified on every read / resume / download.
- GitHub connections are per-user; the MCP transport only ever uses the owning
  user's token.

## 4. Secrets Management

- Introduce an encrypted store (KMS-backed or `cryptography` with a key from the
  environment / secret manager).
- GitHub tokens, Google refresh tokens, and LLM API keys live here — not in
  `.env` committed to the repo (see `.gitignore`).
- Audit secret usage; support rotation without downtime.

## 5. Sandbox Hardening

- Non-root container user; `--cap-drop=ALL`; `--network=none` by default.
- Host mounts are read-only and limited to the task checkout.
- No secrets mounted; no Docker socket access from inside containers.
- Hard timeouts + per-user concurrency cap; logs truncated to byte budget.

## 6. Data Protection

- Artifacts served only to the owner; per-session directories.
- PII-bearing facts filtered before embedding / storage (`MEMORY.md`).
- At-rest encryption for Postgres volumes and Redis token storage.
- TLS everywhere (reverse proxy terminates).

## 7. Rate Limiting & Cost Control

- Per-user LLM call budget and cost ceiling; max revise iterations per gate.
- Global rate limits on auth, workflow start, and GitHub integration endpoints.
- Abort long-running sandbox jobs over budget.

## 8. Audit & Observability

- Append-only audit log: review decisions, publish / push events, artifact
  downloads, auth events (login, logout, revocation).
- Structured logs keyed by `thread_id` / `user_id`; never log raw tokens or code.
- OpenTelemetry traces for the graph, agents, sandbox, and MCP calls.

## 9. Dependency & Supply Chain

- Pin third-party deps (`requirements.txt` / `pyproject.toml` lockfile).
- Base Docker images pinned by digest; scan images and the pushed repo with
  vulnerability scanners.
- MCP server endpoints are centrally configured; arbitrary external MCP servers
  require admin opt-in.

## 10. Incident Response Notes

- Remote session revocation endpoint + forced logout on suspicious activity.
- Kill switch for sandbox jobs and LLM calls per user.
- Artifact and memory retention policies for deletion on account closure.
