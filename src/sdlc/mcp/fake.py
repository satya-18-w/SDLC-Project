"""In-memory fake GitHub MCP transport — the MCP-layer analogue of
`LLMS/mock_llm.py`. Satisfies the `ToolCaller` protocol so
`GitHubPublishAgent` and the integration routes can be exercised end-to-end
without a real `@modelcontextprotocol/server-github` subprocess or network
access, for offline dev/demo (mirrors `MOCK_LLM=1`) and for tests."""
from __future__ import annotations

from src.sdlc.mcp.client import ToolResult
from src.sdlc.mcp.registry import REGISTRY
from src.sdlc.observability.tracing import get_tracer

_tracer = get_tracer()


class FakeGitHubToolCaller:
    def __init__(self) -> None:
        self.repos = {
            "acme/widgets": {"full_name": "acme/widgets", "default_branch": "main", "private": False},
        }
        self.branches: dict[str, dict[str, dict[str, str]]] = {}  # repo -> branch -> {path: content}
        self.pull_requests: list[dict] = []
        self._pr_counter = 0

    async def call_tool(
        self,
        server: str,
        tool: str,
        args: dict,
        *,
        env_overrides: dict[str, str] | None = None,
        extra_args: list[str] | None = None,
    ) -> ToolResult:
        with _tracer.start_as_current_span(
            "mcp.call_tool", attributes={"mcp.server": server, "mcp.tool": tool, "mcp.transport": "fake"}
        ):
            config = REGISTRY.get(server)
            if config is None:
                return ToolResult(ok=False, error=f"Unknown MCP server: {server!r}")
            if tool not in config.allowed_tools:
                return ToolResult(ok=False, error=f"Tool {tool!r} is not allowed for server {server!r}")

            handler = getattr(self, f"_{tool}", None)
            if handler is None:
                return ToolResult(ok=False, error=f"Fake transport has no handler for tool {tool!r}")
            return handler(args)

    def _list_repositories(self, args: dict) -> ToolResult:
        return ToolResult(ok=True, data=list(self.repos.values()))

    def _get_repository(self, args: dict) -> ToolResult:
        repo = self.repos.get(args["repo"])
        if repo is None:
            return ToolResult(ok=False, error=f"Repository not found: {args['repo']}")
        return ToolResult(ok=True, data=repo)

    def _create_branch(self, args: dict) -> ToolResult:
        repo = args["repo"]
        if repo not in self.repos:
            return ToolResult(ok=False, error=f"Repository not found: {repo}")
        self.branches.setdefault(repo, {})[args["branch"]] = {}
        return ToolResult(ok=True, data={"branch": args["branch"]})

    def _write_file(self, args: dict) -> ToolResult:
        repo, branch = args["repo"], args["branch"]
        if branch not in self.branches.get(repo, {}):
            return ToolResult(ok=False, error=f"Branch not found: {branch}")
        self.branches[repo][branch][args["path"]] = args["content"]
        return ToolResult(ok=True)

    def _list_files(self, args: dict) -> ToolResult:
        repo, branch = args["repo"], args.get("branch", "main")
        return ToolResult(ok=True, data=list(self.branches.get(repo, {}).get(branch, {}).keys()))

    def _read_file(self, args: dict) -> ToolResult:
        repo, branch = args["repo"], args.get("branch", "main")
        content = self.branches.get(repo, {}).get(branch, {}).get(args["path"])
        if content is None:
            return ToolResult(ok=False, error=f"File not found: {args['path']}")
        return ToolResult(ok=True, data={"content": content})

    def _search_code(self, args: dict) -> ToolResult:
        return ToolResult(ok=True, data=[])

    def _commit_push(self, args: dict) -> ToolResult:
        repo, branch = args["repo"], args["branch"]
        if branch not in self.branches.get(repo, {}):
            return ToolResult(ok=False, error=f"Branch not found: {branch}")
        return ToolResult(ok=True, data={"sha": f"fake-sha-{len(self.branches[repo][branch])}"})

    def _create_pull_request(self, args: dict) -> ToolResult:
        self._pr_counter += 1
        pr = {
            **args,
            "number": self._pr_counter,
            "html_url": f"https://github.com/{args['repo']}/pull/{self._pr_counter}",
        }
        self.pull_requests.append(pr)
        return ToolResult(ok=True, data=pr)

    def _add_comment(self, args: dict) -> ToolResult:
        return ToolResult(ok=True)
