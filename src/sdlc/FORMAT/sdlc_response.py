"""Response schemas for the SDLC API."""
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class SDLCResponse(BaseModel):
    status: str = Field(..., description="ok | error | review_required | completed")
    message: str = Field(..., description="Human-readable status message")
    task_id: Optional[str] = None
    state: Optional[Dict[str, Any]] = None
    error: Optional[str] = None