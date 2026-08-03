"""Structured results from a sandboxed execution (docs/SANDBOX.md §3, §6)."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass

# Logs are truncated to a fixed byte budget before entering graph state.
MAX_LOG_BYTES = 64_000


@dataclass(frozen=True)
class ResourceLimits:
    memory: str = "512m"
    cpus: float = 1.0
    timeout_s: int = 120


DEFAULT_LIMITS = ResourceLimits()


@dataclass
class SandboxResult:
    exit_code: int
    stdout: str
    stderr: str
    duration_s: float
    timed_out: bool = False


@dataclass
class TestCaseResult:
    name: str
    passed: bool
    message: str = ""

    def to_dict(self) -> dict:
        return {"name": self.name, "passed": self.passed, "message": self.message}


def truncate(text: str, limit: int = MAX_LOG_BYTES) -> str:
    data = text.encode("utf-8", errors="replace")
    if len(data) <= limit:
        return text
    return data[:limit].decode("utf-8", errors="ignore") + "\n... [truncated]"


def parse_junit_xml(xml_text: str) -> list[TestCaseResult]:
    """Parses a `pytest --junitxml` report into per-test pass/fail results."""
    xml_text = xml_text.strip()
    if not xml_text:
        return []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []

    results: list[TestCaseResult] = []
    for case in root.iter("testcase"):
        classname = case.get("classname", "")
        name = case.get("name", "")
        full_name = f"{classname}::{name}" if classname else name

        failure = case.find("failure")
        error = case.find("error")
        skipped = case.find("skipped")
        if failure is not None or error is not None:
            node = failure if failure is not None else error
            message = (node.get("message") or "").strip() or (node.text or "").strip()
            results.append(TestCaseResult(name=full_name, passed=False, message=message))
        elif skipped is not None:
            message = (skipped.get("message") or "").strip()
            results.append(TestCaseResult(name=full_name, passed=False, message=f"skipped: {message}"))
        else:
            results.append(TestCaseResult(name=full_name, passed=True))
    return results
