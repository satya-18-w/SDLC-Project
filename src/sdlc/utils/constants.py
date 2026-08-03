"""Single source of truth for state keys and graph node names.

Using string literals duplicated across modules caused cascading typos that
broke the workflow. All node names and state-keys are defined here.
"""

# ---------------------------------------------------------------------------
# Graph node names
# ---------------------------------------------------------------------------
INITIALIZE_PROJECT = "initialize_project"
GET_USER_REQUIREMENTS = "get_user_requirements"
GENERATE_USER_STORIES = "generate_user_stories"
REVIEW_USER_STORIES = "review_user_stories"
REVISE_USER_STORIES = "revise_user_stories"
CREATE_DESIGN_DOCUMENTS = "create_design_documents"
REVIEW_DESIGN_DOCUMENTS = "review_design_documents"
REVISE_DESIGN_DOCUMENTS = "revise_design_documents"
GENERATE_CODE = "generate_code"
CODE_REVIEW = "code_review"
FIX_CODE = "fix_code"
SECURITY_RECOMMENDATIONS = "security_review_recommendations"
SECURITY_REVIEW = "security_review"
FIX_CODE_AFTER_SECURITY_REVIEW = "fix_code_after_security_review"
WRITE_TEST_CASES = "write_test_cases"
REVIEW_TEST_CASES = "review_test_cases"
REVISE_TEST_CASES = "revise_test_cases"
QA_TESTING = "qa_testing"
QA_REVIEW = "qa_review"
DEPLOYMENT = "deployment"
DOWNLOAD_ARTIFACTS = "download_artifacts"

START = "__start__"
END = "__end__"

# ---------------------------------------------------------------------------
# Review type identifiers (used by the API/executor to address a review gate)
# ---------------------------------------------------------------------------
REVIEW_USER_STORIES = "review_user_stories"
REVIEW_DESIGN_DOCUMENTS = "review_design_documents"
REVIEW_CODE = "review_code"
REVIEW_SECURITY_RECOMMENDATIONS = "review_security_recommendations"
REVIEW_TEST_CASES = "review_test_cases"
REVIEW_QA_TESTING = "review_qa_testing"

# ---------------------------------------------------------------------------
# Review status values
# ---------------------------------------------------------------------------
APPROVED = "approved"
FEEDBACK = "feedback"

# ---------------------------------------------------------------------------
# Revision guardrails
# ---------------------------------------------------------------------------
# Max number of FEEDBACK round-trips a gate allows before it is force-approved
# so revise loops terminate deterministically instead of running forever.
MAX_REVISIONS = 3

# ---------------------------------------------------------------------------
# State / node scheduling keys
# ---------------------------------------------------------------------------
NEXT_NODE = "next_node"

REGION_FIELDS = {
    "next_node": NEXT_NODE,
    "owner_sub": "owner_sub",
    "project_name": "project_name",
    "requirements": "requirements",
    "user_stories": "user_stories",
    "user_stories_feedback": "user_stories_feedback",
    "user_stories_review_status": "user_stories_review_status",
    "user_stories_revision_count": "user_stories_revision_count",
    "user_stories_guardrail_exhausted": "user_stories_guardrail_exhausted",
    "design_documents": "design_documents",
    "design_documents_feedback": "design_documents_feedback",
    "design_documents_review_status": "design_documents_review_status",
    "design_documents_revision_count": "design_documents_revision_count",
    "design_documents_guardrail_exhausted": "design_documents_guardrail_exhausted",
    "code_generated": "code_generated",
    "code_review_comments": "code_review_comments",
    "code_review_feedback": "code_review_feedback",
    "code_review_status": "code_review_status",
    "code_review_revision_count": "code_review_revision_count",
    "code_review_guardrail_exhausted": "code_review_guardrail_exhausted",
    "security_recommendations": "security_recommendations",
    "security_review_status": "security_review_status",
    "security_review_feedback": "security_review_feedback",
    "security_review_revision_count": "security_review_revision_count",
    "security_review_guardrail_exhausted": "security_review_guardrail_exhausted",
    "security_scan_results": "security_scan_results",
    "security_scan_sandbox_used": "security_scan_sandbox_used",
    "test_cases": "test_cases",
    "test_cases_review_status": "test_cases_review_status",
    "test_cases_review_feedback": "test_cases_review_feedback",
    "test_cases_revision_count": "test_cases_revision_count",
    "test_cases_guardrail_exhausted": "test_cases_guardrail_exhausted",
    "qa_testing_comments": "qa_testing_comments",
    "qa_testing_status": "qa_testing_status",
    "qa_testing_feedback": "qa_testing_feedback",
    "qa_testing_revision_count": "qa_testing_revision_count",
    "qa_testing_guardrail_exhausted": "qa_testing_guardrail_exhausted",
    "qa_testing_results": "qa_testing_results",
    "qa_testing_sandbox_used": "qa_testing_sandbox_used",
    "deployment_status": "deployment_status",
    "deployment_feedback": "deployment_feedback",
    "artifacts": "artifacts",
    "github_repo": "github_repo",
    "github_pr_url": "github_pr_url",
}