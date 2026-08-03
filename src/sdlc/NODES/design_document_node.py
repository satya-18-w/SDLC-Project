"""Design document generation nodes."""
from __future__ import annotations

from loguru import logger

from src.sdlc.STATE.state import SDLCState, DesignDocument, new_state
from src.sdlc.utils import constants as C
from src.sdlc.utils.Utility import Utility


class DesignDocumentNode:
    """Nodes that create and review functional + technical design documents."""

    def __init__(self, llm, memory=None):
        self.utility = Utility()
        self.llm = llm
        self.memory = memory

    def _context_facts(self, state: SDLCState, query: str) -> str:
        if not self.memory:
            return ""
        return self.memory.retrieve_context(
            owner_sub=state.get("owner_sub", ""),
            project_name=state.get("project_name", ""),
            query=query,
            fact_types=["decision", "convention"],
        )

    def create_design_documents(self, state: SDLCState) -> SDLCState:
        """Generate functional and technical design documents as Markdown."""
        logger.info("----- Creating Design Document -----")
        requirements = state.get("requirements", [])
        user_stories = state.get("user_stories")
        project_name = state.get("project_name", "Project")
        design_feedback = state.get("design_documents_feedback", "") or None
        context_facts = self._context_facts(
            state, query=f"{project_name} {self.utility.format_list(requirements)}"
        )

        functional_documents = self.generate_functional_design(
            project_name=project_name,
            requirements=requirements,
            user_stories=user_stories,
            design_feedback=design_feedback,
            context_facts=context_facts,
        )
        technical_documents = self.generate_technical_design(
            project_name=project_name,
            requirements=requirements,
            user_stories=user_stories,
            design_feedback=design_feedback,
            context_facts=context_facts,
        )

        if self.memory:
            self.memory.write_fact(
                owner_sub=state.get("owner_sub", ""),
                project_name=project_name,
                fact_type="decision",
                node=C.CREATE_DESIGN_DOCUMENTS,
                content=f"{functional_documents}\n\n{technical_documents}",
            )

        return new_state(
            state,
            design_documents=DesignDocument(
                functional=functional_documents,
                technical=technical_documents,
            ),
            design_documents_review_status="",
            design_documents_feedback="",
            **{C.NEXT_NODE: C.REVIEW_DESIGN_DOCUMENTS},
        )

    def generate_functional_design(
        self,
        project_name: str,
        requirements,
        user_stories,
        design_feedback,
        context_facts: str = "",
    ) -> str:
        logger.info("----- Generating Functional Design Document -----")
        prompt = f"""
Create a comprehensive functional design document for {project_name} in Markdown.
Use proper Markdown syntax (headers, tables, bullet lists, code blocks where appropriate).

Requirements:
{self.utility.format_list(requirements)}

User Stories:
{self.utility.format_user_stories(user_stories)}

{f"When creating this document, incorporate the following feedback: {design_feedback}" if design_feedback else ""}
{context_facts}

The document MUST contain exactly these sections:
# Functional Design Document: {project_name}

## 1. Introduction and Purpose
## 2. Project Scope
## 3. User Roles and Permissions
## 4. Functional Requirement Breakdown
## 5. User Interface Design Guidelines
## 6. Business Process Flows
## 7. Data Entities and Relationships
## 8. Validation Rules
## 9. Reporting Requirements
## 10. Integration Points

Maintain proper Markdown throughout. Do not invent requirements that were not provided.
"""
        response = self.llm.invoke(prompt)
        return response.content

    def generate_technical_design(
        self,
        project_name: str,
        requirements,
        user_stories,
        design_feedback,
        context_facts: str = "",
    ) -> str:
        logger.info("----- Generating Technical Design Document -----")
        prompt = f"""
Create a comprehensive technical design document for {project_name} in Markdown.
Use proper Markdown syntax (headers, tables, code blocks) and describe diagrams in text form.

Requirements:
{self.utility.format_list(requirements)}

User Stories:
{self.utility.format_user_stories(user_stories)}

{f"When creating this document, incorporate the following feedback: {design_feedback}" if design_feedback else ""}
{context_facts}

The document MUST contain exactly these sections:
# Technical Design Document: {project_name}

## 1. System Architecture
## 2. Technology Stack and Justification
## 3. Database Schema
## 4. API Specifications
## 5. Security Considerations
## 6. Performance Considerations
## 7. Scalability Approach
## 8. Deployment Strategy
## 9. Third-party Integrations
## 10. Development, Testing, and Deployment Environments

For code examples use ```language-name fences. For schemas use Markdown tables.
Maintain proper Markdown throughout. Do not invent technologies that were not requested.
"""
        response = self.llm.invoke(prompt)
        return response.content

    def review_design_documents(self, state: SDLCState) -> SDLCState:
        """Review gate for design documents; router reads the review status and
        the guardrail counters set by ``GraphExecutor._apply_review``."""
        return state

    def revise_design_documents(self, state: SDLCState) -> SDLCState:
        """Apply reviewer feedback before regeneration (pass-through node)."""
        return state

    def review_design_documents_router(self, state: SDLCState) -> str:
        status = state.get("design_documents_review_status", "")
        if status != C.FEEDBACK:
            return C.APPROVED
        if state.get("design_documents_guardrail_exhausted"):
            return C.APPROVED
        return C.FEEDBACK