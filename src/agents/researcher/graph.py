"""Research Agent graph definition."""

from langgraph.graph import StateGraph, END

from .state import ResearchState
from .nodes import initialize_chains, break_down_topics, parallel_web_search, synthesize_results


def create_research_agent():
    """
    Create the research agent subgraph.

    This agent is meant to be used as a subgraph node in parent agents.
    It breaks down conversation into topics, performs parallel searches, and synthesizes results.

    Returns:
        Compiled StateGraph
    """
    # Initialize chains ONCE before creating graph
    initialize_chains()

    workflow = StateGraph(ResearchState)

    # Add nodes
    workflow.add_node("breakdown", break_down_topics)
    workflow.add_node("search", parallel_web_search)
    workflow.add_node("synthesize", synthesize_results)

    # Define flow
    workflow.set_entry_point("breakdown")
    workflow.add_edge("breakdown", "search")
    workflow.add_edge("search", "synthesize")
    workflow.add_edge("synthesize", END)

    return workflow.compile()
