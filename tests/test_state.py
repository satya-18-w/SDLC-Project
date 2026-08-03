"""Tests for state serialization and rehydration."""
from src.sdlc.STATE.state import (
    CustomEncoder,
    DesignDocument,
    SDLCState,
    UserStory,
    UserStoryList,
    state_from_dict,
    state_to_dict,
)
import json


def _sample_state() -> SDLCState:
    return {
        "project_name": "Shop",
        "requirements": ["browse", "checkout"],
        "user_stories": UserStoryList(
            user_stories=[
                UserStory(
                    id=1,
                    title="Browse",
                    description="As a user I want to browse.",
                    priority=1,
                    acceptance_criteria="List shown.",
                )
            ]
        ),
        "design_documents": DesignDocument(functional="#F", technical="#T"),
        "code_generated": "print(1)",
        "artifacts": {"Generated_Code": "artifacts/Shop/Generated_Code.md"},
    }


def test_state_to_dict_serializes_models():
    d = state_to_dict(_sample_state())
    assert isinstance(d["user_stories"], dict)
    assert d["user_stories"]["user_stories"][0]["title"] == "Browse"
    assert isinstance(d["design_documents"], dict)


def test_state_to_dict_json_safe():
    d = state_to_dict(_sample_state())
    json.dumps(d)  # must not raise


def test_state_from_dict_rehydrates_models():
    raw = state_to_dict(_sample_state())
    state = state_from_dict(raw)
    assert isinstance(state["user_stories"], UserStoryList)
    assert isinstance(state["design_documents"], DesignDocument)
    assert state["user_stories"].user_stories[0].id == 1


def test_custom_encoder_handles_pydantic():
    encoded = json.dumps({"us": _sample_state()["user_stories"]}, cls=CustomEncoder)
    assert "Browse" in encoded
