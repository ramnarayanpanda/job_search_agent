"""
Resume Builder Agent - Chains and Helpers

Clean, compact chain definitions with structured output.
"""

import logging
from typing import Dict, Any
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
        description="One of: 'Answer Simple Question', 'Build Resume', 'Non-Resume Question'"
    )


class AnswerOutput(BaseModel):
    """Answer output"""
    answer: str = Field(description="Answer to resume question")


class BuildResumeOutput(BaseModel):
    """Build resume output - CRITICAL: Two fields"""
    question_to_user: str = Field(
        description="Question to ask user for missing details. Empty string if all details collected."
    )
    resume_details: Dict[str, str] = Field(
        description="Dictionary with collected/guessed resume details. Keys: name, title, email, etc."
    )


# ============================================================================
# LLM Helper
# ============================================================================

def get_llm_for_agent(agent_name: str):
    """
    Get LLM instance based on config.

    Args:
        agent_name: Agent name (e.g., "resume_builder")

    Returns:
        LLM instance (ChomskyChat or ChatOpenAI)
    """
    config = get_config()
    provider = config.get_llm_provider()
    agent_config = config.get_agent_config(agent_name)

    model = agent_config.get("model", "gpt-4o-mini")
    temperature = agent_config.get("temperature", 0.7)
    max_tokens = agent_config.get("max_tokens", 4000)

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
    # Load prompt from config
    import yaml
    from pathlib import Path
    prompts_path = Path(__file__).parent.parent.parent.parent / "config" / "prompts.yaml"
    with open(prompts_path) as f:
        prompts = yaml.safe_load(f)

    router_prompt = prompts["resume_builder"]["router_prompt"]

    # Create prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", router_prompt),
        ("placeholder", "{chat_history_summarized}")
    ])

    # Get LLM with structured output
    llm = get_llm_for_agent("resume_builder")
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
    # Load prompt from config
    import yaml
    from pathlib import Path
    prompts_path = Path(__file__).parent.parent.parent.parent / "config" / "prompts.yaml"
    with open(prompts_path) as f:
        prompts = yaml.safe_load(f)

    answer_prompt = prompts["resume_builder"]["answer_simple_question_prompt"]

    # Create prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", answer_prompt),
        ("placeholder", "{chat_history_summarized}")
    ])

    # Get LLM with structured output
    llm = get_llm_for_agent("resume_builder")
    structured_llm = llm.with_structured_output(AnswerOutput)

    # Create chain
    chain = prompt | structured_llm

    logger.info("Answer chain created successfully")
    return chain


def create_build_resume_chain():
    """
    Create build resume chain with structured output.

    This is THE SMART CHAIN - LLM does all the intelligent work:
    - Asks questions for missing details
    - Guesses from conversation when appropriate
    - Returns question_to_user + resume_details

    Returns:
        Chain that returns BuildResumeOutput
    """
    # Load prompt from config
    import yaml
    from pathlib import Path
    prompts_path = Path(__file__).parent.parent.parent.parent / "config" / "prompts.yaml"
    with open(prompts_path) as f:
        prompts = yaml.safe_load(f)

    build_prompt = prompts["resume_builder"]["build_resume_prompt"]

    # Create prompt template with ALL context variables
    prompt = ChatPromptTemplate.from_messages([
        ("system", build_prompt),
        ("placeholder", "{chat_history_summarized}")
    ])

    # Get LLM with structured output
    llm = get_llm_for_agent("resume_builder")
    structured_llm = llm.with_structured_output(BuildResumeOutput)

    # Create chain
    chain = prompt | structured_llm

    logger.info("Build resume chain created successfully")
    return chain
