"""
Job Search Agent - Chains and Helpers

Chain definitions with structured output.
"""

import logging
from typing import Dict, List
from pydantic import BaseModel, Field, create_model
from langchain_core.prompts import ChatPromptTemplate

from src.utils.config_loader import get_config

logger = logging.getLogger(__name__)


# ============================================================================
# Pydantic Models for Structured Output
# ============================================================================

class RouterOutput(BaseModel):
    """Router decision output"""
    routing_decision: str = Field(
        description="One of: 'Answer Simple Question', 'Job Search', 'Exit'"
    )


class AnswerOutput(BaseModel):
    """Answer output"""
    answer: str = Field(description="Answer to job search question")


class RankingOutput(BaseModel):
    """Job ranking output - CRITICAL for LLM-based ranking"""
    ranked_job_ids: List[str] = Field(
        description="Job IDs sorted by relevance to user's preferences"
    )
    reasoning: str = Field(
        description="Brief explanation of ranking criteria used"
    )


class GenericParamOutput(BaseModel):
    """Generic param extraction for LinkedIn/Indeed"""
    search_term: str = Field(description="Job title or keywords to search for")
    location: str = Field(description="Location (city, state, country)")
    job_type: str = Field(description="Job type: fulltime, parttime, internship, contract, or empty string")
    is_remote: bool = Field(description="Whether remote positions are preferred")
    params_complete: bool = Field(description="Whether params are complete")
    question_to_user: str = Field(description="Question to ask user if params incomplete, empty otherwise")


# NaukriParamOutput is now created dynamically in create_naukri_param_extraction_chain()
# This allows automatic support for any filter added to naukri_filter_mappings.json


# ============================================================================
# LLM Helper
# ============================================================================

def get_llm_for_agent(agent_name: str):
    """
    Get LLM instance based on config.

    Args:
        agent_name: Agent name (e.g., "job_search")

    Returns:
        LLM instance (ChomskyChat or ChatOpenAI)
    """
    config = get_config()
    provider = config.get_llm_provider()
    agent_config = config.get_agent_config(agent_name)

    model = agent_config.get("model", "gpt-4o-mini")
    temperature = agent_config.get("temperature", 0.3)
    max_tokens = agent_config.get("max_tokens", 3000)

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

    router_prompt = prompts["job_search"]["router_prompt"]

    # Create prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", router_prompt),
        ("placeholder", "{chat_history_summarized}")
    ])

    # Get LLM with structured output
    llm = get_llm_for_agent("job_search")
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

    answer_prompt = prompts["job_search"]["answer_simple_question_prompt"]

    # Create prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", answer_prompt),
        ("placeholder", "{chat_history_summarized}")
    ])

    # Get LLM with structured output
    llm = get_llm_for_agent("job_search")
    structured_llm = llm.with_structured_output(AnswerOutput)

    # Create chain
    chain = prompt | structured_llm

    logger.info("Answer chain created successfully")
    return chain




def create_ranking_chain():
    """
    Create job ranking chain with structured output.

    This is THE INTELLIGENT RANKING CHAIN - LLM analyzes user preferences
    from conversation and ranks jobs by relevance.

    Returns:
        Chain that returns RankingOutput
    """
    # Load prompt from config
    import yaml
    from pathlib import Path
    prompts_path = Path(__file__).parent.parent.parent.parent / "config" / "prompts.yaml"
    with open(prompts_path) as f:
        prompts = yaml.safe_load(f)

    ranking_prompt = prompts["job_search"]["ranking_prompt"]

    # Create prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", ranking_prompt),
        ("placeholder", "{chat_history_summarized}")
    ])

    # Get LLM with structured output
    llm = get_llm_for_agent("job_search")
    structured_llm = llm.with_structured_output(RankingOutput)

    # Create chain
    chain = prompt | structured_llm

    logger.info("Ranking chain created successfully")
    return chain


def create_generic_param_extraction_chain():
    """
    Create generic parameter extraction chain for LinkedIn/Indeed.

    Returns:
        Chain that returns GenericParamOutput
    """
    # Load prompt from config
    import yaml
    from pathlib import Path
    prompts_path = Path(__file__).parent.parent.parent.parent / "config" / "prompts.yaml"
    with open(prompts_path) as f:
        prompts = yaml.safe_load(f)

    generic_prompt = prompts["job_search"]["generic_param_extraction_prompt"]

    # Create prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", generic_prompt),
        ("placeholder", "{chat_history_summarized}")
    ])

    # Get LLM with structured output
    llm = get_llm_for_agent("job_search")
    structured_llm = llm.with_structured_output(GenericParamOutput)

    # Create chain
    chain = prompt | structured_llm

    logger.info("Generic param extraction chain created successfully")
    return chain


def create_naukri_param_extraction_chain():
    """
    Create Naukri-specific parameter extraction chain with filter mappings.

    FULLY DYNAMIC: Automatically supports any filter added to naukri_filter_mappings.json
    No code changes needed when adding new filters!

    Returns:
        Chain that returns dynamically created NaukriParamOutput model
    """
    # Load prompt from config
    import yaml
    import json
    from pathlib import Path

    prompts_path = Path(__file__).parent.parent.parent.parent / "config" / "prompts.yaml"
    with open(prompts_path) as f:
        prompts = yaml.safe_load(f)

    # Load Naukri filter mappings
    mappings_path = Path(__file__).parent.parent.parent.parent / "config" / "naukri_filter_mappings.json"
    with open(mappings_path) as f:
        mappings = json.load(f)

    # Extract filter options for prompt
    filter_options = {}
    for filter_name, filter_data in mappings["filters"].items():
        filter_options[filter_name] = list(filter_data["options"].keys())

    # === DYNAMIC PYDANTIC MODEL CREATION ===
    # Build fields dictionary for dynamic model
    model_fields = {
        # Fixed fields (always required)
        'job_desc': (List[str], Field(
            description="List of job titles/keywords (max 3 items, each 2-3 words). Examples: ['ML Engineer', 'Data Scientist']"
        )),
        'params_complete': (bool, Field(description="Whether params are complete")),
        'question_to_user': (str, Field(description="Question to ask user if params incomplete, empty otherwise")),
    }

    # Add ALL filters from mappings dynamically!
    for filter_name in mappings["filters"].keys():
        model_fields[filter_name] = (
            List[str],
            Field(
                default=[],
                description=f"List of {filter_name} values from mappings. Empty list if not specified."
            )
        )

    # Create the Pydantic model dynamically
    NaukriParamOutput = create_model('NaukriParamOutput', **model_fields)

    logger.info(f"Dynamically created NaukriParamOutput with fields: {list(model_fields.keys())}")

    naukri_prompt = prompts["job_search"]["naukri_param_extraction_prompt"]

    # Inject filter options into prompt using replace
    # First escape the JSON by doubling all braces so LangChain doesn't interpret them as variables
    filter_options_json = json.dumps(filter_options, indent=2)
    # Escape braces: { -> {{ and } -> }}
    filter_options_json_escaped = filter_options_json.replace("{", "{{").replace("}", "}}")
    naukri_prompt_with_mappings = naukri_prompt.replace("{filter_options}", filter_options_json_escaped)

    # Create prompt template
    prompt = ChatPromptTemplate.from_messages([
        ("system", naukri_prompt_with_mappings),
        ("placeholder", "{chat_history_summarized}")
    ])

    # Get LLM with structured output
    llm = get_llm_for_agent("job_search")
    structured_llm = llm.with_structured_output(NaukriParamOutput)

    # Create chain
    chain = prompt | structured_llm

    logger.info("Naukri param extraction chain created successfully (fully dynamic)")
    return chain
