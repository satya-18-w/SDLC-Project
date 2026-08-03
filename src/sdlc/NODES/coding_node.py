"""Nodes for code generation, review, testing, QA and deployment."""
from __future__ import annotations

import asyncio
import json
import re
import tempfile
from pathlib import Path

from loguru import logger

from src.sdlc.audit.service import record_audit_event
from src.sdlc.observability.tracing import get_tracer
from src.sdlc.sandbox.base import SandboxUnavailableError
from src.sdlc.sandbox.results import SandboxResult, TestCaseResult, parse_junit_xml
from src.sdlc.STATE.state import SDLCState, new_state
from src.sdlc.utils import constants as C
from src.sdlc.utils.Utility import Utility

_tracer = get_tracer()


class CodingNode:
    """Nodes handling code generation, security review, testing, QA and deployment."""

    def __init__(self, llm, github_tool_caller=None, github_token_resolver=None, sandbox=None, memory=None):
        self.llm = llm
        self.utility = Utility()
        self.github_tool_caller = github_tool_caller
        self.github_token_resolver = github_token_resolver
        self.sandbox = sandbox
        self.memory = memory

    # ------------------------------------------------------------------
    # Long-term memory helpers (docs/MEMORY.md §4-5)
    # ------------------------------------------------------------------
    def _context_facts(self, state: SDLCState, query: str, fact_types: list[str]) -> str:
        if not self.memory:
            return ""
        return self.memory.retrieve_context(
            owner_sub=state.get("owner_sub", ""),
            project_name=state.get("project_name", ""),
            query=query,
            fact_types=fact_types,
        )

    def _write_fact(self, state: SDLCState, fact_type: str, node: str, content: str) -> None:
        if not self.memory:
            return
        self.memory.write_fact(
            owner_sub=state.get("owner_sub", ""),
            project_name=state.get("project_name", ""),
            fact_type=fact_type,
            node=node,
            content=content,
        )

    # ------------------------------------------------------------------
    # GitHub MCP helpers (docs/GITHUB_MCP.md §5)
    # ------------------------------------------------------------------
    def _github_token_for(self, state: SDLCState) -> str | None:
        if not (self.github_tool_caller and self.github_token_resolver):
            return None
        owner_sub = state.get("owner_sub")
        if not owner_sub:
            return None
        return self.github_token_resolver(owner_sub)

    def _fetch_repo_context(self, state: SDLCState) -> str:
        """Best-effort: list existing files in the connected repo so codegen
        matches conventions instead of overwriting unrelated files. Silent
        no-op (never blocks codegen) if no repo is connected or the MCP call
        fails — this is a quality nicety, not a required step."""
        repo = state.get("github_repo")
        token = self._github_token_for(state)
        if not repo or not token:
            return ""
        try:
            result = asyncio.run(
                self.github_tool_caller.call_tool(
                    "github",
                    "list_files",
                    {"repo": repo},
                    env_overrides={"GITHUB_PERSONAL_ACCESS_TOKEN": token},
                )
            )
        except Exception:  # noqa: BLE001 - repo context is optional
            return ""
        if not result.ok or not result.data:
            return ""
        files = result.data if isinstance(result.data, list) else []
        return "\n".join(f"- {f}" for f in files[:50])

    # ------------------------------------------------------------------
    # Sandbox helpers (docs/SANDBOX.md) — real test execution + security scan
    # ------------------------------------------------------------------
    def _exec_in_sandbox(self, state: SDLCState, files: dict[str, str], cmd: list[str]) -> SandboxResult:
        task_id = self._task_id_for(state)
        with tempfile.TemporaryDirectory(prefix="sdlc-sandbox-") as tmp:
            checkout = Path(tmp)
            for name, content in files.items():
                path = checkout / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content or "", encoding="utf-8")
            with _tracer.start_as_current_span(
                "sandbox.run",
                attributes={
                    "task_id": task_id,
                    "sandbox_backend": type(self.sandbox).__name__,
                    "cmd": " ".join(cmd)[:200],
                },
            ):
                return asyncio.run(self.sandbox.run(task_id, cmd, checkout))

    def _run_tests_in_sandbox(self, state: SDLCState, code: str, test_cases: str):
        """Returns `(exit_code, cases, stdout, stderr)` from a real sandboxed
        `pytest` run, or `None` if no sandbox is configured / the sandbox
        backend is unavailable (caller falls back to the LLM-simulated path)."""
        if self.sandbox is None:
            return None
        files = dict(self._split_code_files(code))
        files["test_generated.py"] = test_cases
        try:
            result = self._exec_in_sandbox(
                state,
                files,
                cmd=[
                    "sh", "-c",
                    "python -m pytest -q --junitxml=/tmp/report.xml; ec=$?; "
                    "printf '\\n---JUNIT-XML---\\n'; cat /tmp/report.xml 2>/dev/null; exit $ec",
                ],
            )
        except SandboxUnavailableError as e:
            logger.warning(f"Sandbox unavailable, falling back to LLM-simulated QA testing: {e}")
            return None

        stdout, _, xml_part = result.stdout.partition("---JUNIT-XML---")
        cases = parse_junit_xml(xml_part)
        return result.exit_code, cases, stdout, result.stderr

    def _run_security_scan_in_sandbox(self, state: SDLCState, code: str):
        """Returns `(exit_code, findings, stdout, stderr)` from a real
        sandboxed `bandit` static-analysis run, or `None` if no sandbox is
        configured / unavailable (caller falls back to the LLM-only path)."""
        if self.sandbox is None:
            return None
        files = self._split_code_files(code)
        try:
            # bandit exits non-zero when it finds anything; we determine
            # pass/fail from the parsed findings, not the shell exit code, so
            # override it here to avoid conflating "scan ran fine and found
            # issues" with "the sandbox/scan itself failed to run".
            result = self._exec_in_sandbox(
                state, files, cmd=["sh", "-c", "python -m bandit -r . -f json; exit 0"]
            )
        except SandboxUnavailableError as e:
            logger.warning(f"Sandbox unavailable, falling back to LLM-simulated security review: {e}")
            return None

        findings = self._parse_bandit_json(result.stdout)
        return result.exit_code, findings, result.stdout, result.stderr

    @staticmethod
    def _parse_bandit_json(stdout: str) -> list[dict]:
        try:
            data = json.loads(stdout)
        except (ValueError, TypeError):
            return []
        findings = []
        for item in data.get("results", []):
            findings.append(
                {
                    "test_id": item.get("test_id"),
                    "issue_text": item.get("issue_text"),
                    "severity": item.get("issue_severity"),
                    "confidence": item.get("issue_confidence"),
                    "filename": item.get("filename"),
                    "line_number": item.get("line_number"),
                }
            )
        return findings

    @staticmethod
    def _format_test_case_results(cases: list[TestCaseResult]) -> str:
        if not cases:
            return "(no individual test cases parsed from the report)"
        lines = []
        for c in cases:
            status = "PASS" if c.passed else "FAIL"
            lines.append(f"- {c.name}: {status}" + (f" — {c.message}" if c.message else ""))
        return "\n".join(lines)

    @staticmethod
    def _format_scan_findings(findings: list[dict]) -> str:
        if not findings:
            return "(no findings)"
        lines = []
        for f in findings:
            lines.append(
                f"- [{f.get('severity')}] {f.get('test_id')} at "
                f"{f.get('filename')}:{f.get('line_number')}: {f.get('issue_text')}"
            )
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Code generation + code review
    # ------------------------------------------------------------------
    def generate_code(self, state: SDLCState) -> SDLCState:
        logger.info("------- Generate Code --------")
        design_docs = state.get("design_documents")
        functional = design_docs.functional if hasattr(design_docs, "functional") else ""
        technical = design_docs.technical if hasattr(design_docs, "technical") else ""

        code_feedback = state.get("code_review_feedback", "")
        security_feedback = state.get("security_review_feedback", "") or state.get(
            "security_recommendations", ""
        )
        qa_feedback = state.get("qa_testing_feedback", "")
        repo_context = self._fetch_repo_context(state)
        context_facts = self._context_facts(
            state,
            query=f"{state.get('project_name', '')} {functional} {technical}",
            fact_types=["convention", "decision"],
        )

        prompt = f"""
Generate a complete Python project organized as multiple code files based on the
context below. Output ONLY the code files, each clearly separated with a
"# FILE: <name>.py" header. Do not add explanations, requirements text, or
design-document details outside the code.

PROJECT NAME: {state["project_name"]}

REQUIREMENTS:
{self.utility.format_list(state.get("requirements", []))}

USER STORIES:
{self.utility.format_user_stories(state.get("user_stories"))}

FUNCTIONAL DESIGN DOCUMENT:
{functional}

TECHNICAL DESIGN DOCUMENT:
{technical}

{f"Note: Incorporate the following code review feedback: {code_feedback}" if code_feedback else ""}
{f"Note: Apply the following security recommendations: {security_feedback}" if security_feedback else ""}
{f"Note: Address the following QA testing feedback: {qa_feedback}" if qa_feedback else ""}
{f"Existing files in the connected repository (match these conventions, avoid overwriting unrelated files):\\n{repo_context}" if repo_context else ""}
{context_facts}

Instructions:
- Structure the output as multiple files (e.g. main.py, models.py, services.py), each separated clearly.
- Each file contains only the code needed for a modular, fully functional project.
- Follow Python best practices; the code must be syntactically correct and runnable.
"""
        response = self.llm.invoke(prompt)
        self._write_fact(
            state, fact_type="convention", node=C.GENERATE_CODE, content=response.content
        )

        return new_state(
            state,
            code_generated=response.content,
            code_review_comments=self.get_code_review_comments(response.content),
            code_review_feedback="",
            code_review_status="",
            **{C.NEXT_NODE: C.CODE_REVIEW},
        )

    def get_code_review_comments(self, code: str) -> str:
        logger.info("------------ Generating code review comments ------------")
        prompt = f"""
You are a coding expert in Python. Review the following code and provide detailed feedback.

CODE:
{code}

Focus on:
1. Code quality and best practices
2. Potential bugs and edge cases
3. Performance considerations
4. Security concerns

End your review with an explicit APPROVED or NEEDS_FEEDBACK status.
"""
        response = self.llm.invoke(prompt)
        return response.content

    def code_review(self, state: SDLCState) -> SDLCState:
        """Review gate; status/feedback/guardrail counters are set by
        ``GraphExecutor._apply_review`` before the graph resumes here."""
        return state

    def fix_code(self, state: SDLCState) -> SDLCState:
        """Apply feedback before re-generation (the regeneration loop consumes it)."""
        return state

    def code_review_router(self, state: SDLCState) -> str:
        status = state.get("code_review_status", "")
        if status != C.FEEDBACK:
            return C.APPROVED
        if state.get("code_review_guardrail_exhausted"):
            return C.APPROVED
        return C.FEEDBACK

    # ------------------------------------------------------------------
    # Security review
    # ------------------------------------------------------------------
    def security_review_recommendations(self, state: SDLCState) -> SDLCState:
        logger.info("------------ Performing security review ------------")
        code_generated = state.get("code_generated", "")

        scan = self._run_security_scan_in_sandbox(state, code_generated)
        if scan is None:
            return self._simulate_security_review(state, code_generated)

        exit_code, findings, stdout, stderr = scan
        context_facts = self._context_facts(
            state, query=code_generated, fact_types=["warning"]
        )
        prompt = f"""
You are a security expert. A static analysis scan (bandit) was run for real
against the generated code below — this is not a simulation. Turn the raw
findings into clear, actionable recommendations for a human reviewer.

CODE:
```
{code_generated}
```

### Scan exit code: {exit_code}
### Findings ({len(findings)}):
{self._format_scan_findings(findings)}
{context_facts}

Focus on:
1. Explaining each real finding above and its risk.
2. Recommendations to mitigate each one.
3. Any additional security best practices you notice beyond the scan.

End your review with an explicit APPROVED (no findings) or NEEDS_FEEDBACK status.
"""
        response = self.llm.invoke(prompt)
        self._write_fact(
            state, fact_type="warning", node=C.SECURITY_RECOMMENDATIONS, content=response.content
        )
        return new_state(
            state,
            security_recommendations=response.content,
            security_review_status="",
            security_review_feedback="",
            security_scan_results=findings,
            security_scan_sandbox_used=True,
            **{C.NEXT_NODE: C.SECURITY_REVIEW},
        )

    def _simulate_security_review(self, state: SDLCState, code_generated: str) -> SDLCState:
        """LLM-only fallback when no sandbox is configured (docs/SANDBOX.md
        §7 governs the real-sandbox path; this keeps `MOCK_SANDBOX`-less dev
        setups and pre-Phase-3 callers working)."""
        context_facts = self._context_facts(
            state, query=code_generated, fact_types=["warning"]
        )
        prompt = f"""
You are a security expert. Review the following Python code for potential
security vulnerabilities:

```
{code_generated}
```
{context_facts}

Focus on:
1. Identifying potential security risks (e.g. SQL injection, XSS, insecure data handling).
2. Providing recommendations to mitigate these risks.
3. Highlighting missing security best practices.

End your review with an explicit APPROVED or NEEDS_FEEDBACK status.
"""
        response = self.llm.invoke(prompt)
        self._write_fact(
            state, fact_type="warning", node=C.SECURITY_RECOMMENDATIONS, content=response.content
        )
        return new_state(
            state,
            security_recommendations=response.content,
            security_review_status="",
            security_review_feedback="",
            security_scan_sandbox_used=False,
            **{C.NEXT_NODE: C.SECURITY_REVIEW},
        )

    def security_review(self, state: SDLCState) -> SDLCState:
        """Review gate; status/feedback/guardrail counters are set by
        ``GraphExecutor._apply_review`` before the graph resumes here."""
        return state

    def fix_code_after_security_review(self, state: SDLCState) -> SDLCState:
        return state

    def security_review_router(self, state: SDLCState) -> str:
        status = state.get("security_review_status", "")
        if status != C.FEEDBACK:
            return C.APPROVED
        if state.get("security_review_guardrail_exhausted"):
            return C.APPROVED
        return C.FEEDBACK

    # ------------------------------------------------------------------
    # Test cases
    # ------------------------------------------------------------------
    def write_test_cases(self, state: SDLCState) -> SDLCState:
        logger.info("----- Generating Test Cases -----")
        code_generated = state.get("code_generated", "")
        code_review_comments = state.get("code_review_comments", "")
        test_cases_feedback = state.get("test_cases_review_feedback", "")
        prompt = f"""
You are a software testing expert. Based on the Python code and its review
comments, generate comprehensive test cases.

### Code:
```
{code_generated}
```

### Code Review Comments:
{code_review_comments}

{f"Note: Incorporate the following reviewer feedback on the previous test cases: {test_cases_feedback}" if test_cases_feedback else ""}

Focus on:
1. Covering all edge cases and boundary conditions.
2. Ensuring functional correctness of the code.
3. Including both positive and negative test cases.
4. Writing test cases in Python's `unittest` framework.

Provide the test cases as runnable Python code.
"""
        response = self.llm.invoke(prompt)
        return new_state(
            state,
            test_cases=response.content,
            test_cases_review_status="",
            test_cases_review_feedback="",
            **{C.NEXT_NODE: C.REVIEW_TEST_CASES},
        )

    def review_test_cases(self, state: SDLCState) -> SDLCState:
        """Review gate; status/feedback/guardrail counters are set by
        ``GraphExecutor._apply_review`` before the graph resumes here."""
        return state

    def revise_test_cases(self, state: SDLCState) -> SDLCState:
        return state

    def review_test_cases_router(self, state: SDLCState) -> str:
        status = state.get("test_cases_review_status", "")
        if status != C.FEEDBACK:
            return C.APPROVED
        if state.get("test_cases_guardrail_exhausted"):
            return C.APPROVED
        return C.FEEDBACK

    # ------------------------------------------------------------------
    # QA
    # ------------------------------------------------------------------
    def qa_testing(self, state: SDLCState) -> SDLCState:
        logger.info("----- Performing QA Testing -----")
        code_generated = state.get("code_generated", "")
        test_cases = state.get("test_cases", "")

        sandbox_outcome = self._run_tests_in_sandbox(state, code_generated, test_cases)
        if sandbox_outcome is None:
            return self._simulate_qa_testing(state, code_generated, test_cases)

        exit_code, cases, stdout, stderr = sandbox_outcome
        context_facts = self._context_facts(state, query=test_cases, fact_types=["lesson"])
        prompt = f"""
You are a QA reporting expert. The Python test suite below was executed for
real in an isolated sandbox — this is not a simulation. Summarize the
outcome for a human reviewer.

### Exit code: {exit_code}
### Parsed per-test results:
{self._format_test_case_results(cases)}

### Raw output (may be truncated):
{stdout}
{stderr}
{context_facts}

Summarize which tests passed/failed and suggest fixes for any failures.
End your summary with an explicit APPROVED (exit code 0, all tests passed) or
NEEDS_FEEDBACK status.
"""
        response = self.llm.invoke(prompt)
        self._write_fact(state, fact_type="lesson", node=C.QA_TESTING, content=response.content)
        return new_state(
            state,
            qa_testing_comments=response.content,
            qa_testing_status="",
            qa_testing_feedback="",
            qa_testing_results=[c.to_dict() for c in cases],
            qa_testing_sandbox_used=True,
            **{C.NEXT_NODE: C.QA_REVIEW},
        )

    def _simulate_qa_testing(self, state: SDLCState, code_generated: str, test_cases: str) -> SDLCState:
        """LLM-only fallback when no sandbox is configured (see
        `_simulate_security_review` for the same rationale)."""
        context_facts = self._context_facts(state, query=test_cases, fact_types=["lesson"])
        prompt = f"""
You are a QA testing expert. Based on the Python code and test cases below,
simulate running the test cases and provide feedback.

### Code:
```
{code_generated}
```

### Test Cases:
```
{test_cases}
```
{context_facts}

Focus on:
1. Identifying which test cases pass and which fail.
2. Detailed feedback for failed cases, including the reason for failure.
3. Suggestions to improve the code or tests.

Provide results in the format:
- Test Case ID: [ID]
  Status: [Pass/Fail]
  Feedback: [details]
"""
        response = self.llm.invoke(prompt)
        self._write_fact(state, fact_type="lesson", node=C.QA_TESTING, content=response.content)
        return new_state(
            state,
            qa_testing_comments=response.content,
            qa_testing_status="",
            qa_testing_feedback="",
            qa_testing_sandbox_used=False,
            **{C.NEXT_NODE: C.QA_REVIEW},
        )

    def qa_review(self, state: SDLCState) -> SDLCState:
        """Review gate; status/feedback/guardrail counters are set by
        ``GraphExecutor._apply_review`` before the graph resumes here."""
        return state

    def qa_review_router(self, state: SDLCState) -> str:
        """QA review gate: approved -> deployment, feedback -> regenerate code."""
        status = state.get("qa_testing_status", "")
        if status != C.FEEDBACK:
            return C.APPROVED
        if state.get("qa_testing_guardrail_exhausted"):
            return C.APPROVED
        return C.FEEDBACK

    # ------------------------------------------------------------------
    # Deployment / GitHub publish (docs/GITHUB_MCP.md §6)
    # ------------------------------------------------------------------
    def deployment(self, state: SDLCState) -> SDLCState:
        """Publishes to the connected GitHub repo when one is available for
        this run's owner; otherwise falls back to the LLM-simulated
        deployment report so the app stays runnable with `MOCK_LLM=1` and no
        GitHub connection configured."""
        token = self._github_token_for(state)
        repo = state.get("github_repo")
        if repo and token:
            return self._publish_to_github(state, repo, token)
        return self._simulate_deployment(state)

    def _publish_to_github(self, state: SDLCState, repo: str, token: str) -> SDLCState:
        from src.sdlc.mcp.github_agent import GitHubPublishAgent

        logger.info(f"------- Publishing to GitHub repo {repo} -------")
        agent = GitHubPublishAgent(self.github_tool_caller)
        result = asyncio.run(
            agent.publish(
                task_id=self._task_id_for(state),
                project_name=state.get("project_name", "Project"),
                repo=repo,
                files=self._split_code_files(state.get("code_generated", "")),
                summary_sections={
                    "User Stories": self.utility.format_user_stories(state.get("user_stories")),
                    "Design Documents": self._design_doc_summary(state),
                    "Security Recommendations": state.get("security_recommendations", ""),
                    "Test Cases": state.get("test_cases", ""),
                    "QA Testing": state.get("qa_testing_comments", ""),
                },
                github_token=token,
            )
        )

        if not result.get("ok"):
            record_audit_event(
                owner_sub=state.get("owner_sub", ""),
                event_type="github_publish",
                detail={"repo": repo, "ok": False, "error": result.get("error")},
            )
            return new_state(
                state,
                deployment_status="failed",
                deployment_feedback=f"GitHub publish failed: {result.get('error')}",
                **{C.NEXT_NODE: C.DOWNLOAD_ARTIFACTS},
            )
        record_audit_event(
            owner_sub=state.get("owner_sub", ""),
            event_type="github_publish",
            detail={"repo": repo, "ok": True, "branch": result.get("branch"), "pr_url": result.get("pr_url")},
        )
        return new_state(
            state,
            deployment_status="success",
            deployment_feedback=f"Published branch {result['branch']} and opened draft PR.",
            github_pr_url=result.get("pr_url"),
            **{C.NEXT_NODE: C.DOWNLOAD_ARTIFACTS},
        )

    def _simulate_deployment(self, state: SDLCState) -> SDLCState:
        logger.info("------- Generating Deployment Simulation -------")
        code_generated = state.get("code_generated", "")
        prompt = f"""
You are a DevOps expert. Based on the following Python code, simulate the
deployment process and provide feedback.

CODE:
{code_generated}

Focus on:
1. Identifying potential deployment issues (missing dependencies, config errors).
2. Providing recommendations to resolve the issues.
3. Confirming whether the deployment is successful or needs further action.

Provide results in the format:
- Deployment Status: [Success/Failure]
- Feedback: [detailed feedback]
"""
        response = self.llm.invoke(prompt)
        deployment_feedback = response.content
        deployment_status = "success" if "SUCCESS" in deployment_feedback.upper() else "failed"

        return new_state(
            state,
            deployment_status=deployment_status,
            deployment_feedback=deployment_feedback,
            **{C.NEXT_NODE: C.DOWNLOAD_ARTIFACTS},
        )

    @staticmethod
    def _task_id_for(state: SDLCState) -> str:
        # Nodes don't otherwise receive task_id; derive a branch-safe suffix
        # from state so a repeat publish for the same run reuses one branch.
        owner_sub = state.get("owner_sub", "user")
        project = re.sub(r"[^a-zA-Z0-9]+", "-", state.get("project_name", "project")).strip("-").lower()
        return f"{owner_sub}:sdlc-{project or 'project'}"

    @staticmethod
    def _design_doc_summary(state: SDLCState) -> str:
        design_docs = state.get("design_documents")
        if not design_docs:
            return ""
        functional = getattr(design_docs, "functional", "")
        technical = getattr(design_docs, "technical", "")
        return f"### Functional\n{functional}\n\n### Technical\n{technical}"

    @staticmethod
    def _split_code_files(code: str) -> dict[str, str]:
        """Splits the "# FILE: <name>" delimited codegen output into a
        {path: content} map; falls back to a single `main.py` if the model
        didn't follow the format (e.g. `MockLLM`)."""
        markers = list(re.finditer(r"^#\s*FILE:\s*(\S+)\s*$", code, flags=re.MULTILINE))
        if not markers:
            return {"main.py": code}

        files: dict[str, str] = {}
        for i, marker in enumerate(markers):
            start = marker.end()
            end = markers[i + 1].start() if i + 1 < len(markers) else len(code)
            files[marker.group(1)] = code[start:end].strip("\n")
        return files