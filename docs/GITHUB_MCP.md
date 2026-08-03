# GitHub MCP Integration

## 1. Overview

The platform talks to GitHub through the **GitHub MCP server** using the
official Python MCP SDK. A user connects their GitHub account, selects a
repository, and the SDLC workflow works on a dedicated branch. On completion a
**GitHubPublishAgent** commits and opens a draft PR that embeds the SDLC
artifacts (design docs, tests, security report).

## 2. MCP Client

```mermaid
flowchart LR
    SDLC[Deep Agent nodes] --> CLIENT[MCP Client]
    CLIENT --> REG[Server registry]
    REG --> GH[GitHub MCP server]
    GH --> GITHUB[(GitHub API)]
```

- Server registry maps a canonical name → transport config (stdio / SSE) and
  tool allowlist. GitHub is the first registered server.
- The client exposes an async `call_tool(server, tool, args)` boundary used by
  agents and by the executor-level publish node.
- Tool results are normalized to a common `ToolResult` shape so agents see
  consistent structured output.

## 3. Tool Manifest (GitHub)

| Tool | Purpose | Agents that use it |
|------|---------|--------------------|
| `list_repositories` | Pick the target repo | Executor / UI |
| `get_repository` | Repo metadata + default branch | GitHubPublishAgent |
| `read_file` / `write_file` | Inspect / stage project files | Codegen, Fix, Publish |
| `list_files` / `search_code` | Understand repo conventions before codegen | Codegen |
| `create_branch` | `sdlc-<task_id>` from base | GitHubPublishAgent |
| `commit_push` | Stage + commit + push | GitHubPublishAgent |
| `create_pull_request` | Open draft PR with body | GitHubPublishAgent |
| `add_comment` | Annotate PR with QA / security results | GitHubPublishAgent |

## 4. Connect Flow

1. `POST /integrations/github` → GitHub OAuth app authorization (user grants
   `repo`, `read:user`).
2. Backend exchanges the code, encrypts the access token, stores it in
   `user_oauth_accounts` (provider = `github`).
3. `GET /integrations/github/repos` lists repositories via the MCP server using
   the stored token.
4. `POST /workflow/start` accepts an optional `github_repo` so the workflow knows
   its working base.

## 5. Working on the Repo

- Before codegen, the Codegen agent calls `list_files` / `search_code` /
  `read_file` to match existing conventions and avoid overwriting unrelated files.
- All generated code is written into the repo **branch**, not the working tree:
  the sandbox bind-mounts a checkout of `sdlc-<task_id>`.

## 6. GitHubPublishAgent (end-of-workflow)

Replaces the current simulated deployment node:

```mermaid
flowchart TD
    A[collect artifacts] --> B[sandbox verify build + tests]
    B --> C{verified?}
    C -- no --> D[write failure report into PR body]
    C -- yes --> E[create_branch sdlc-task_id]
    E --> F[write generated files]
    F --> G[commit_push with structured message]
    G --> H[create_draft_pr with artifacts body]
    H --> I[state.github_pr_url]
```

- Commit message summarizes the SDLC run (`sdlc: <project> — stories, design, code, tests`).
- PR body embeds links / snippets: user stories, design doc, test report,
  security report, QA summary.
- If verification fails, the PR is still opened (draft) with the failure report —
  the human review gate stays meaningful.
- `state["github_pr_url"]` is set and returned to the frontend.

## 7. CI Gate Sync (future)

Subscribe to `check_suite` events for the PR head SHA. When GitHub Actions
completes, feed pass/fail back into graph state as a post-publish QA signal.

## 8. Security

- Tokens are encrypted at rest (see `SECURITY.md`) and injected only into the MCP
  transport session for the owning user.
- Tool allowlists are enforced at the registry layer; agents cannot call arbitrary
  GitHub tools (e.g. `delete_repository` is excluded).
- MCP server config is centrally managed; no arbitrary external MCP endpoints
  without an explicit admin opt-in.
