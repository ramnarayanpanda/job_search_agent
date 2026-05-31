"""
Resume Builder Agent Graph

Clean, simple LangGraph workflow.
"""

import logging
from langgraph.graph import StateGraph, END
from src.agents.resume_builder.state import ResumeBuilderState
from src.agents.resume_builder.nodes import (
    initialize_chains,
    node_router,
    node_answer_simple_question,
    node_extract_resume,
    node_build_resume,
    node_check_tokens,
    node_handoff_summarizer,
    node_exit
)

logger = logging.getLogger(__name__)


def create_resume_builder_agent():
    """
    Create and compile Resume Builder Agent workflow.

    Returns:
        Compiled LangGraph workflow
    """
    # Initialize chains ONCE before creating graph
    initialize_chains()

    workflow = StateGraph(ResumeBuilderState)

    # Add nodes
    workflow.add_node("router", node_router)
    workflow.add_node("answer_simple", node_answer_simple_question)
    workflow.add_node("extract_resume", node_extract_resume)
    workflow.add_node("build_resume", node_build_resume)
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
            "node_build_resume": "extract_resume",
            "node_exit": "exit"
        }
    )

    # Extract resume runs before build_resume
    workflow.add_edge("extract_resume", "build_resume")

    # After answering or building, check tokens
    workflow.add_edge("answer_simple", "check_tokens")
    workflow.add_edge("build_resume", "check_tokens")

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

    logger.info("Resume Builder Agent graph created successfully")

    return workflow.compile()
