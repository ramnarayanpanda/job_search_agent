"""
Interview Prep Agent Nodes

Clean, compact node implementations following the simple pattern.
"""

import logging
from langchain_core.messages import HumanMessage, AIMessage
from src.agents.interview_prep.state import InterviewPrepState
from src.agents.interview_prep.chains import (
    create_router_chain,
    create_answer_chain,
    ResearchAgentWrapper,
    get_llm_for_agent
)
from src.utils.token_counter import count_message_tokens

logger = logging.getLogger(__name__)

# Global chains (initialized once)
router_chain = None
answer_simple_chain = None
research_wrapper = None


def initialize_chains():
    """Initialize all chains once before graph creation"""
    global router_chain, answer_simple_chain, research_wrapper

    logger.info("Initializing Interview Prep chains...")

    router_chain = create_router_chain()
    answer_simple_chain = create_answer_chain()
    research_wrapper = ResearchAgentWrapper()

    logger.info("All chains initialized successfully")


def node_router(state: InterviewPrepState) -> InterviewPrepState:
    """
    Route user question to appropriate handler.

    Input: state['chat_history_summarized']
    Output: Updates state['routing_decision'] and returns state
    """
    logger.info("Router: Classifying user question")

    result_obj = router_chain.invoke({'chat_history_summarized': state['chat_history_summarized']})
    routing = result_obj.routing_decision

    logger.info(f"Routing decision: {routing}")

    if routing == 'Non-Interview Question':
        state['routing_decision'] = "node_exit"
    elif routing == 'Answer Simple Question':
        state['routing_decision'] = "node_answer_simple"
    elif routing == 'Research Deep Dive':
        state['routing_decision'] = "node_research"
    else:
        state['routing_decision'] = "node_answer_simple"  # Default fallback

    return state


def node_answer_simple_question(state: InterviewPrepState) -> InterviewPrepState:
    """
    Answer simple technical question.

    Input: state['chat_history_summarized']
    Output: Appends answer to both histories, gets user input
    """
    logger.info("Answering simple question")

    # Get answer from chain
    result_obj = answer_simple_chain.invoke({'chat_history_summarized': state['chat_history_summarized']})
    answer = result_obj.answer

    # Update both histories
    state['chat_history_summarized'].append(AIMessage(content=answer))
    state['chat_history'].append(AIMessage(content=answer))

    print("\n" + "="*70)
    print("Answer:", answer)
    print("="*70)

    # Get user input
    user_inp = input("\nYour next question (or 'exit' to quit): ")
    state['chat_history_summarized'].append(HumanMessage(content=user_inp))
    state['chat_history'].append(HumanMessage(content=user_inp))

    return state


def node_research_subgraph(state: InterviewPrepState) -> InterviewPrepState:
    """
    Call Research Agent for deep dive.

    Input: state['chat_history_summarized']
    Output: Appends research results with sources to both histories
    """
    logger.info("Calling Research Agent")

    # Call research wrapper
    result_obj = research_wrapper.invoke(state['chat_history_summarized'])

    # Format answer with sources
    answer = result_obj['answer']
    if result_obj.get('sources'):
        answer += "\n\n**Sources:**\n"
        for i, src in enumerate(result_obj['sources'][:5], 1):
            answer += f"{i}. {src}\n"

    # Update both histories
    state['chat_history_summarized'].append(AIMessage(content=answer))
    state['chat_history'].append(AIMessage(content=answer))

    print("\n" + "="*70)
    print("Research Answer:", answer)
    print("="*70)

    # Get user input
    user_inp = input("\nYour next question (or 'exit' to quit): ")
    state['chat_history_summarized'].append(HumanMessage(content=user_inp))
    state['chat_history'].append(HumanMessage(content=user_inp))

    return state


def node_check_tokens(state: InterviewPrepState) -> InterviewPrepState:
    """
    Check token count and route to summarization if needed.

    Input: state['chat_history']
    Output: Updates state['routing_decision'] and returns state
    """
    token_count = count_message_tokens(state['chat_history'])

    from src.utils.config_loader import get_config
    config = get_config()
    threshold = config.get_agent_config("interview_prep").get("token_threshold", 5000)

    logger.info(f"Token count: {token_count}/{threshold}")

    if token_count > threshold:
        logger.info("Token threshold exceeded, routing to summarization")
        state['routing_decision'] = "node_handoff_summarizer"
    else:
        state['routing_decision'] = "node_router"

    return state


def node_handoff_summarizer(state: InterviewPrepState) -> InterviewPrepState:
    """
    Handoff to Summarization Agent.

    Input: state['chat_history'], state['chat_history_summarized']
    Output: Calls Summarization Agent, receives summary
    """
    logger.info("Handing off to Summarization Agent")

    from src.agents.summarization.graph import create_summarization_agent

    # Create summarization agent
    summarizer = create_summarization_agent()

    # Prepare input
    summarization_input = {
        "chat_history": state['chat_history'],
        "chat_history_summarized": state['chat_history_summarized'],
        "user_id": state['user_id'],
        "session_id": state['session_id'],
        "agent_name": "interview_prep",
        "save_to_db": True,  # Save to DB during summarization
        "summary_message": AIMessage(content=""),
        "summary_heading": ""
    }

    # Call summarization agent (handoff)
    result = summarizer.invoke(summarization_input)

    # Receive summary
    summary_message = result.get('summary_message')

    # Update state
    state['chat_history_summarized'] = [summary_message]
    state['chat_history'] = []  # Clear chat_history after summarization

    logger.info("Received summary from Summarization Agent")
    print("\n" + "="*70)
    print("Conversation summarized (tokens exceeded threshold)")
    print("="*70)

    return state


def node_exit(state: InterviewPrepState) -> InterviewPrepState:
    """
    Exit to orchestrator.

    Input: state
    Output: Prints exit message, returns state
    """
    print("\n" + "="*70)
    print("Returning to orchestrator...")
    print("="*70)

    state['agent_status'] = 'completed'
    state['next_action'] = 'return_to_orchestrator'

    return state
