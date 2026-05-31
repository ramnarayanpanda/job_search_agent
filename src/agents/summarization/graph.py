"""Summarization Agent graph definition."""

from langgraph.graph import StateGraph, END

from .state import SummarizationState
from .nodes import initialize_chains, generate_summary, store_in_chromadb


def create_summarization_agent():
    """
    Create the summarization agent.

    Generates summary with conditional DB storage.

    Returns:
        Compiled StateGraph
    """
    # Initialize chains ONCE before creating graph
    initialize_chains()

    workflow = StateGraph(SummarizationState)

    # Add nodes
    workflow.add_node("generate_summary", generate_summary)
    workflow.add_node("store_db", store_in_chromadb)

    # Entry point
    workflow.set_entry_point("generate_summary")

    # Conditional: only store in DB if save_to_db=True
    workflow.add_conditional_edges(
        "generate_summary",
        lambda state: "store_db" if state.get("save_to_db", False) else END,
        {
            "store_db": "store_db",
            END: END
        }
    )

    # After DB storage, end
    workflow.add_edge("store_db", END)

    return workflow.compile()
