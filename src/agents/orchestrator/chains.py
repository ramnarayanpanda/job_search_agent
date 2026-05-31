"""
Orchestrator Agent - Chains and Helpers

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

class RouterOutput(BaseModel):
    """Router decision output"""
    routing_decision: str = Field(
        description="One of: 'interview_prep', 'resume_builder', 'job_search', 'not_related'"
    )


# ============================================================================
# LLM Helper
# ============================================================================

def get_llm_for_agent(agent_name: str):
    """
    Get LLM instance based on config.

    Args:
        agent_name: Agent name (e.g., "orchestrator")

    Returns:
        LLM instance (ChomskyChat or ChatOpenAI)
    """
    config = get_config()
    provider = config.get_llm_provider()
    agent_config = config.get_agent_config(agent_name)

    model = agent_config.get("model", "gpt-4o-mini")
    temperature = agent_config.get("temperature", 0.3)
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

    router_prompt = prompts["orchestrator"]["router_prompt"]

    # Create prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", router_prompt),
        ("placeholder", "{chat_history_summarized}")
    ])

    # Get LLM with structured output
    llm = get_llm_for_agent("orchestrator")
    structured_llm = llm.with_structured_output(RouterOutput)

    # Create chain
    chain = prompt | structured_llm

    logger.info("Orchestrator router chain created successfully")
    return chain
