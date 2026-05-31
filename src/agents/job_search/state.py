"""
Job Search Agent State

State container for job search workflow.
"""

from typing import TypedDict, List, Optional, Dict
from langchain_core.messages import BaseMessage


class JobSearchState(TypedDict):
    """State for Job Search Agent workflow."""

    # CORE FIELDS (same as other agents)
    chat_history: List[BaseMessage]
    """Full conversation history for this worker agent."""

    chat_history_summarized: List[BaseMessage]
    """Shortened conversation for LLM calls (becomes single summary after summarization)."""

    user_id: str
    """User identifier."""

    session_id: str
    """Session identifier."""

    # ROUTING FIELDS
    routing_decision: str
    """Routing decision from router node.
    Possible values: 'Answer Simple Question', 'Job Search', 'Exit'
    """

    # STATUS FIELDS (same as other agents)
    agent_status: str
    """Agent status: 'active', 'completed', 'error'."""

    next_action: str
    """Next action after completion: 'continue', 'return_to_orchestrator'."""

    # JOB SEARCH PARAMETER FIELDS
    search_params: Dict[str, str]
    """Collected job search parameters.
    Keys: role, location, experience, salary, job_type, remote, skills
    """

    params_complete: bool
    """Flag indicating if all required params are collected."""

    param_collection_attempts: int
    """Number of times we've asked user for params (max 2)."""

    # JOB RESULTS FIELDS
    linkedin_jobs: List[Dict]
    """Jobs from LinkedIn (via JobSpy scraper)."""

    indeed_jobs: List[Dict]
    """Jobs from Indeed (via JobSpy scraper)."""

    naukri_jobs: List[Dict]
    """Jobs from Naukri (via Naukri Search scraper)."""

    all_jobs: List[Dict]
    """Deduplicated jobs from all platforms."""

    top_jobs_by_recency: List[Dict]
    """Top 30 jobs sorted by recency."""

    ranked_jobs: List[Dict]
    """Top 30 jobs ranked by LLM based on user preferences."""

    total_jobs_count: int
    """Total number of jobs found across all platforms."""

    # ARTIFACT FIELDS
    search_id: Optional[str]
    """UUID for this job search."""

    artifact_path: Optional[str]
    """Path to saved job results JSON file."""
