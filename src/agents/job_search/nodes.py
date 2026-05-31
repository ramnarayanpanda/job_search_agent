"""
Job Search Agent Nodes

Node implementations for job search workflow.
"""

import logging
import uuid
import json
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from langchain_core.messages import HumanMessage, AIMessage

from src.agents.job_search.state import JobSearchState
from src.agents.job_search.chains import (
    create_router_chain,
    create_answer_chain,
    create_ranking_chain,
    create_generic_param_extraction_chain,
    create_naukri_param_extraction_chain
)
from src.utils.token_counter import count_message_tokens

logger = logging.getLogger(__name__)

# Global chains (initialized once)
router_chain = None
answer_chain = None
ranking_chain = None
generic_param_chain = None
naukri_param_chain = None


def initialize_chains():
    """Initialize all chains once before graph creation"""
    global router_chain, answer_chain, ranking_chain, generic_param_chain, naukri_param_chain

    logger.info("Initializing Job Search chains...")

    router_chain = create_router_chain()
    answer_chain = create_answer_chain()
    ranking_chain = create_ranking_chain()
    generic_param_chain = create_generic_param_extraction_chain()
    naukri_param_chain = create_naukri_param_extraction_chain()

    logger.info("All chains initialized successfully")


def node_router(state: JobSearchState) -> JobSearchState:
    """
    Route user question to appropriate handler.

    Input: state['chat_history_summarized']
    Output: Updates state['routing_decision'] and returns state
    """
    logger.info("Router: Classifying user question")

    result_obj = router_chain.invoke({'chat_history_summarized': state['chat_history_summarized']})
    routing = result_obj.routing_decision

    logger.info(f"Routing decision: {routing}")

    if routing == 'Exit':
        state['routing_decision'] = "node_exit"
    elif routing == 'Answer Simple Question':
        state['routing_decision'] = "node_answer_simple"
    elif routing == 'Job Search':
        state['routing_decision'] = "node_job_search"
    else:
        state['routing_decision'] = "node_answer_simple"  # Default fallback

    return state


def node_answer_simple_question(state: JobSearchState) -> JobSearchState:
    """
    Answer job search related questions (platforms, strategies, tips).

    Input: state['chat_history_summarized']
    Output: Appends answer to both histories, gets user input
    """
    logger.info("Answering simple job search question")

    # Get answer from chain
    result_obj = answer_chain.invoke({'chat_history_summarized': state['chat_history_summarized']})
    answer = result_obj.answer

    # Update both histories
    state['chat_history_summarized'].append(AIMessage(content=answer))
    state['chat_history'].append(AIMessage(content=answer))

    print("\n" + "="*70)
    print("Answer:", answer)
    print("="*70)

    # Get user input
    user_inp = input("\nYour next question (or 'exit' to quit): ")
    state['chat_history_summarized'].append(HumanMessage(content=user_inp))
    state['chat_history'].append(HumanMessage(content=user_inp))

    return state


def node_job_search(state: JobSearchState) -> JobSearchState:
    """
    Execute job search - THE ALL-IN-ONE NODE with 2-LLM param extraction.

    Steps:
    1. Extract generic params (LinkedIn/Indeed) and Naukri params in parallel
    2. If params incomplete and attempts < 2: Ask user
    3. If params incomplete and attempts >= 2: Proceed with available params
    4. Search 3 platforms in parallel (LinkedIn, Indeed, Naukri)
    5. Deduplicate results
    6. Get top 30 by recency
    7. LLM ranks by user preferences
    8. Display ranked jobs
    9. Save to JSON
    10. Get user input

    Input: state['chat_history_summarized'], state['param_collection_attempts']
    Output: Updates state with jobs or asks for more params
    """
    logger.info("Job Search - 2-LLM parameter extraction and search")

    # Step 1: Extract Search Parameters (2 LLM calls in parallel)
    logger.info("Extracting parameters - Generic (LinkedIn/Indeed) and Naukri")

    with ThreadPoolExecutor(max_workers=2) as executor:
        generic_future = executor.submit(
            generic_param_chain.invoke,
            {'chat_history_summarized': state['chat_history_summarized']}
        )
        naukri_future = executor.submit(
            naukri_param_chain.invoke,
            {'chat_history_summarized': state['chat_history_summarized']}
        )

        generic_result = generic_future.result()
        naukri_result = naukri_future.result()

    logger.info(f"Generic params: {generic_result}")
    logger.info(f"Naukri params: {naukri_result}")

    # Store both in state
    state['generic_params'] = {
        'search_term': generic_result.search_term,
        'location': generic_result.location,
        'job_type': generic_result.job_type,
        'is_remote': generic_result.is_remote
    }

    # Dynamically extract all Naukri params (supports any fields from mappings JSON)
    naukri_params = naukri_result.model_dump()
    # Remove metadata fields, keep only filter fields
    naukri_params.pop('params_complete', None)
    naukri_params.pop('question_to_user', None)
    state['naukri_params'] = naukri_params

    # Check completeness (both should be complete)
    params_complete = generic_result.params_complete and naukri_result.params_complete
    state['params_complete'] = params_complete

    # Combine questions if any
    questions = []
    if generic_result.question_to_user:
        questions.append(generic_result.question_to_user)
    if naukri_result.question_to_user:
        questions.append(naukri_result.question_to_user)

    question_to_user = "\n\n".join(questions)

    # Step 2: Check if Parameters Complete
    if not params_complete and state.get('param_collection_attempts', 0) < 2:
        # Need more params - ask user
        logger.info("Parameters incomplete, asking user")

        state['param_collection_attempts'] = state.get('param_collection_attempts', 0) + 1

        # Append question to histories
        state['chat_history_summarized'].append(AIMessage(content=question_to_user))
        state['chat_history'].append(AIMessage(content=question_to_user))

        print("\n" + "="*70)
        print("Question:", question_to_user)
        print("="*70)

        # Get user response
        user_inp = input("\nYour response: ")
        state['chat_history_summarized'].append(HumanMessage(content=user_inp))
        state['chat_history'].append(HumanMessage(content=user_inp))

        # Loop back to router
        return state

    elif not params_complete and state.get('param_collection_attempts', 0) >= 2:
        # Max attempts reached - proceed with available params
        logger.info("Max attempts reached, proceeding with available params")

        # Inform user
        param_summary = f"Generic: {state['generic_params'].get('search_term', 'any')}, Naukri: {state['naukri_params'].get('job_desc', 'any')}"
        inform_msg = f"Proceeding with search: {param_summary}"

        state['chat_history_summarized'].append(AIMessage(content=inform_msg))
        state['chat_history'].append(AIMessage(content=inform_msg))

        print("\n" + "="*70)
        print(inform_msg)
        print("="*70)

    # Step 3: Parallel Job Search
    logger.info("Searching jobs across 3 platforms in parallel")

    def search_linkedin():
        """Search LinkedIn via JobSpy"""
        try:
            from scraper.jobspy_scraper import scrape_jobs

            generic_params = state['generic_params']

            # Build kwargs - only include non-empty values
            kwargs = {
                'search_term': generic_params.get('search_term', ''),
                'results_wanted': 20,
                'output_dir': 'scraper/output/linkedin'
            }

            if generic_params.get('location'):
                kwargs['location'] = generic_params['location']

            if generic_params.get('job_type'):
                kwargs['job_type'] = generic_params['job_type']

            if generic_params.get('is_remote'):
                kwargs['is_remote'] = True

            # JobSpy expects site_name as list for internal filtering
            # But we need to scrape only LinkedIn, so we'll filter after
            result = scrape_jobs(**kwargs)

            jobs = result.get('jobs', [])
            # Filter to only LinkedIn jobs
            linkedin_jobs = [j for j in jobs if j.get('site') == 'linkedin']

            # Add platform field and job_id
            for job in linkedin_jobs:
                job['platform'] = 'linkedin'
                job['job_id'] = f"linkedin_{hash(job.get('job_url', ''))}"

            return linkedin_jobs
        except Exception as e:
            logger.error(f"LinkedIn search failed: {e}")
            import traceback
            traceback.print_exc()
            return []

    def search_indeed():
        """Search Indeed via JobSpy"""
        try:
            from scraper.jobspy_scraper import scrape_jobs

            generic_params = state['generic_params']

            # Build kwargs - only include non-empty values
            kwargs = {
                'search_term': generic_params.get('search_term', ''),
                'results_wanted': 10,
                'output_dir': 'scraper/output/indeed'
            }

            if generic_params.get('location'):
                kwargs['location'] = generic_params['location']

            if generic_params.get('job_type'):
                kwargs['job_type'] = generic_params['job_type']

            if generic_params.get('is_remote'):
                kwargs['is_remote'] = True

            result = scrape_jobs(**kwargs)

            jobs = result.get('jobs', [])
            # Filter to only Indeed jobs
            indeed_jobs = [j for j in jobs if j.get('site') == 'indeed']

            # Add platform field and job_id
            for job in indeed_jobs:
                job['platform'] = 'indeed'
                job['job_id'] = f"indeed_{hash(job.get('job_url', ''))}"

            return indeed_jobs
        except Exception as e:
            logger.error(f"Indeed search failed: {e}")
            import traceback
            traceback.print_exc()
            return []

    def search_naukri():
        """Search Naukri via Naukri Search Scraper"""
        try:
            from scraper.naukri_search_scraper import search_and_extract_jobs

            # Use Naukri-specific params
            naukri_params = state['naukri_params']

            # Build filters - only include non-empty lists
            naukri_filters = {}

            if naukri_params.get('job_desc'):
                naukri_filters['job_desc'] = naukri_params['job_desc']

            if naukri_params.get('experience'):
                naukri_filters['experience'] = naukri_params['experience']

            if naukri_params.get('location'):
                naukri_filters['location'] = naukri_params['location']

            if naukri_params.get('work_mode'):
                naukri_filters['work_mode'] = naukri_params['work_mode']

            if naukri_params.get('department'):
                naukri_filters['department'] = naukri_params['department']

            result = search_and_extract_jobs(naukri_filters, max_results=30)
            jobs = result.get('jobs', [])
            # Add platform field and job_id
            for job in jobs:
                job['platform'] = 'naukri'
                job['job_id'] = f"naukri_{job.get('job_id', hash(job.get('job_url', '')))}"
            return jobs
        except Exception as e:
            logger.error(f"Naukri search failed: {e}")
            return []

    # Execute in parallel
    with ThreadPoolExecutor(max_workers=3) as executor:
        linkedin_future = executor.submit(search_linkedin)
        indeed_future = executor.submit(search_indeed)
        naukri_future = executor.submit(search_naukri)

        try:
            state['linkedin_jobs'] = linkedin_future.result(timeout=120)
            state['indeed_jobs'] = indeed_future.result(timeout=120)
            state['naukri_jobs'] = naukri_future.result(timeout=120)
        except Exception as e:
            logger.error(f"Job search timeout or error: {e}")
            state['linkedin_jobs'] = []
            state['indeed_jobs'] = []
            state['naukri_jobs'] = []

    total_jobs = len(state['linkedin_jobs']) + len(state['indeed_jobs']) + len(state['naukri_jobs'])
    state['total_jobs_count'] = total_jobs

    logger.info(f"Jobs found - LinkedIn: {len(state['linkedin_jobs'])}, Indeed: {len(state['indeed_jobs'])}, Naukri: {len(state['naukri_jobs'])}")
    logger.info(f"Total jobs: {total_jobs}")

    # Step 4: Check Results Count
    if total_jobs == 0:
        logger.info("No jobs found")

        no_jobs_msg = "No jobs found with your requirements. Try different keywords or location."
        state['chat_history_summarized'].append(AIMessage(content=no_jobs_msg))
        state['chat_history'].append(AIMessage(content=no_jobs_msg))

        print("\n" + "="*70)
        print(no_jobs_msg)
        print("="*70)

        # Get user input
        user_inp = input("\nWould you like to refine your search? ")
        state['chat_history_summarized'].append(HumanMessage(content=user_inp))
        state['chat_history'].append(HumanMessage(content=user_inp))

        return state

    # Step 5: Deduplicate
    logger.info("Deduplicating jobs")

    all_jobs = state['linkedin_jobs'] + state['indeed_jobs'] + state['naukri_jobs']

    # Deduplicate by (title.lower(), company.lower())
    seen = set()
    unique_jobs = []

    for job in all_jobs:
        key = (job.get('title', '').lower(), job.get('company', '').lower())
        if key not in seen:
            seen.add(key)
            unique_jobs.append(job)

    state['all_jobs'] = unique_jobs
    logger.info(f"Unique jobs after deduplication: {len(unique_jobs)}")

    # Step 6: Get Top 30 by Recency
    logger.info("Getting top 30 jobs by recency")

    # Sort by date_posted (most recent first)
    # Note: JobSpy returns date_posted, Naukri might have different field
    def get_date(job):
        from dateutil import parser as date_parser

        date_str = job.get('date_posted') or job.get('posted_date', '')

        # Handle None, empty, or 'nan' strings
        if not date_str or str(date_str).lower() in ('nan', 'none', 'null', ''):
            return datetime.min

        try:
            # Try parsing date (format may vary)
            return date_parser.parse(str(date_str))
        except Exception:
            return datetime.min

    unique_jobs.sort(key=get_date, reverse=True)

    top_30 = unique_jobs[:30]
    state['top_jobs_by_recency'] = top_30

    logger.info(f"Top 30 jobs by recency selected")

    # Step 7: LLM-Based Ranking
    logger.info("Ranking jobs by user preferences")

    # Prepare jobs data for ranking (lighter format)
    jobs_for_ranking = []
    for job in top_30:
        jobs_for_ranking.append({
            'job_id': job.get('job_id', ''),
            'title': job.get('title', ''),
            'company': job.get('company', ''),
            'location': job.get('location', ''),
            'skills': job.get('skills', []),
            'experience': job.get('min_amount', '') or job.get('experience_range', ''),
            'salary': job.get('interval', '') or job.get('salary', ''),
            'description': (job.get('description', '') or '')[:200],  # First 200 chars
            'platform': job.get('platform', ''),
            'date_posted': job.get('date_posted', '') or job.get('posted_date', '')
        })

    # Convert date objects to strings for JSON serialization
    from datetime import date
    for job in jobs_for_ranking:
        if 'date_posted' in job:
            date_val = job['date_posted']
            if isinstance(date_val, (date, datetime)):
                job['date_posted'] = date_val.isoformat()
            elif date_val is None or str(date_val).lower() in ('nan', 'none', 'null'):
                job['date_posted'] = ''

    # Invoke ranking chain
    ranking_result = ranking_chain.invoke({
        'chat_history_summarized': state['chat_history_summarized'],
        'jobs': json.dumps(jobs_for_ranking, indent=2)
    })

    ranked_job_ids = ranking_result.ranked_job_ids
    ranking_reasoning = ranking_result.reasoning

    logger.info(f"Ranking reasoning: {ranking_reasoning}")

    # Reorder jobs based on ranked IDs
    job_id_to_job = {job['job_id']: job for job in top_30}
    ranked_jobs = []
    for job_id in ranked_job_ids:
        if job_id in job_id_to_job:
            ranked_jobs.append(job_id_to_job[job_id])

    # Add any jobs that weren't ranked (shouldn't happen, but safety)
    for job in top_30:
        if job not in ranked_jobs:
            ranked_jobs.append(job)

    state['ranked_jobs'] = ranked_jobs

    logger.info(f"Jobs ranked successfully")

    # Step 8: Display Ranked Jobs
    logger.info("Displaying ranked jobs")

    formatted_msg = f"Found {total_jobs} jobs total. Showing top {len(ranked_jobs)} ranked by relevance to your preferences:\n\n"
    formatted_msg += f"Ranking: {ranking_reasoning}\n\n"

    for i, job in enumerate(ranked_jobs, 1):
        formatted_msg += f"**{i}. {job.get('title', 'N/A')}** at {job.get('company', 'N/A')}\n"
        formatted_msg += f"   Location: {job.get('location', 'N/A')}\n"

        experience = job.get('min_amount') or job.get('experience_range', 'N/A')
        if experience and experience != 'N/A':
            formatted_msg += f"   Experience: {experience}\n"

        salary = job.get('interval') or job.get('salary', '')
        if salary:
            formatted_msg += f"   Salary: {salary}\n"

        skills = job.get('skills', [])
        if skills and isinstance(skills, list):
            formatted_msg += f"   Skills: {', '.join(skills[:5])}\n"

        formatted_msg += f"   Platform: {job.get('platform', 'N/A')}\n"

        date_posted = job.get('date_posted') or job.get('posted_date', '')
        if date_posted:
            formatted_msg += f"   Posted: {date_posted}\n"

        formatted_msg += f"   Link: {job.get('job_url', 'N/A')}\n\n"

    state['chat_history_summarized'].append(AIMessage(content=formatted_msg))
    state['chat_history'].append(AIMessage(content=formatted_msg))

    print("\n" + "="*70)
    print(formatted_msg)
    print("="*70)

    # Step 9: Save Results to JSON
    logger.info("Saving results to JSON")

    search_id = str(uuid.uuid4())
    state['search_id'] = search_id

    user_dir = Path(f"data/artifacts/{state['user_id']}/job_searches")
    user_dir.mkdir(parents=True, exist_ok=True)

    filepath = user_dir / f"search_{search_id}.json"

    # Combine search params from both generic and Naukri for reference
    combined_params = {
        "generic": state.get('generic_params', {}),
        "naukri": state.get('naukri_params', {})
    }

    with open(filepath, 'w') as f:
        json.dump({
            "search_id": search_id,
            "search_params": combined_params,
            "total_jobs_count": total_jobs,
            "ranking_reasoning": ranking_reasoning,
            "jobs": ranked_jobs
        }, f, indent=2, default=str)

    state['artifact_path'] = str(filepath)
    logger.info(f"Results saved to {filepath}")

    # Step 10: Get User Input
    user_inp = input("\nAnything else? (or 'exit'): ")
    state['chat_history_summarized'].append(HumanMessage(content=user_inp))
    state['chat_history'].append(HumanMessage(content=user_inp))

    return state


def node_check_tokens(state: JobSearchState) -> JobSearchState:
    """
    Check token count and route to summarization if needed.

    Input: state['chat_history']
    Output: Updates state['routing_decision'] and returns state
    """
    token_count = count_message_tokens(state['chat_history'])

    from src.utils.config_loader import get_config
    config = get_config()
    threshold = config.get_agent_config("job_search").get("summary_threshold", 5000)

    logger.info(f"Token count: {token_count}/{threshold}")

    if token_count > threshold:
        logger.info("Token threshold exceeded, routing to summarization")
        state['routing_decision'] = "node_handoff_summarizer"
    else:
        state['routing_decision'] = "node_router"

    return state


def node_handoff_summarizer(state: JobSearchState) -> JobSearchState:
    """
    Handoff to Summarization Agent.

    Input: state['chat_history'], state['chat_history_summarized']
    Output: Calls Summarization Agent, receives summary
    """
    logger.info("Handing off to Summarization Agent")

    from src.agents.summarization.graph import create_summarization_agent

    # Create summarization agent
    summarizer = create_summarization_agent()

    # Prepare input
    summarization_input = {
        "chat_history": state['chat_history'],
        "chat_history_summarized": state['chat_history_summarized'],
        "user_id": state['user_id'],
        "session_id": state['session_id'],
        "agent_name": "job_search",
        "save_to_db": True,
        "summary_message": AIMessage(content=""),
        "summary_heading": ""
    }

    # Call summarization agent (handoff)
    result = summarizer.invoke(summarization_input)

    # Receive summary
    summary_message = result.get('summary_message')

    # Update state
    state['chat_history_summarized'] = [summary_message]
    state['chat_history'] = []  # Clear chat_history after summarization

    logger.info("Received summary from Summarization Agent")
    print("\n" + "="*70)
    print("Conversation summarized (tokens exceeded threshold)")
    print("="*70)

    return state


def node_exit(state: JobSearchState) -> JobSearchState:
    """
    Exit to orchestrator.

    Input: state
    Output: Prints exit message, returns state
    """
    print("\n" + "="*70)
    print("Returning to orchestrator...")
    print("="*70)

    state['agent_status'] = 'completed'
    state['next_action'] = 'return_to_orchestrator'

    return state
