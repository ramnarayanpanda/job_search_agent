"""Utility functions for Research Agent."""

import json
from typing import Dict
from datetime import datetime


def search_single_topic_llm_fallback(topic: str, llm_provider) -> Dict[str, str]:
    """
    Fallback search using LLM knowledge when web search unavailable.

    Args:
        topic: Topic to research
        llm_provider: LLM provider instance

    Returns:
        Dict with topic and result
    """
    from langchain_core.messages import SystemMessage, HumanMessage

    current_date = datetime.utcnow().strftime("%Y-%m-%d")

    prompt = [
        SystemMessage(content=f"Current date: {current_date}. You are a research assistant."),
        HumanMessage(content=f"""Research the following topic using your knowledge up to your cutoff date.
Be specific about what's current vs what might have changed since your training data.

Topic: {topic}

Provide a concise summary (under 200 words):""")
    ]

    try:
        response = llm_provider.invoke(prompt)
        return {
            "topic": topic,
            "result": response.content
        }
    except Exception as e:
        return {
            "topic": topic,
            "result": f"Research failed: {str(e)}"
        }


def extract_sources_from_results(search_results: list) -> list:
    """
    Extract unique sources/URLs from search results.

    Args:
        search_results: List of search result dicts

    Returns:
        List of unique source URLs
    """
    sources = []
    for result in search_results:
        result_text = result.get("result", "")
        # Simple URL extraction (look for http/https)
        import re
        urls = re.findall(r'https?://[^\s<>"{}|\\^`\[\]]+', result_text)
        sources.extend(urls)

    # Return unique sources
    return list(set(sources))


def parse_json_topics(llm_response: str) -> list:
    """
    Parse LLM response to extract topic list.
    Handles various JSON formats and fallbacks.

    Args:
        llm_response: LLM response text

    Returns:
        List of topics
    """
    # Try to find JSON array in response
    import re

    # Look for JSON array pattern
    json_match = re.search(r'\[.*?\]', llm_response, re.DOTALL)

    if json_match:
        try:
            topics = json.loads(json_match.group(0))
            if isinstance(topics, list):
                return [str(t).strip() for t in topics if t]
        except json.JSONDecodeError:
            pass

    # Fallback: split by newlines and filter
    lines = llm_response.strip().split('\n')
    topics = []
    for line in lines:
        # Remove numbering, bullets, quotes
        cleaned = re.sub(r'^[\d\.\-\*\"\'\s]+', '', line).strip()
        cleaned = cleaned.strip('"\'')
        if cleaned and len(cleaned) > 5:  # Minimum topic length
            topics.append(cleaned)

    return topics[:10]  # Max 10 topics as safety
