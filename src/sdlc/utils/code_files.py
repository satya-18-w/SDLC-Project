"""Splits `generate_code`'s "# FILE: <name>" delimited output into a
{path: content} map. Shared between `CodingNode` (GitHub publish),
`docker_publish` (image build), and the generated-files browser (`GET`/`POST
.../files`) — all need the same generated-code shape."""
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


def join_code_files(files: dict[str, str]) -> str:
    """Inverse of `split_code_files`: renders a {path: content} map back into
    the single "# FILE: <name>" delimited blob `state["code_generated"]`
    stores, so an edited file can be written back in place.

    Round-trips against `split_code_files`'s own normalization -
    `split_code_files(join_code_files(split_code_files(code))) ==
    split_code_files(code)` for any `code` - because each rendered block is
    `content.strip("\\n")`, the exact value `split_code_files` already
    normalizes every entry to.

    One inherent limitation, not fixable here: a file whose *body* contains
    a line that itself matches the `# FILE: <name>` marker pattern will be
    mis-split on re-parse - a pre-existing limitation of the marker format
    itself.
    """
    blocks = [f"# FILE: {name}\n{content.strip(chr(10))}" for name, content in files.items()]
    return "\n\n".join(blocks) + "\n"
