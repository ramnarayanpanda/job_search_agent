"""State definition for Research Agent."""

from typing import TypedDict, List, Dict
from langchain_core.messages import BaseMessage


class ResearchState(TypedDict):
    """State for research agent subgraph."""

    # INPUT from parent agent (universal input)
    chat_history_summarized: List[BaseMessage]
    """Conversation context from parent agent."""

    # INTERMEDIATE processing
    sub_topics: List[str]
    """Broken down research topics for parallel searching (max 3)."""

    search_results: List[Dict[str, str]]
    """Raw search results from parallel searches.
    Format: [{"topic": "...", "result": "..."}, ...]
    """

    # OUTPUT to parent agent
    synthesized_summary: str
    """Final coherent summary combining all search results."""

    sources: List[str]
    """List of source URLs/references used."""

    research_successful: bool
    """Indicates if research completed successfully."""
