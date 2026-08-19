"""Response schemas for the SDLC API."""
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class SDLCResponse(BaseModel):
    status: str = Field(..., description="ok | error | review_required | completed")
    message: str = Field(..., description="Human-readable status message")
    task_id: Optional[str] = None
    state: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class CodeFileEntry(BaseModel):
    name: str = Field(..., description="File path as parsed from the '# FILE:' marker, e.g. 'models/user.py'")
    content: str


class CodeFilesResponse(BaseModel):
    status: str = "ok"
    task_id: str
    files: List[CodeFileEntry] = Field(default_factory=list)