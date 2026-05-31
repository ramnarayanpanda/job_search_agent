"""
Orchestrator Agent State

State container for orchestrator workflow.
"""

from typing import TypedDict, List, Optional
from langchain_core.messages import BaseMessage


class OrchestratorState(TypedDict):
    """State for Orchestrator Agent workflow."""

    # CORE FIELDS
    chat_history: List[BaseMessage]
    """Full conversation history (for token counting, summarization)."""

    chat_history_summarized: List[BaseMessage]
    """Summarized conversation history (context for workers)."""

    user_id: str
    """User identifier."""

    user_name: str
    """User's name (from login)."""

    session_id: str
    """Session identifier."""

    # SESSION FLAGS
    is_new_user: bool
    """Flag indicating if this is first-time user."""

    # ROUTING FIELDS
    routing_decision: str
    """Routing decision: 'interview_prep', 'resume_builder', 'job_search', 'exit'."""

    current_user_input: str
    """Latest user message."""

    # STATUS FIELDS (from workers)
    agent_status: str
    """Agent status: 'active', 'completed', 'error'."""

    next_action: str
    """Next action: 'continue', 'return_to_orchestrator'."""
