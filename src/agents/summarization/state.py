"""State definition for Summarization Agent."""

from typing import TypedDict, List
from langchain_core.messages import BaseMessage, AIMessage


class SummarizationState(TypedDict):
    """State for summarization agent."""

    # INPUT from calling agent
    chat_history: List[BaseMessage]
    """Full conversation history to be summarized."""

    chat_history_summarized: List[BaseMessage]
    """Previously summarized context (for 70/30 weighting)."""

    user_id: str
    """User identifier for ChromaDB storage."""

    session_id: str
    """Session identifier for ChromaDB storage."""

    agent_name: str
    """Name of the calling agent (e.g., 'interview_prep', 'resume_builder')."""

    save_to_db: bool
    """If True, store messages in ChromaDB. If False, skip DB storage."""

    # OUTPUT to calling agent
    summary_message: AIMessage
    """Compressed summary as AIMessage."""

    summary_heading: str
    """Brief heading for this conversation (10-15 words)."""
