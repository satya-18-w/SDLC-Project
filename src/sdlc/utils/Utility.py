"""Formatting helpers shared across nodes and prompts."""
from __future__ import annotations

from typing import Any, Iterable


class Utility:
    def __init__(self) -> None:
        pass

    def format_list(self, items: Iterable[str]) -> str:
        return "\n".join(f"- {item}" for item in items)

    @staticmethod
    def _story_fields(story: Any) -> dict:
        if hasattr(story, "model_dump"):
            return story.model_dump()
        if hasattr(story, "__dict__"):
            return vars(story)
        if isinstance(story, dict):
            return story
        return {}

    def format_user_stories(self, stories: Any) -> str:
        """Format a UserStoryList / list of stories / raw dict for prompts and markdown."""
        if hasattr(stories, "model_dump"):
            data = stories.model_dump()
            stories = data.get("user_stories", data)
        elif isinstance(stories, dict) and "user_stories" in stories:
            stories = stories["user_stories"]

        if isinstance(stories, dict):
            stories = [stories]
        if stories is None:
            return ""

        lines: list[str] = []
        for story in stories:
            f = self._story_fields(story)
            if not f:
                continue
            lines.append(
                f"- ID: {f.get('id', 'N/A')}\n"
                f"  Title: {f.get('title', 'N/A')}\n"
                f"  Description: {f.get('description', 'N/A')}\n"
                f"  Priority: {f.get('priority', 'N/A')}\n"
                f"  Acceptance Criteria: {f.get('acceptance_criteria', 'N/A')}"
            )
        return "\n".join(lines)