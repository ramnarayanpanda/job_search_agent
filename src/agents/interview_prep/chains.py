"""
Interview Prep Agent - Chains and Helpers

Clean, compact chain definitions with structured output.
"""

import logging
from typing import Dict, Any, List
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import BaseMessage

from src.utils.config_loader import get_config

logger = logging.getLogger(__name__)


# ============================================================================
# Pydantic Models for Structured Output
# ============================================================================

class RouterOutput(BaseModel):
    """Router decision output"""
    routing_decision: str = Field(
        description="One of: 'Answer Simple Question', 'Research Deep Dive', 'Non-Interview Question'"
    )


class AnswerOutput(BaseModel):
    """Answer output"""
    answer: str = Field(description="Technical answer to the question")


# ============================================================================
# LLM Helper
# ============================================================================

def get_llm_for_agent(agent_name: str):
    """
    Get LLM instance based on config.

    Args:
        agent_name: Agent name (e.g., "interview_prep")

    Returns:
        LLM instance (ChomskyChat or ChatOpenAI)
    """
    config = get_config()
    provider = config.get_llm_provider()
    agent_config = config.get_agent_config(agent_name)

    model = agent_config.get("model", "gpt-4o-mini")
    temperature = agent_config.get("temperature", 0.7)
    max_tokens = agent_config.get("max_tokens", 2000)

    if provider == "chomsky":
        from src.llm.chomsky_provider import ChomskyChat
        return ChomskyChat(model=model, temperature=temperature, max_tokens=max_tokens)
    else:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model, temperature=temperature, max_tokens=max_tokens)


# ============================================================================
# Chain Creators
# ============================================================================

def create_router_chain():
    """
    Create router chain with structured output.

    Returns:
        Chain that returns RouterOutput
    """
    config = get_config()

    # Load prompt from config
    import yaml
    from pathlib import Path
    prompts_path = Path(__file__).parent.parent.parent.parent / "config" / "prompts.yaml"
    with open(prompts_path) as f:
        prompts = yaml.safe_load(f)

    router_prompt = prompts["interview_prep"]["router_prompt"]

    # Create prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", router_prompt),
        ("placeholder", "{chat_history_summarized}")
    ])

    # Get LLM with structured output
    llm = get_llm_for_agent("interview_prep")
    structured_llm = llm.with_structured_output(RouterOutput)

    # Create chain
    chain = prompt | structured_llm

    logger.info("Router chain created successfully")
    return chain


def create_answer_chain():
    """
    Create answer chain with structured output.

    Returns:
        Chain that returns AnswerOutput
    """
    config = get_config()

    # Load prompt from config
    import yaml
    from pathlib import Path
    prompts_path = Path(__file__).parent.parent.parent.parent / "config" / "prompts.yaml"
    with open(prompts_path) as f:
        prompts = yaml.safe_load(f)

    answer_prompt = prompts["interview_prep"]["answer_simple_question_prompt"]

    # Create prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", answer_prompt),
        ("placeholder", "{chat_history_summarized}")
    ])

    # Get LLM with structured output
    llm = get_llm_for_agent("interview_prep")
    structured_llm = llm.with_structured_output(AnswerOutput)

    # Create chain
    chain = prompt | structured_llm

    logger.info("Answer chain created successfully")
    return chain


# ============================================================================
# Research Agent Wrapper
# ============================================================================

class ResearchAgentWrapper:
    """
    Wrapper for Research Agent subgraph.
    Makes it callable like a chain.
    """

    def __init__(self):
        """Initialize research agent"""
        from src.agents.researcher.graph import create_research_agent
        self.research_agent = create_research_agent()
        logger.info("Research Agent wrapper initialized")

    def invoke(self, chat_history_summarized: List[BaseMessage]) -> Dict[str, Any]:
        """
        Invoke research agent.

        Args:
            chat_history_summarized: Conversation history

        Returns:
            Dict with 'answer' and 'sources'
        """
        # Prepare research input with universal input format
        research_input = {
            "chat_history_summarized": chat_history_summarized,
            "sub_topics": [],
            "search_results": [],
            "synthesized_summary": "",
            "sources": [],
            "research_successful": False
        }

        try:
            # Call research agent
            result = self.research_agent.invoke(research_input)

            # Extract results
            answer = result.get("synthesized_summary", "No research results available")
            sources = result.get("sources", [])

            logger.info(f"Research completed with {len(sources)} sources")

            return {
                "answer": answer,
                "sources": sources
            }

        except Exception as e:
            logger.error(f"Research agent error: {e}")
            return {
                "answer": f"Research failed: {str(e)}",
                "sources": []
            }
