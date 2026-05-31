"""
Interview Prep Agent State Definition
"""

from typing import TypedDict, List, Optional
from langchain_core.messages import BaseMessage


class InterviewPrepState(TypedDict):
    """State for Interview Preparation Agent"""

    # CORE
    chat_history: List[BaseMessage]
    """Full conversation history for this worker agent."""

    chat_history_summarized: List[BaseMessage]
    """Shortened conversation for LLM calls (becomes single summary message after summarization)."""

    user_id: str
    """User identifier."""

    session_id: str
    """Session identifier."""

    # ROUTING
    routing_decision: str
    """Routing decision: 'Answer Simple Question' | 'Research Deep Dive' | 'Non-Interview Question'"""

    # STATUS
    agent_status: str
    """Agent status: 'active' | 'completed' | 'error'"""

    next_action: str
    """Next action after completion: 'continue' | 'return_to_orchestrator'"""
