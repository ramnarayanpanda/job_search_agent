"""
Resume Builder Agent State Definition
"""

from typing import TypedDict, List, Dict, Optional
from langchain_core.messages import BaseMessage


class ResumeBuilderState(TypedDict):
    """State for Resume Builder Agent"""

    # CORE (same as Interview Prep)
    chat_history: List[BaseMessage]
    """Full conversation history for this worker agent."""

    chat_history_summarized: List[BaseMessage]
    """Shortened conversation for LLM calls."""

    user_id: str
    """User identifier."""

    session_id: str
    """Session identifier."""

    # RESUME SPECIFIC
    resume_file_path: Optional[str]
    """Path to uploaded resume file (PDF/DOCX)."""

    current_resume_details: Optional[str]
    """Parsed text from uploaded resume (if exists)."""

    collected_details: Dict[str, str]
    """Details collected by LLM from conversation."""

    resume_format: str
    """Resume format (default: 'format1')."""

    follow_up_asked: bool
    """Whether mandatory follow-up question was asked after resume upload."""

    # ROUTING
    routing_decision: str
    """Routing decision: 'Answer Simple Question' | 'Build Resume' | 'Non-Resume Question'"""

    # ARTIFACTS
    pdf_path: Optional[str]
    """Path to generated resume PDF."""

    # STATUS
    agent_status: str
    """Agent status: 'active' | 'completed' | 'error'"""

    next_action: str
    """Next action after completion: 'continue' | 'return_to_orchestrator'"""
