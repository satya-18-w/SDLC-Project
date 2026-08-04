"""Heuristic Dockerfile generation for a completed run's generated code
(docs/BLUEPRINT_V3.md §7.3, "Python/FastAPI-only for a v1").

Pure string logic, no Docker involved — `generate_code` never emits a
`requirements.txt` today, so this bridges that gap with a best-effort
dependency guess from the code's own imports rather than blocking the
whole Docker feature on a codegen change. Swap for something smarter (a
real dependency resolver, multi-language support) once §2.5's multi-stack
codegen lands.
"""
from __future__ import annotations

import re

_BASE_IMAGE = "python:3.12-slim"


def _install_step(files: dict[str, str], combined: str) -> str:
    if "requirements.txt" in files:
        return "COPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\n"
    if re.search(r"^\s*(from|import)\s+fastapi\b", combined, re.MULTILINE):
        return "RUN pip install --no-cache-dir fastapi \"uvicorn[standard]\"\n"
    if re.search(r"^\s*(from|import)\s+flask\b", combined, re.MULTILINE):
        return "RUN pip install --no-cache-dir flask\n"
    return ""


def _entrypoint(files: dict[str, str]) -> str:
    if "main.py" in files:
        entry = "main.py"
    else:
        py_files = sorted(f for f in files if f.endswith(".py"))
        if not py_files:
            raise ValueError("No Python entrypoint found in generated files")
        entry = py_files[0]

    module = entry[:-3]
    if re.search(r"\bFastAPI\s*\(", files[entry]):
        return f'CMD ["uvicorn", "{module}:app", "--host", "0.0.0.0", "--port", "8000"]\n'
    return f'CMD ["python", "{entry}"]\n'


def generate_dockerfile(files: dict[str, str]) -> str:
    """Builds a Dockerfile for a `{path: content}` map of generated files
    (the same shape `CodingNode._split_code_files` produces)."""
    combined = "\n".join(files.values())
    install_step = _install_step(files, combined)
    entrypoint = _entrypoint(files)

    return (
        f"FROM {_BASE_IMAGE}\n"
        "WORKDIR /app\n"
        f"{install_step}"
        "COPY . .\n"
        "EXPOSE 8000\n"
        f"{entrypoint}"
    )
