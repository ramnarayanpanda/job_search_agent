"""
Summarization Agent - Chains and Helpers

Clean, compact chain definitions with structured output.
"""

import logging
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate

from src.utils.config_loader import get_config

logger = logging.getLogger(__name__)


# ============================================================================
# Pydantic Models for Structured Output
# ============================================================================

class SummaryOutput(BaseModel):
    """Summary output with heading"""
    heading: str = Field(description="Brief 10-15 word heading for the conversation")
    summary: str = Field(description="Concise 200-300 word summary focusing on recent context")


# ============================================================================
# LLM Helper
# ============================================================================

def get_llm_for_agent(agent_name: str):
    """
    Get LLM instance based on config.

    Args:
        agent_name: Agent name (e.g., "summarization")

    Returns:
        LLM instance (ChomskyChat or ChatOpenAI)
    """
    config = get_config()
    provider = config.get_llm_provider()
    agent_config = config.get_agent_config(agent_name)

    model = agent_config.get("model", "gpt-4o-mini")
    temperature = agent_config.get("temperature", 0.3)
    max_tokens = agent_config.get("max_tokens", 1000)

    if provider == "chomsky":
        from src.llm.chomsky_provider import ChomskyChat
        return ChomskyChat(model=model, temperature=temperature, max_tokens=max_tokens)
    else:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model, temperature=temperature, max_tokens=max_tokens)


# ============================================================================
# Chain Creators
# ============================================================================

def create_summary_chain():
    """
    Create summarization chain with structured output.

    Returns:
        Chain that returns SummaryOutput
    """
    # Load prompt from config
    import yaml
    from pathlib import Path
    prompts_path = Path(__file__).parent.parent.parent.parent / "config" / "prompts.yaml"
    with open(prompts_path) as f:
        prompts = yaml.safe_load(f)

    summary_prompt = prompts["summarization"]["default_summarization_prompt"]

    # Create prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", summary_prompt),
        ("placeholder", "{chat_history}")
    ])

    # Get LLM with structured output
    llm = get_llm_for_agent("summarization")
    structured_llm = llm.with_structured_output(SummaryOutput)

    # Create chain
    chain = prompt | structured_llm

    logger.info("Summary chain created successfully")
    return chain
