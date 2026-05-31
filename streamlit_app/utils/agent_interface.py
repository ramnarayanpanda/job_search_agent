"""
Agent Interface
Streamlit-friendly interface to the agent system
"""

import streamlit as st
from langchain_core.messages import HumanMessage, AIMessage
from typing import Dict, List


# Global agent instances (cached)
_orchestrator_chains = None
_worker_agents = {}


def initialize_agents():
    """Initialize all agents (called once)"""
    global _orchestrator_chains, _worker_agents

    if _orchestrator_chains is None:
        # Initialize orchestrator chains
        from src.agents.orchestrator.chains import create_router_chain
        _orchestrator_chains = {
            'router': create_router_chain()
        }

    if not _worker_agents:
        # Initialize worker agents
        from src.agents.interview_prep.graph import create_interview_prep_agent
        from src.agents.resume_builder.graph import create_resume_builder_agent
        from src.agents.job_search.graph import create_job_search_agent

        _worker_agents = {
            'interview_prep': create_interview_prep_agent(),
            'resume_builder': create_resume_builder_agent(),
            'job_search': create_job_search_agent()
        }


def process_user_message(user_input: str) -> Dict:
    """
    Process user message through the agent system

    Args:
        user_input: User's message

    Returns:
        Dict with 'content', 'agent', and optional 'metadata'
    """
    initialize_agents()

    # Add user message to chat_history
    user_msg = HumanMessage(content=user_input)
    st.session_state.chat_history_summarized.append(user_msg)

    # Check for exit keywords first
    exit_keywords = ["exit", "quit", "bye", "done", "goodbye"]
    if any(kw in user_input.lower() for kw in exit_keywords):
        return handle_exit()

    # Route using orchestrator chain
    try:
        result_obj = _orchestrator_chains['router'].invoke({
            'chat_history_summarized': st.session_state.chat_history_summarized
        })
        routing_decision = result_obj.routing_decision.strip().lower()

    except Exception as e:
        st.error(f"Routing error: {e}")
        routing_decision = "not_related"

    # Handle not_related
    if routing_decision == 'not_related':
        response = "I'm sorry, I can only help with interview preparation, resume building, and job search. Could you rephrase your question?"
        ai_msg = AIMessage(content=response)
        st.session_state.chat_history_summarized.append(ai_msg)

        return {
            'content': response,
            'agent': 'orchestrator'
        }

    # Route to appropriate worker
    st.session_state.current_agent = routing_decision

    if routing_decision == 'interview_prep':
        return call_interview_prep_worker(user_input)
    elif routing_decision == 'resume_builder':
        return call_resume_builder_worker(user_input)
    elif routing_decision == 'job_search':
        return call_job_search_worker(user_input)


def call_interview_prep_worker(user_input: str) -> Dict:
    """Call Interview Prep worker agent"""
    try:
        # Prepare worker state
        worker_state = {
            'chat_history': [HumanMessage(content=user_input)],
            'chat_history_summarized': st.session_state.chat_history_summarized,
            'user_id': st.session_state.user_id,
            'session_id': st.session_state.session_id,
            'routing_decision': '',
            'agent_status': 'active',
            'next_action': 'continue'
        }

        # Invoke worker
        result = _worker_agents['interview_prep'].invoke(worker_state)

        # Extract response from chat_history
        response_content = extract_last_ai_message(result['chat_history'])

        # Check if research was done (has sources in metadata)
        sources = None
        if len(result['chat_history']) > 0:
            last_msg = result['chat_history'][-1]
            if hasattr(last_msg, 'additional_kwargs'):
                sources = last_msg.additional_kwargs.get('sources', None)

        # Update session state
        st.session_state.chat_history_summarized = result['chat_history_summarized']

        return {
            'content': response_content,
            'agent': 'interview_prep',
            'sources': sources
        }

    except Exception as e:
        st.error(f"Interview Prep error: {e}")
        return {
            'content': f"Sorry, I encountered an error: {str(e)}",
            'agent': 'interview_prep'
        }


def call_resume_builder_worker(user_input: str) -> Dict:
    """Call Resume Builder worker agent"""
    try:
        # Prepare worker state
        worker_state = {
            'chat_history': [HumanMessage(content=user_input)],
            'chat_history_summarized': st.session_state.chat_history_summarized,
            'user_id': st.session_state.user_id,
            'session_id': st.session_state.session_id,
            'routing_decision': '',
            'agent_status': 'active',
            'next_action': 'continue',
            'resume_file_path': None,
            'current_resume_details': None,
            'collected_details': {},
            'resume_format': 'format1',
            'pdf_path': None
        }

        # Invoke worker
        result = _worker_agents['resume_builder'].invoke(worker_state)

        # Extract response
        response_content = extract_last_ai_message(result['chat_history'])

        # Check if PDF was generated
        resume_pdf = result.get('pdf_path', None)
        if resume_pdf:
            st.session_state.resume_pdf_path = resume_pdf

        # Update session state
        st.session_state.chat_history_summarized = result['chat_history_summarized']

        return {
            'content': response_content,
            'agent': 'resume_builder',
            'resume_pdf': resume_pdf
        }

    except Exception as e:
        st.error(f"Resume Builder error: {e}")
        return {
            'content': f"Sorry, I encountered an error: {str(e)}",
            'agent': 'resume_builder'
        }


def call_job_search_worker(user_input: str) -> Dict:
    """Call Job Search worker agent"""
    try:
        # Prepare worker state
        worker_state = {
            'chat_history': [HumanMessage(content=user_input)],
            'chat_history_summarized': st.session_state.chat_history_summarized,
            'user_id': st.session_state.user_id,
            'session_id': st.session_state.session_id,
            'routing_decision': '',
            'agent_status': 'active',
            'next_action': 'continue',
            'search_params': {},
            'param_collection_attempts': 0,
            'linkedin_jobs': [],
            'indeed_jobs': [],
            'naukri_jobs': [],
            'all_jobs': [],
            'top_jobs_by_recency': [],
            'ranked_jobs': []
        }

        # Invoke worker
        result = _worker_agents['job_search'].invoke(worker_state)

        # Extract response
        response_content = extract_last_ai_message(result['chat_history'])

        # Check if jobs were found
        jobs = result.get('ranked_jobs', [])
        if jobs:
            st.session_state.jobs = jobs

        # Update session state
        st.session_state.chat_history_summarized = result['chat_history_summarized']

        return {
            'content': response_content,
            'agent': 'job_search',
            'jobs': jobs if jobs else None
        }

    except Exception as e:
        st.error(f"Job Search error: {e}")
        return {
            'content': f"Sorry, I encountered an error: {str(e)}",
            'agent': 'job_search'
        }


def handle_exit() -> Dict:
    """Handle exit command"""
    # Call summarization to save conversation
    try:
        from src.agents.summarization.graph import create_summarization_agent

        summarizer = create_summarization_agent()

        summarization_input = {
            'chat_history': st.session_state.chat_history_summarized[-20:],
            'chat_history_summarized': st.session_state.chat_history_summarized,
            'user_id': st.session_state.user_id,
            'session_id': st.session_state.session_id,
            'agent_name': 'orchestrator',
            'save_to_db': True,
            'summary_message': AIMessage(content=""),
            'summary_heading': ""
        }

        summarizer.invoke(summarization_input)

    except Exception as e:
        st.warning(f"Could not save conversation: {e}")

    return {
        'content': "Session saved. Feel free to start a new conversation or continue this one!",
        'agent': 'orchestrator'
    }


def extract_last_ai_message(chat_history: List) -> str:
    """Extract the last AI message content from chat history"""
    for msg in reversed(chat_history):
        if isinstance(msg, AIMessage):
            return msg.content
    return "No response available"
