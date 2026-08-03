"""Builds the LangGraph StateGraph for the SDLC workflow."""
from __future__ import annotations

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from src.sdlc.NODES.coding_node import CodingNode
from src.sdlc.NODES.design_document_node import DesignDocumentNode
from src.sdlc.NODES.markdown_node import MarkdownArtifactsNode
from src.sdlc.NODES.requirements_node import ProjectRequirementNode
from src.sdlc.STATE.state import SDLCState
from src.sdlc.utils import constants as C


class GraphBuilder:
    """Factory that registers all nodes/edges and compiles the SDLC graph."""

    # Nodes where execution must halt for human review / input.
    INTERRUPT_BEFORE = [
        C.GET_USER_REQUIREMENTS,
        C.REVIEW_USER_STORIES,
        C.REVIEW_DESIGN_DOCUMENTS,
        C.CODE_REVIEW,
        C.SECURITY_REVIEW,
        C.REVIEW_TEST_CASES,
        C.QA_REVIEW,
    ]

    def __init__(
        self,
        llm,
        github_tool_caller=None,
        github_token_resolver=None,
        sandbox=None,
        memory=None,
    ) -> None:
        self.llm = llm
        self.github_tool_caller = github_tool_caller
        self.github_token_resolver = github_token_resolver
        self.sandbox = sandbox
        self.memory_service = memory
        self.memory = MemorySaver()
        self.builder = StateGraph(SDLCState)

    def build_sdlc_graph(self) -> None:
        """Register every node and edge of the workflow."""
        pr_node = ProjectRequirementNode(self.llm)
        dd_node = DesignDocumentNode(self.llm, memory=self.memory_service)
        code_node = CodingNode(
            self.llm,
            github_tool_caller=self.github_tool_caller,
            github_token_resolver=self.github_token_resolver,
            sandbox=self.sandbox,
            memory=self.memory_service,
        )
        md_node = MarkdownArtifactsNode()

        # ---- Nodes ----
        self.builder.add_node(C.INITIALIZE_PROJECT, pr_node.initialize_project)
        self.builder.add_node(C.GET_USER_REQUIREMENTS, pr_node.get_user_requirements)
        self.builder.add_node(C.GENERATE_USER_STORIES, pr_node.generate_user_stories)
        self.builder.add_node(C.REVIEW_USER_STORIES, pr_node.review_user_stories)
        self.builder.add_node(C.REVISE_USER_STORIES, pr_node.revise_user_stories)

        self.builder.add_node(C.CREATE_DESIGN_DOCUMENTS, dd_node.create_design_documents)
        self.builder.add_node(C.REVIEW_DESIGN_DOCUMENTS, dd_node.review_design_documents)
        self.builder.add_node(C.REVISE_DESIGN_DOCUMENTS, dd_node.revise_design_documents)

        self.builder.add_node(C.GENERATE_CODE, code_node.generate_code)
        self.builder.add_node(C.CODE_REVIEW, code_node.code_review)
        self.builder.add_node(C.FIX_CODE, code_node.fix_code)
        self.builder.add_node(C.SECURITY_RECOMMENDATIONS, code_node.security_review_recommendations)
        self.builder.add_node(C.SECURITY_REVIEW, code_node.security_review)
        self.builder.add_node(C.FIX_CODE_AFTER_SECURITY_REVIEW, code_node.fix_code_after_security_review)

        self.builder.add_node(C.WRITE_TEST_CASES, code_node.write_test_cases)
        self.builder.add_node(C.REVIEW_TEST_CASES, code_node.review_test_cases)
        self.builder.add_node(C.REVISE_TEST_CASES, code_node.revise_test_cases)

        self.builder.add_node(C.QA_TESTING, code_node.qa_testing)
        self.builder.add_node(C.QA_REVIEW, code_node.qa_review)
        self.builder.add_node(C.DEPLOYMENT, code_node.deployment)
        self.builder.add_node(C.DOWNLOAD_ARTIFACTS, md_node.generate_markdown_artifacts)

        # ---- Edges ----
        self.builder.add_edge(START, C.INITIALIZE_PROJECT)
        self.builder.add_edge(C.INITIALIZE_PROJECT, C.GET_USER_REQUIREMENTS)
        self.builder.add_edge(C.GET_USER_REQUIREMENTS, C.GENERATE_USER_STORIES)
        self.builder.add_edge(C.GENERATE_USER_STORIES, C.REVIEW_USER_STORIES)
        self.builder.add_conditional_edges(
            C.REVIEW_USER_STORIES,
            pr_node.review_user_stories_router,
            {C.APPROVED: C.CREATE_DESIGN_DOCUMENTS, C.FEEDBACK: C.REVISE_USER_STORIES},
        )
        self.builder.add_edge(C.REVISE_USER_STORIES, C.GENERATE_USER_STORIES)

        self.builder.add_edge(C.CREATE_DESIGN_DOCUMENTS, C.REVIEW_DESIGN_DOCUMENTS)
        self.builder.add_conditional_edges(
            C.REVIEW_DESIGN_DOCUMENTS,
            dd_node.review_design_documents_router,
            {C.APPROVED: C.GENERATE_CODE, C.FEEDBACK: C.REVISE_DESIGN_DOCUMENTS},
        )
        self.builder.add_edge(C.REVISE_DESIGN_DOCUMENTS, C.CREATE_DESIGN_DOCUMENTS)

        self.builder.add_edge(C.GENERATE_CODE, C.CODE_REVIEW)
        self.builder.add_conditional_edges(
            C.CODE_REVIEW,
            code_node.code_review_router,
            {C.APPROVED: C.SECURITY_RECOMMENDATIONS, C.FEEDBACK: C.FIX_CODE},
        )
        self.builder.add_edge(C.FIX_CODE, C.GENERATE_CODE)

        self.builder.add_edge(C.SECURITY_RECOMMENDATIONS, C.SECURITY_REVIEW)
        self.builder.add_conditional_edges(
            C.SECURITY_REVIEW,
            code_node.security_review_router,
            {C.APPROVED: C.WRITE_TEST_CASES, C.FEEDBACK: C.FIX_CODE_AFTER_SECURITY_REVIEW},
        )
        self.builder.add_edge(C.FIX_CODE_AFTER_SECURITY_REVIEW, C.GENERATE_CODE)

        self.builder.add_edge(C.WRITE_TEST_CASES, C.REVIEW_TEST_CASES)
        self.builder.add_conditional_edges(
            C.REVIEW_TEST_CASES,
            code_node.review_test_cases_router,
            {C.APPROVED: C.QA_TESTING, C.FEEDBACK: C.REVISE_TEST_CASES},
        )
        self.builder.add_edge(C.REVISE_TEST_CASES, C.WRITE_TEST_CASES)

        self.builder.add_edge(C.QA_TESTING, C.QA_REVIEW)
        self.builder.add_conditional_edges(
            C.QA_REVIEW,
            code_node.qa_review_router,
            {C.APPROVED: C.DEPLOYMENT, C.FEEDBACK: C.GENERATE_CODE},
        )
        self.builder.add_edge(C.DEPLOYMENT, C.DOWNLOAD_ARTIFACTS)
        self.builder.add_edge(C.DOWNLOAD_ARTIFACTS, END)

    def setup_graph(self):
        """Compile the graph with interrupts at the human-in-the-loop gates."""
        self.build_sdlc_graph()
        self._self_check()
        return self.builder.compile(
            interrupt_before=self.INTERRUPT_BEFORE,
            checkpointer=self.memory,
        )

    def _self_check(self) -> None:
        """Fail fast if a conditional-edge router targets an unregistered node.

        Catches the class of bug where a router dict references a node name
        that was renamed/removed/typoed elsewhere, which otherwise only
        surfaces at runtime when that branch is first taken.
        """
        graph = self.builder
        node_names = set(graph.nodes.keys()) | {C.START, C.END}
        for source, branches in getattr(graph, "branches", {}).items():
            for router_name, branch in branches.items():
                targets = getattr(branch, "ends", None) or {}
                target_names = targets.values() if isinstance(targets, dict) else targets
                for target in target_names:
                    if target not in node_names:
                        raise ValueError(
                            f"Graph self-check failed: router on '{source}' "
                            f"references unregistered node '{target}'"
                        )

    def save_graph(self, graph) -> None:
        """Persist a Mermaid PNG of the graph for documentation (best effort)."""
        try:
            img = graph.get_graph().draw_mermaid_png()
            with open("workflow_graph.png", "wb") as f:
                f.write(img)
        except Exception:  # pragma: no cover - offline/dev env
            pass