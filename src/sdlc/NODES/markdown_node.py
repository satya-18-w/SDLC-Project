"""Artifact generation: writes Markdown files per SDLC stage into an artifacts dir."""
from __future__ import annotations

import os

from loguru import logger

from src.sdlc.STATE.state import SDLCState
from src.sdlc.utils import constants as C
from src.sdlc.utils.Utility import Utility


class MarkdownArtifactsNode:
    """Generates Markdown artifacts for requirements, stories, designs, code, etc."""

    def __init__(self) -> None:
        self.utility = Utility()

    def generate_markdown_artifacts(self, state: SDLCState) -> SDLCState:
        project_name = state.get("project_name", "Project")
        artifacts_dir = state.get("artifacts_dir") or os.path.join("artifacts", project_name)
        os.makedirs(artifacts_dir, exist_ok=True)

        paths: dict[str, str | None] = {
            "Project_Requirements": None,
            "User_Stories": None,
            "Design_Documents": None,
            "Generated_Code": None,
            "Security_Recommendations": None,
            "Test_Cases": None,
            "QA_Testing_Comments": None,
            "Deployment_Feedback": None,
        }

        # Project Requirements
        requirements = state.get("requirements", [])
        paths["Project_Requirements"] = self._write(
            artifacts_dir,
            "Project_Requirements.md",
            f"# Project Requirements for {project_name}\n\n"
            f"## Requirements:\n{self.utility.format_list(requirements)}",
        )

        # User Stories
        user_stories = state.get("user_stories")
        if user_stories:
            paths["User_Stories"] = self._write(
                artifacts_dir,
                "User_Stories.md",
                f"# User Stories for {project_name}\n\n"
                f"{self.utility.format_user_stories(user_stories)}",
            )

        # Design Documents
        design_docs = state.get("design_documents")
        if design_docs:
            functional = getattr(design_docs, "functional", "")
            technical = getattr(design_docs, "technical", "")
            paths["Design_Documents"] = self._write(
                artifacts_dir,
                "Design_Documents.md",
                f"# Design Documents for {project_name}\n\n"
                f"## Functional Design Document\n{functional}"
                f"\n\n## Technical Design Document\n{technical}",
            )

        # Generated Code
        code_generated = state.get("code_generated")
        if code_generated:
            paths["Generated_Code"] = self._write(
                artifacts_dir,
                "Generated_Code.md",
                f"# Generated Code for {project_name}\n\n{code_generated}",
            )

        # Security Recommendations
        security = state.get("security_recommendations")
        if security:
            paths["Security_Recommendations"] = self._write(
                artifacts_dir,
                "Security_Recommendations.md",
                f"# Security Recommendations for {project_name}\n\n{security}",
            )

        # Test Cases
        test_cases = state.get("test_cases")
        if test_cases:
            paths["Test_Cases"] = self._write(
                artifacts_dir,
                "Test_Cases.md",
                f"# Test Cases for {project_name}\n\n{test_cases}",
            )

        # QA Testing Comments
        qa_comments = state.get("qa_testing_comments")
        if qa_comments:
            paths["QA_Testing_Comments"] = self._write(
                artifacts_dir,
                "QA_Testing_Comments.md",
                f"# QA Testing Comments for {project_name}\n\n{qa_comments}",
            )

        # Deployment Feedback
        deployment_feedback = state.get("deployment_feedback")
        if deployment_feedback:
            paths["Deployment_Feedback"] = self._write(
                artifacts_dir,
                "Deployment_Feedback.md",
                f"# Deployment Feedback for {project_name}\n\n{deployment_feedback}",
            )

        new_state = dict(state)
        new_state["artifacts"] = paths
        new_state[C.NEXT_NODE] = C.END
        logger.info(f"Markdown artifacts generated in folder: {artifacts_dir}")
        return new_state

    @staticmethod
    def _write(directory: str, filename: str, content: str) -> str:
        path = os.path.join(directory, filename)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path