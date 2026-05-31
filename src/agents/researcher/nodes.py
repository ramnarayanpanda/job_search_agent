"""
Research Agent Nodes

Clean, compact node implementations.
"""

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict

from langchain_core.messages import SystemMessage, HumanMessage

from .state import ResearchState
from .chains import create_breakdown_chain, get_llm_for_agent
from .utils import (
    search_single_topic_llm_fallback,
    extract_sources_from_results
)

logger = logging.getLogger(__name__)

# Global chain (initialized once)
breakdown_chain = None


def initialize_chains():
    """Initialize chains once before graph creation"""
    global breakdown_chain

    logger.info("Initializing Research Agent chains...")
    breakdown_chain = create_breakdown_chain()
    logger.info("Research chains initialized successfully")


def break_down_topics(state: ResearchState) -> ResearchState:
    """
    Break down conversation into 3 focused research topics.

    Input: state['chat_history_summarized']
    Output: Updates state['sub_topics'] with 3 topics
    """
    logger.info("Breaking down conversation into research topics")

    try:
        # Use chain to get topics
        result_obj = breakdown_chain.invoke({
            'chat_history_summarized': state['chat_history_summarized']
        })

        topics = result_obj.topics[:3]  # Ensure max 3 topics

        if not topics:
            # Fallback: use latest message
            latest_msg = state['chat_history_summarized'][-1].content
            topics = [latest_msg]

        logger.info(f"Generated {len(topics)} research topics")
        state['sub_topics'] = topics

    except Exception as e:
        logger.error(f"Topic breakdown failed: {e}")
        # Fallback: use latest message
        latest_msg = state['chat_history_summarized'][-1].content
        state['sub_topics'] = [latest_msg]

    return state


def parallel_web_search(state: ResearchState) -> ResearchState:
    """
    Perform parallel web searches for each sub-topic.

    Input: state['sub_topics']
    Output: Updates state['search_results']
    """
    logger.info("Starting parallel web searches")

    sub_topics = state.get('sub_topics', [])

    if not sub_topics:
        logger.warning("No sub-topics to search")
        state['search_results'] = []
        return state

    # Get LLM for fallback search
    llm = get_llm_for_agent("researcher")

    def search_topic(topic: str) -> Dict[str, str]:
        """Search a single topic"""
        try:
            # TODO: Web search MCP tool integration
            # For now, use LLM fallback
            return search_single_topic_llm_fallback(topic, llm)
        except Exception as e:
            logger.error(f"Search failed for topic '{topic}': {e}")
            return {"topic": topic, "result": f"Search failed: {str(e)}"}

    # Parallel execution
    results = []
    with ThreadPoolExecutor(max_workers=3) as executor:
        future_to_topic = {executor.submit(search_topic, topic): topic
                          for topic in sub_topics}

        for future in as_completed(future_to_topic, timeout=30):
            try:
                result = future.result(timeout=5)
                results.append(result)
            except Exception as e:
                topic = future_to_topic[future]
                logger.error(f"Failed to get result for '{topic}': {e}")
                results.append({"topic": topic, "result": "Search timeout"})

    logger.info(f"Completed {len(results)}/{len(sub_topics)} searches")
    state['search_results'] = results

    return state


def synthesize_results(state: ResearchState) -> ResearchState:
    """
    Synthesize search results with focus on user's actual question.

    Input: state['search_results'], state['chat_history_summarized']
    Output: Updates state['synthesized_summary'], state['sources'], state['research_successful']
    """
    logger.info("Synthesizing research results")

    search_results = state.get('search_results', [])

    if not search_results:
        logger.warning("No search results to synthesize")
        state['synthesized_summary'] = "No research results available."
        state['sources'] = []
        state['research_successful'] = False
        return state

    # Extract sources
    sources = extract_sources_from_results(search_results)

    # Load synthesis prompt from yaml
    import yaml
    from pathlib import Path
    prompts_path = Path(__file__).parent.parent.parent.parent / "config" / "prompts.yaml"
    with open(prompts_path) as f:
        prompts = yaml.safe_load(f)

    synthesis_prompt_template = prompts["researcher"]["synthesis_prompt"]

    # Build context from conversation
    conversation_context = "\n".join([
        f"{msg.type}: {msg.content}"
        for msg in state['chat_history_summarized']
    ])

    # Combine research findings
    research_findings = "\n\n".join([
        f"**{i+1}. {result['topic']}**:\n{result['result']}"
        for i, result in enumerate(search_results)
    ])

    # Format prompt with placeholders
    synthesis_prompt = synthesis_prompt_template.format(
        conversation_context=conversation_context,
        research_findings=research_findings
    )

    # Get LLM and synthesize
    llm = get_llm_for_agent("researcher")

    try:
        response = llm.invoke([HumanMessage(content=synthesis_prompt)])
        synthesized_summary = response.content

        logger.info("Successfully synthesized research results")
        state['synthesized_summary'] = synthesized_summary
        state['sources'] = sources
        state['research_successful'] = True

    except Exception as e:
        logger.error(f"Synthesis failed: {e}")
        # Fallback: concatenate results
        fallback_summary = "\n\n".join([
            f"{result['topic']}: {result['result']}"
            for result in search_results
        ])
        state['synthesized_summary'] = fallback_summary
        state['sources'] = sources
        state['research_successful'] = False

    return state
