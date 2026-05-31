"""
Job Search Agent Graph

LangGraph workflow for job search agent.
"""

import logging
from langgraph.graph import StateGraph, END
from src.agents.job_search.state import JobSearchState
from src.agents.job_search.nodes import (
    initialize_chains,
    node_router,
    node_answer_simple_question,
    node_job_search,
    node_check_tokens,
    node_handoff_summarizer,
    node_exit
)

logger = logging.getLogger(__name__)


def create_job_search_agent():
    """
    Create and compile Job Search Agent workflow.

    Returns:
        Compiled LangGraph workflow
    """
    # Initialize chains ONCE before creating graph
    initialize_chains()

    workflow = StateGraph(JobSearchState)

    # Add nodes
    workflow.add_node("router", node_router)
    workflow.add_node("answer_simple", node_answer_simple_question)
    workflow.add_node("job_search", node_job_search)
    workflow.add_node("check_tokens", node_check_tokens)
    workflow.add_node("handoff_summarizer", node_handoff_summarizer)
    workflow.add_node("exit", node_exit)

    # Entry point
    workflow.set_entry_point("router")

    # Router returns next node name directly
    workflow.add_conditional_edges(
        "router",
        lambda state: state.get("routing_decision", "node_exit"),
        {
            "node_answer_simple": "answer_simple",
            "node_job_search": "job_search",
            "node_exit": "exit"
        }
    )

    # After answering or job search, check tokens
    workflow.add_edge("answer_simple", "check_tokens")
    workflow.add_edge("job_search", "check_tokens")

    # Token check routing
    workflow.add_conditional_edges(
        "check_tokens",
        lambda state: state.get("routing_decision", "node_router"),
        {
            "node_handoff_summarizer": "handoff_summarizer",
            "node_router": "router"
        }
    )

    # After summarization, loop back to router
    workflow.add_edge("handoff_summarizer", "router")

    # Exit ends the graph
    workflow.add_edge("exit", END)

    logger.info("Job Search Agent graph created successfully")

    return workflow.compile()
