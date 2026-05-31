"""
Context Retrieval Utility

Uses LLM to intelligently determine when context is needed and generate
semantic search queries for retrieving relevant past conversations.
"""

import logging
from typing import Optional, List
from langchain_core.messages import HumanMessage

logger = logging.getLogger(__name__)


def retrieve_relevant_context(
    user_message: str,
    user_id: str,
    agent_name: str,
    llm
) -> Optional[List[str]]:
    """
    Use LLM to generate semantic search query, then retrieve from ChromaDB.

    Args:
        user_message: Latest user message
        user_id: User ID for filtering
        agent_name: Agent name for filtering
        llm: LLM instance for query generation

    Returns:
        List of retrieved context chunks, or None if not needed
    """
    from src.db_utils.vector_db import VectorDB

    try:
        # Step 1: Ask LLM if context retrieval is needed
        check_prompt = f"""Does this user message reference past conversations or require historical context?

User message: {user_message}

Respond with ONLY 'yes' or 'no'."""

        response = llm.invoke([HumanMessage(content=check_prompt)])
        needs_context = response.content.strip().lower() == "yes"

        if not needs_context:
            logger.info("Context retrieval not needed for this message")
            return None

        # Step 2: Generate semantic search query
        query_prompt = f"""Generate a semantic search query to find relevant past context for this user message.

User message: {user_message}

Generate a concise search query (1-2 sentences) that captures what context is needed."""

        response = llm.invoke([HumanMessage(content=query_prompt)])
        search_query = response.content.strip()

        # Step 3: Retrieve from ChromaDB
        vector_db = VectorDB()
        results = vector_db.retrieve(
            query=search_query,
            metadata_filters={
                "user_id": user_id,
                "agent_name": agent_name,
                "source_type": "message"
            },
            top_k=3
        )

        if not results:
            logger.info("No relevant context found in ChromaDB")
            return None

        context_chunks = [r["content"] for r in results]
        logger.info(f"Retrieved {len(context_chunks)} context chunks using query: {search_query}")

        return context_chunks

    except Exception as e:
        logger.error(f"Error during context retrieval: {e}")
        return None
