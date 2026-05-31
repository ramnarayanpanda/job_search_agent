"""
Summarization Agent Nodes

Clean, compact node implementations.
"""

import logging
from langchain_core.messages import AIMessage

from .state import SummarizationState
from .chains import create_summary_chain
from src.db_utils.vector_db import VectorDB

logger = logging.getLogger(__name__)

# Global chain (initialized once)
summary_chain = None


def initialize_chains():
    """Initialize chains once before graph creation"""
    global summary_chain

    logger.info("Initializing Summarization Agent chains...")
    summary_chain = create_summary_chain()
    logger.info("Summarization chains initialized successfully")


def generate_summary(state: SummarizationState) -> SummarizationState:
    """
    Generate summary with 70% focus on recent messages.

    Input: state['chat_history'], state['chat_history_summarized']
    Output: Updates state['summary_message'], state['summary_heading']
    """
    logger.info("Generating summary with 70/30 weighting")

    # Combine chat_history_summarized (older context) + chat_history (recent)
    # This gives LLM full context but we prompt to focus 70% on recent
    all_messages = state.get('chat_history_summarized', []) + state['chat_history']

    try:
        # Use chain to generate summary
        result_obj = summary_chain.invoke({'chat_history': all_messages})

        # Extract heading and summary
        heading = result_obj.heading
        summary_text = result_obj.summary

        # Create AIMessage
        summary_message = AIMessage(content=summary_text)

        state['summary_heading'] = heading
        state['summary_message'] = summary_message

        logger.info(f"Generated summary with heading: '{heading[:50]}...'")

    except Exception as e:
        logger.error(f"Summary generation failed: {e}")
        # Fallback
        agent_name = state.get('agent_name', 'conversation')
        state['summary_heading'] = f"{agent_name.replace('_', ' ').title()} Summary"
        state['summary_message'] = AIMessage(
            content=f"Summary of {len(state['chat_history'])} messages."
        )

    return state


def store_in_chromadb(state: SummarizationState) -> SummarizationState:
    """
    Store messages in ChromaDB (only if save_to_db=True).

    Input: state['chat_history'], state['user_id'], state['session_id']
    Output: Stores in DB
    """
    logger.info("Storing messages in ChromaDB")

    try:
        vector_db = VectorDB()

        # Store full chat_history with chunks
        vector_db.store_message_chunks(
            user_id=state['user_id'],
            session_id=state['session_id'],
            messages=state['chat_history'],
            agent_name=state['agent_name'],
            summary_heading=state['summary_heading']
        )

        logger.info("Successfully stored messages in ChromaDB")

    except Exception as e:
        logger.error(f"ChromaDB storage failed: {e}")

    return state
