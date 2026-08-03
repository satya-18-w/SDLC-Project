"""GitHubPublishAgent (docs/GITHUB_MCP.md §6) — end-of-workflow node that
commits the SDLC run's generated files to a dedicated branch and opens a
draft PR embedding the run's artifacts."""
from __future__ import annotations

from src.sdlc.mcp.client import ToolCaller


class GitHubPublishAgent:
    def __init__(self, tool_caller: ToolCaller) -> None:
        self.tools = tool_caller

    async def publish(
        self,
        *,
        task_id: str,
        project_name: str,
        repo: str,
        files: dict[str, str],
        summary_sections: dict[str, str],
        github_token: str,
    ) -> dict:
        env = {"GITHUB_PERSONAL_ACCESS_TOKEN": github_token}
        # task_id is "{user.sub}:sdlc-<hex>" (docs/AUTH.md §6) — the suffix
        # already carries the "sdlc-" prefix docs/GITHUB_MCP.md's branch
        # naming convention wants.
        branch = task_id.rsplit(":", 1)[-1]

        repo_info = await self.tools.call_tool("github", "get_repository", {"repo": repo}, env_overrides=env)
        if not repo_info.ok:
            return {"ok": False, "error": repo_info.error}
        base_branch = (repo_info.data or {}).get("default_branch", "main")

        branch_result = await self.tools.call_tool(
            "github", "create_branch", {"repo": repo, "branch": branch, "from": base_branch}, env_overrides=env
        )
        if not branch_result.ok:
            return {"ok": False, "error": branch_result.error}

        for path, content in files.items():
            write_result = await self.tools.call_tool(
                "github",
                "write_file",
                {"repo": repo, "branch": branch, "path": path, "content": content},
                env_overrides=env,
            )
            if not write_result.ok:
                return {"ok": False, "error": write_result.error}

        commit_message = f"sdlc: {project_name} — stories, design, code, tests"
        commit_result = await self.tools.call_tool(
            "github",
            "commit_push",
            {"repo": repo, "branch": branch, "message": commit_message},
            env_overrides=env,
        )
        if not commit_result.ok:
            return {"ok": False, "error": commit_result.error}

        pr_result = await self.tools.call_tool(
            "github",
            "create_pull_request",
            {
                "repo": repo,
                "head": branch,
                "base": base_branch,
                "title": f"SDLC: {project_name}",
                "body": self._build_pr_body(project_name, summary_sections),
                "draft": True,
            },
            env_overrides=env,
        )
        if not pr_result.ok:
            return {"ok": False, "error": pr_result.error}

        pr_url = (pr_result.data or {}).get("html_url") or (pr_result.data or {}).get("url")
        return {"ok": True, "pr_url": pr_url, "branch": branch}

    @staticmethod
    def _build_pr_body(project_name: str, sections: dict[str, str]) -> str:
        parts = [f"# SDLC Run: {project_name}", ""]
        for title, content in sections.items():
            if content:
                parts.append(f"## {title}\n\n{content}\n")
        return "\n".join(parts)
