"""
Orchestrator Agent Graph

Main coordinator workflow using Send API for worker routing.
"""

import logging
from langgraph.graph import StateGraph, END, START
from src.agents.orchestrator.state import OrchestratorState
from src.agents.orchestrator.nodes import (
    node_login_and_setup,
    node_router,
    node_exit
)

logger = logging.getLogger(__name__)


def create_orchestrator_agent():
    """
    Create and compile Orchestrator Agent workflow.

    Returns:
        Compiled LangGraph workflow
    """
    # Initialize chains
    from src.agents.orchestrator.nodes import initialize_chains, initialize_worker_graphs
    initialize_chains()
    initialize_worker_graphs()

    workflow = StateGraph(OrchestratorState)

    # Add orchestrator nodes
    workflow.add_node("login_and_setup", node_login_and_setup)
    workflow.add_node("router", node_router)
    workflow.add_node("exit_node", node_exit)

    # Entry point
    workflow.set_entry_point("login_and_setup")

    # Flow
    workflow.add_edge("login_and_setup", "router")

    # Router handles worker invocation internally and loops back to itself
    # Use conditional edge to check if should exit or continue
    workflow.add_conditional_edges(
        "router",
        lambda state: "exit_node" if state.get("routing_decision") == "exit" else "router",
        {
            "router": "router",
            "exit_node": "exit_node"
        }
    )

    # Exit ends workflow
    workflow.add_edge("exit_node", END)

    logger.info("Orchestrator Agent graph created successfully")

    return workflow.compile()
