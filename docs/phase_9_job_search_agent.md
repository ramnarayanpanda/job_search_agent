# Phase 9: Job Search Agent - Implementation Plan

**Goal**: Build job search agent with multi-platform scraping, intelligent filtering, and result management

**Duration**: 4-5 days

**Status**: 📋 Ready for Implementation

**Type**: Worker Agent (Domain-Specific)

**Dependencies**: Phase 4 (Job Scraper), Phase 5 (Research Agent), Phase 6 (Summarization Agent)

---

## Context

The Job Search Agent helps users find relevant job opportunities by:
- Collecting job search parameters through guided conversation
- Searching multiple platforms in parallel (LinkedIn, Indeed, Naukri)
- Deduplicating and ranking results by relevance
- Storing job results as artifacts (JSON + ChromaDB for retrieval)
- Routing follow-up questions to appropriate agents (interview prep, resume builder)

---

## What's Correct in Original Flow ✅

1. Router checks job search vs other context ✓
2. Parameter validation from chat history ✓
3. Parallel search across platforms ✓
4. Deduplication and ranking ✓
5. Routing follow-up questions to orchestrator ✓

---

## Issues Fixed in This Plan ⚠️

### Issue 1: **MISSING SUMMARIZATION!**
**Fix**: Added token count check after showing results (job lists can be HUGE)

### Issue 2: "Show means store in output json" unclear
**Fix**: Format jobs for LLM to present to user, THEN save to JSON + ChromaDB

### Issue 3: Zero results handling missing
**Fix**: Added **"check_results_count"** with tiered fallback (like Naukri scraper)

### Issue 4: No token management for large result sets
**Fix**: Added pagination - show top 10 first, user can ask for more

### Issue 5: Context passing approach
**Fix**: Job details flow naturally via chat_history messages, not explicit handoff_context

### Issue 6: Context retrieval approach
**Fix**: Use utility function with LLM-generated search queries, not separate nodes

### Issue 7: No exit path detection
**Fix**: Added exit intent detection

---

## State Definition

### JobSearchState (TypedDict)

```python
from typing import TypedDict, List, Optional, Dict
from langchain_core.messages import BaseMessage

class JobSearchState(TypedDict):
    # CORE
    chat_history: List[BaseMessage]
    """Full conversation history for this worker agent."""
    
    chat_history_summarized: Optional[str]
    """Summarized context received from orchestrator."""
    
    user_id: str
    """User identifier."""
    
    session_id: str
    """Session identifier."""
    
    # TOKEN MANAGEMENT
    token_count: int
    """Current conversation token count."""
    
    # JOB SEARCH PARAMETERS
    search_params: Dict[str, any]
    """Collected job search parameters.
    Keys: role, location, experience, salary, job_type, remote, etc.
    """
    
    params_complete: bool
    """Flag indicating if all required params are collected."""
    
    missing_params: List[str]
    """Parameters still needed for search."""
    
    # JOB RESULTS
    linkedin_results: List[Dict]
    """Jobs from LinkedIn."""
    
    indeed_results: List[Dict]
    """Jobs from Indeed."""
    
    naukri_results: List[Dict]
    """Jobs from Naukri."""
    
    all_jobs: List[Dict]
    """Deduplicated and ranked jobs from all platforms."""
    
    displayed_jobs: List[Dict]
    """Jobs currently shown to user (pagination)."""
    
    total_results_count: int
    """Total number of jobs found."""
    
    current_page: int
    """Current page for pagination (0-indexed)."""
    
    jobs_per_page: int
    """Number of jobs to show per page (default: 10)."""
    
    # ARTIFACTS
    artifact_path: Optional[str]
    """Path to saved job results JSON file."""
    
    search_id: Optional[str]
    """UUID for this job search."""
    
    # ROUTING
    routing_decision: str
    """Next action: 'job_search' | 'refine_search' | 'followup_question' | 'non_jobsearch' | 'exit'"""
    
    followup_type: Optional[str]
    """Type of followup: 'interview_prep' | 'resume_builder' | None"""
    
    selected_job: Optional[Dict]
    """Job user is asking about (saved in chat for context)."""
    
    # STATUS
    agent_status: str
    """Agent status: 'active' | 'completed' | 'error'"""
    
    next_action: str
    """Next action: 'continue' | 'return_to_orchestrator'"""
```

---

## Corrected & Improved Flow

```
Entry Point (from orchestrator with chat_history + chat_history_summarized)
    ↓
[router] → Classify: job_search | refine_search | followup_question | non_jobsearch | exit
    ↓
    ├──> job_search → [validate_search_params]
    ├──> refine_search → [update_search_params]
    ├──> followup_question → [add_job_context_to_chat] → [route_to_orchestrator] → END
    ├──> non_jobsearch → [route_to_orchestrator] → END
    └──> exit → [route_to_orchestrator] → END
         ↓
[validate_search_params]
    ├──> params_complete → [parallel_job_search]
    └──> params_missing → [ask_for_params] → [user_feedback] → [router]
         ↓
[parallel_job_search] → LinkedIn + Indeed + Naukri in parallel (Phase 4 scrapers)
    ↓
[check_results_count]
    ├──> zero_results → [relax_filters] → [parallel_job_search] (retry)
    └──> has_results → [deduplicate_and_rank]
         ↓
[format_jobs_for_display] → Top 10 formatted for LLM
    ↓
[save_results_to_json] → data/artifacts/{user_id}/job_searches/
    ↓
[save_to_chromadb] → Store all jobs for future retrieval
    ↓
[check_tokens] → (>5k? → summarization handoff)
    ↓
[user_feedback] → Show results, ask for next action
    ↓
[router] → (refine? → loop) | (apply help? → orchestrator with job context) | (done? → orchestrator)

NOTE: When returning to orchestrator, worker sends full chat_history back.
Orchestrator appends worker's chat_history to its chat_history_summarized.
Job details flow naturally via chat messages.
```

---

## Node Specifications

### Node 1: router

**Classification Criteria**:
- **job_search**: User wants to search for jobs (first time or new search)
- **refine_search**: User wants to modify search parameters
- **followup_question**: User asks about specific job (e.g., "help me prepare for job #3", "update resume for this role")
- **non_jobsearch**: Interview prep, resume building (without job context), unrelated topics
- **exit**: User wants to end/switch topic

**Logic**:
```python
def router(state: JobSearchState) -> JobSearchState:
    from src.llm.llm_factory import LLMFactory
    from src.utils.config_loader import get_config
    
    config = get_config()
    llm = LLMFactory.create_provider("job_search", config)
    
    latest_message = state["chat_history"][-1].content
    
    # Check if jobs are currently displayed
    has_results = state.get("displayed_jobs") and len(state["displayed_jobs"]) > 0
    
    prompt = f"""Classify the following user message into ONE category:

Categories:
- "job_search": User wants to search for jobs (new search)
- "refine_search": User wants to modify/refine current search parameters
- "followup_question": User asks about a specific job (e.g., "help me prepare", "tell me more about #3")
- "non_jobsearch": Interview prep, resume building, or unrelated topics (without job context)
- "exit": User wants to end/switch topic

Current state: {"Jobs displayed" if has_results else "No jobs displayed"}

User message: {latest_message}

Respond with ONLY the category name."""
    
    response = llm.invoke([HumanMessage(content=prompt)])
    classification = response.content.strip().lower()
    
    valid_routes = ["job_search", "refine_search", "followup_question", "non_jobsearch", "exit"]
    if classification not in valid_routes:
        classification = "job_search"
    
    state["routing_decision"] = classification
    return state
```

---

### Node 2: validate_search_params

**Logic**:
1. Check if required params are present
2. Required: role (or keywords)
3. Optional but recommended: location, experience, salary, job_type

```python
def validate_search_params(state: JobSearchState) -> JobSearchState:
    from src.llm.llm_factory import LLMFactory
    from src.utils.config_loader import get_config
    
    # Extract params from conversation using LLM
    config = get_config()
    llm = LLMFactory.create_provider("job_search", config)
    
    # Get conversation history
    conversation = "\n".join([m.content for m in state["chat_history"][-5:]])
    
    prompt = f"""Extract job search parameters from this conversation.

Conversation:
{conversation}

Extract these parameters (use empty string if not mentioned):
- role: Job title/keywords (REQUIRED)
- location: City/country
- experience: Years of experience (e.g., "0-2", "3-5", "5+")
- salary: Expected salary range
- job_type: full_time, part_time, internship, contract
- remote: yes, no, hybrid
- skills: Comma-separated skills

Return as JSON."""
    
    response = llm.invoke([HumanMessage(content=prompt)])
    
    import json
    try:
        params = json.loads(response.content)
    except:
        params = {}
    
    state["search_params"] = params
    
    # Check if required params present
    required = ["role"]
    missing = [p for p in required if p not in params or not params[p]]
    
    state["missing_params"] = missing
    state["params_complete"] = len(missing) == 0
    
    if missing:
        state["routing_decision"] = "params_missing"
    else:
        state["routing_decision"] = "params_complete"
    
    return state
```

---

### Node 3: ask_for_params

**Logic**:
```python
def ask_for_params(state: JobSearchState) -> JobSearchState:
    missing = state["missing_params"]
    
    prompt = f"""I need more information to search for jobs:

Missing: {', '.join(missing)}

Please provide:
- Role/job title you're looking for (e.g., "Python Developer", "Data Scientist")
- (Optional) Location, experience level, salary range, job type"""
    
    state["chat_history"].append(AIMessage(content=prompt))
    
    return state
```

---

### Node 4: parallel_job_search

**Logic**:
1. Use Phase 4 job scrapers in parallel
2. LinkedIn, Indeed, Naukri
3. Collect results

```python
def parallel_job_search(state: JobSearchState) -> JobSearchState:
    from concurrent.futures import ThreadPoolExecutor
    from scraper.jobspy_scraper import scrape_jobspy  # LinkedIn + Indeed
    from scraper.naukri_search_scraper import NaukriSearchScraper
    
    params = state["search_params"]
    
    # Prepare search parameters for each platform
    def search_linkedin():
        return scrape_jobspy(
            site_name="linkedin",
            search_term=params.get("role", ""),
            location=params.get("location", "India"),
            results_wanted=50
        )
    
    def search_indeed():
        return scrape_jobspy(
            site_name="indeed",
            search_term=params.get("role", ""),
            location=params.get("location", "India"),
            results_wanted=50
        )
    
    def search_naukri():
        scraper = NaukriSearchScraper()
        return scraper.scrape_with_filters(
            keywords=params.get("role", ""),
            location=params.get("location", ""),
            experience=params.get("experience", ""),
            # ... other filters
            max_results=50
        )
    
    # Execute in parallel
    with ThreadPoolExecutor(max_workers=3) as executor:
        futures = {
            "linkedin": executor.submit(search_linkedin),
            "indeed": executor.submit(search_indeed),
            "naukri": executor.submit(search_naukri)
        }
        
        results = {}
        for platform, future in futures.items():
            try:
                results[platform] = future.result(timeout=60)
            except Exception as e:
                logger.error(f"{platform} search failed: {e}")
                results[platform] = []
    
    state["linkedin_results"] = results.get("linkedin", [])
    state["indeed_results"] = results.get("indeed", [])
    state["naukri_results"] = results.get("naukri", [])
    
    # Count total
    total = len(state["linkedin_results"]) + len(state["indeed_results"]) + len(state["naukri_results"])
    state["total_results_count"] = total
    
    return state
```

---

### Node 5: check_results_count

**Logic**:
```python
def check_results_count(state: JobSearchState) -> JobSearchState:
    total = state["total_results_count"]
    
    if total == 0:
        state["routing_decision"] = "zero_results"
    elif total < 15:  # Below threshold
        state["routing_decision"] = "few_results"
    else:
        state["routing_decision"] = "has_results"
    
    return state
```

---

### Node 6: relax_filters

**Logic**:
```python
def relax_filters(state: JobSearchState) -> JobSearchState:
    """Relax filters to get more results (tiered fallback)."""
    
    params = state["search_params"]
    
    # Remove least important filters first
    if "salary" in params:
        del params["salary"]
        logger.info("Relaxed: salary")
    elif "experience" in params:
        del params["experience"]
        logger.info("Relaxed: experience")
    elif "remote" in params:
        del params["remote"]
        logger.info("Relaxed: remote")
    
    state["search_params"] = params
    state["chat_history"].append(AIMessage(
        content="No jobs found with those filters. Trying with relaxed criteria..."
    ))
    
    return state
```

---

### Node 7: deduplicate_and_rank

**Logic**:
```python
def deduplicate_and_rank(state: JobSearchState) -> JobSearchState:
    """Deduplicate jobs across platforms and rank by relevance."""
    
    all_jobs = []
    all_jobs.extend(state["linkedin_results"])
    all_jobs.extend(state["indeed_results"])
    all_jobs.extend(state["naukri_results"])
    
    # Deduplicate by title + company
    seen = set()
    unique_jobs = []
    
    for job in all_jobs:
        key = (job.get("title", "").lower(), job.get("company", "").lower())
        if key not in seen:
            seen.add(key)
            unique_jobs.append(job)
    
    # Rank by platform priority and date
    # Priority: LinkedIn (5), Indeed (2), Naukri (rest)
    def rank_job(job):
        platform_scores = {"linkedin": 1000, "indeed": 500, "naukri": 0}
        platform = job.get("platform", "unknown")
        return platform_scores.get(platform, 0)
    
    unique_jobs.sort(key=rank_job, reverse=True)
    
    state["all_jobs"] = unique_jobs
    state["total_results_count"] = len(unique_jobs)
    
    return state
```

---

### Node 8: format_jobs_for_display

**Logic**:
```python
def format_jobs_for_display(state: JobSearchState) -> JobSearchState:
    """Format top 10 jobs for display to user."""
    
    jobs_per_page = state.get("jobs_per_page", 10)
    current_page = state.get("current_page", 0)
    
    start_idx = current_page * jobs_per_page
    end_idx = start_idx + jobs_per_page
    
    jobs_to_show = state["all_jobs"][start_idx:end_idx]
    state["displayed_jobs"] = jobs_to_show
    
    # Format for LLM presentation
    formatted = f"Found {state['total_results_count']} jobs. Showing top {len(jobs_to_show)}:\n\n"
    
    for i, job in enumerate(jobs_to_show, 1):
        formatted += f"**{i}. {job.get('title', 'N/A')}** at {job.get('company', 'N/A')}\n"
        formatted += f"   Location: {job.get('location', 'N/A')}\n"
        formatted += f"   Platform: {job.get('platform', 'N/A')}\n"
        if job.get('salary'):
            formatted += f"   Salary: {job['salary']}\n"
        formatted += f"   Link: {job.get('job_url', 'N/A')}\n\n"
    
    state["chat_history"].append(AIMessage(content=formatted))
    
    return state
```

---

### Node 9: save_results_to_json

**Logic**:
```python
def save_results_to_json(state: JobSearchState) -> JobSearchState:
    import uuid
    import json
    from pathlib import Path
    
    search_id = str(uuid.uuid4())
    state["search_id"] = search_id
    
    user_dir = Path(f"data/artifacts/{state['user_id']}/job_searches")
    user_dir.mkdir(parents=True, exist_ok=True)
    
    filepath = user_dir / f"search_{search_id}.json"
    
    with open(filepath, 'w') as f:
        json.dump({
            "search_id": search_id,
            "search_params": state["search_params"],
            "total_results": state["total_results_count"],
            "jobs": state["all_jobs"]
        }, f, indent=2)
    
    state["artifact_path"] = str(filepath)
    
    return state
```

---

### Node 10: save_to_chromadb

**Logic**:
```python
def save_to_chromadb(state: JobSearchState) -> JobSearchState:
    """Store job results in ChromaDB for future retrieval."""
    from src.db_utils.vector_db import VectorDB
    
    vector_db = VectorDB()
    
    # Store each job as a document
    for job in state["all_jobs"][:20]:  # Store top 20
        job_text = f"{job.get('title')} at {job.get('company')}\n{job.get('description', '')}"
        
        vector_db.store_document_chunks(
            user_id=state["user_id"],
            session_id=state["session_id"],
            doc_path=job.get("job_url", ""),
            doc_type="job_listing",
            agent_name="job_search",
            summary_heading=f"{job.get('title')} - {job.get('company')}",
            content=job_text
        )
    
    return state
```

---

### Node 11: add_job_context_to_chat

**Logic**:
```python
def add_job_context_to_chat(state: JobSearchState) -> JobSearchState:
    """Add job details to chat history for natural context flow."""
    from src.llm.llm_factory import LLMFactory
    from src.utils.config_loader import get_config
    
    config = get_config()
    llm = LLMFactory.create_provider("job_search", config)
    
    latest_message = state["chat_history"][-1].content
    
    # Extract job reference (e.g., "job #3", "the second one")
    prompt = f"""User is asking about a job. Extract:
1. Job number/index (if mentioned)
2. Intent: "interview_prep" or "resume_builder"

User message: {latest_message}

Return JSON: {{"job_index": <number or null>, "intent": "<intent>"}}"""
    
    response = llm.invoke([HumanMessage(content=prompt)])
    
    import json
    try:
        result = json.loads(response.content)
        job_idx = result.get("job_index")
        intent = result.get("intent")
        
        if job_idx is not None and job_idx > 0:
            # Get job details
            displayed_jobs = state.get("displayed_jobs", [])
            if job_idx <= len(displayed_jobs):
                selected_job = displayed_jobs[job_idx - 1]
                state["selected_job"] = selected_job
                
                # Add job details to chat history (natural flow)
                job_details_msg = f"""Job details for reference:
- Title: {selected_job.get('title')}
- Company: {selected_job.get('company')}
- Location: {selected_job.get('location')}
- Description: {selected_job.get('description', 'N/A')[:200]}..."""
                
                state["chat_history"].append(AIMessage(content=job_details_msg))
        
        state["followup_type"] = intent
        
    except:
        state["followup_type"] = "interview_prep"  # Default
    
    return state
```

---

### Node 12: check_tokens

**Logic**:
```python
def check_tokens(state: JobSearchState) -> JobSearchState:
    from src.utils.token_counter import count_message_tokens
    
    token_count = count_message_tokens(state["chat_history"])
    state["token_count"] = token_count
    
    if token_count > 5000:
        state["routing_decision"] = "summarize"
    else:
        state["routing_decision"] = "user_feedback"
    
    return state
```

---

### Node 13: route_to_orchestrator

**Logic**:
```python
def route_to_orchestrator(state: JobSearchState) -> JobSearchState:
    state["agent_status"] = "completed"
    state["next_action"] = "return_to_orchestrator"
    
    logger.info("Routing back to orchestrator")
    
    # NOTE: Orchestrator will receive state["chat_history"] and append to its chat_history_summarized
    # Job details flow naturally via chat messages (no explicit handoff_context)
    
    return state
```

---

## Configuration

### config/settings.yaml

```yaml
agents:
  job_search:
    model: azure-chat-completions-gpt-5-2-2025-12-11-sandbox
    temperature: 0.2
    max_tokens: 3000
    summary_threshold: 5000
    max_results_per_source: 50
    jobs_per_page: 10  # Pagination
```

---

## Testing Checklist

- [ ] Context retrieval via utility function (LLM-generated queries) if needed
- [ ] Parameter extraction from conversation
- [ ] Parallel job search (LinkedIn, Indeed, Naukri)
- [ ] Deduplication and ranking
- [ ] Pagination (show 10, user can ask for more)
- [ ] Zero results handling with filter relaxation
- [ ] Save results to JSON
- [ ] Save to ChromaDB
- [ ] Follow-up routing with job context added to chat_history
- [ ] Summarization at 5k tokens
- [ ] Non-jobsearch questions route to orchestrator
- [ ] Exit intent detection
- [ ] Worker returns chat_history to orchestrator
- [ ] Job details flow naturally via chat messages

---

## What's New in This Plan

1. ✅ **State Structure**: chat_history + chat_history_summarized (from orchestrator)
2. ✅ **Context Retrieval**: Utility function with LLM-generated queries (if needed, not always required)
3. ✅ **Natural Flow**: Job details flow via chat messages, not explicit handoff_context
4. ✅ **Summarization**: Added token checks after results
5. ✅ **Pagination**: Show 10 jobs at a time
6. ✅ **Zero Results Handling**: Tiered fallback
7. ✅ **ChromaDB Storage**: Store jobs for retrieval
8. ✅ **Job Context in Chat**: Add job details to chat_history before routing
9. ✅ **Artifact Storage**: JSON files for job results
10. ✅ **Exit Paths**: Exit intent detection

---

**Status**: Ready for Implementation ✅  
**Dependencies**: Phase 4 (Job Scraper), Phase 5 (Research Agent), Phase 6 (Summarization Agent)
