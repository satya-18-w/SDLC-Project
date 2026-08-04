"""Splits `generate_code`'s "# FILE: <name>" delimited output into a
{path: content} map. Shared between `CodingNode` (GitHub publish) and
`docker_publish` (image build) — both need the same generated-code shape."""
from __future__ import annotations

import re


def split_code_files(code: str) -> dict[str, str]:
    """Falls back to a single `main.py` if the model didn't follow the
    format (e.g. `MockLLM`)."""
    markers = list(re.finditer(r"^#\s*FILE:\s*(\S+)\s*$", code, flags=re.MULTILINE))
    if not markers:
        return {"main.py": code}

    files: dict[str, str] = {}
    for i, marker in enumerate(markers):
        start = marker.end()
        end = markers[i + 1].start() if i + 1 < len(markers) else len(code)
        files[marker.group(1)] = code[start:end].strip("\n")
    return files
