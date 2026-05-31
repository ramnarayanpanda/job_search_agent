# Job Search Agent - Implementation Plan

## Project Overview

**Goal**: Build an intelligent agent that searches and aggregates job opportunities for candidates based on their resume/experience and preferences.

**Input**: 
- Candidate resume (PDF/text) OR manual entry of experience/skills
- Interactive clarification (job preferences, salary range, location, etc.)

**Output**:
- Company name
- Job source (LinkedIn, Naukri, Indeed, etc.)
- Job requirements/description
- Salary information
- Other relevant details (location, work mode, benefits)

**Tech Stack**:
- Python 3.10+
- LangGraph (agent orchestration and state management)
- LLM Provider (Claude/GPT-4 for intelligent parsing and extraction)
- Web scraping tools (Playwright/Selenium for dynamic content)
- API integrations (LinkedIn API, job board APIs where available)

---

## Architecture Design

### 1. LangGraph State Machine Design

The agent will use a **graph-based workflow** with the following nodes:

```
START
  ↓
[Input Processing] → Parse resume OR collect candidate details
  ↓
[Candidate Profile Creation] → Structure candidate info (skills, experience, preferences)
  ↓
[Clarification Check] → Determine if more info needed from candidate
  ↓ (if needed)
[Interactive Q&A] → Ask follow-up questions (job type, salary, location, etc.)
  ↓ (loop back if needed)
[Search Planning] → Determine which sources to search and search queries
  ↓
[Multi-Source Search] → Parallel search across LinkedIn, Naukri, Indeed, etc.
  ↓
[Result Aggregation] → Combine and deduplicate results
  ↓
[Result Ranking] → Score jobs by relevance to candidate profile
  ↓
[Output Formatting] → Structure final output
  ↓
END
```

**State Schema**:
```python
class JobSearchState:
    - candidate_info: Dict (skills, experience, education, preferences)
    - clarification_needed: bool
    - clarification_questions: List[str]
    - clarification_answers: Dict
    - search_queries: List[Dict]
    - raw_results: List[JobListing]
    - aggregated_results: List[JobListing]
    - ranked_results: List[JobListing]
    - status: str (processing, clarifying, searching, complete)
```

### 2. Core Components

#### A. Resume Parser
- **Purpose**: Extract structured information from resume (PDF/DOCX/TXT)
- **Approach**: 
  - Use PyPDF2/pdfplumber for PDF parsing
  - Use LLM (Claude/GPT-4) for intelligent extraction
  - Extract: name, email, phone, skills, experience, education, certifications
- **Reuse Pattern**: Similar to LLM structured output patterns from existing codebase (`src/core/models.py`)

#### B. Candidate Profile Manager
- **Purpose**: Maintain structured candidate profile
- **Approach**:
  - Pydantic models for validation (similar to `search-training-platform/.agent/config/models.py`)
  - Profile schema: personal_info, skills, experience, preferences, constraints
- **Pattern**: Hierarchical configuration like existing `ConfigManager`

#### C. Interactive Clarification Engine
- **Purpose**: Ask intelligent follow-up questions to fill gaps
- **Approach**:
  - LLM-powered question generation based on missing info
  - Conversational flow using LangGraph conditional edges
  - Questions: job role preference, salary range, location, work mode (remote/hybrid/onsite), industry preference
- **Reuse**: Prompt registry pattern (`src/core/prompt_registry.py`)

#### D. Multi-Source Job Search Engine
- **Purpose**: Search across multiple job boards in parallel
- **Approach**:
  - **LinkedIn**: Selenium/Playwright for scraping (LinkedIn API has limited public access)
  - **Naukri**: Web scraping with Beautiful Soup + requests
  - **Indeed**: API if available, else scraping
  - **General Web Search**: Use Tavily API or SerpAPI for broad job search
- **Reuse Patterns**:
  - API client pattern from `browse_api_client.py` (OAuth, retry, connection pooling)
  - Parallel scraping from `scrape_images_parallel.py` (async, rate limiting, caching)
  - Retry logic from `chomsky.py`

#### E. Result Aggregator & Deduplicator
- **Purpose**: Combine results from multiple sources and remove duplicates
- **Approach**:
  - Fuzzy matching on job title + company name
  - Use LLM to determine if two jobs are the same (different titles, same role)
  - Normalize data structure across sources
- **Pattern**: Similar to evaluation result aggregation in existing codebase

#### F. Job Relevance Ranker
- **Purpose**: Score jobs based on candidate profile match
- **Approach**:
  - LLM-based scoring: skills match, experience level match, location match, salary match
  - Weighted scoring system (skills 40%, experience 30%, preferences 30%)
  - Sort by relevance score
- **Reuse**: Metrics calculation patterns from `tools/metrics.py`

#### G. Output Formatter
- **Purpose**: Present results in structured, readable format
- **Output Formats**:
  - JSON (for API integration)
  - Markdown table (for human readability)
  - CSV (for export)
- **Structure**: Company, Role, Source, Salary, Location, Match Score, Apply Link, Posted Date

---

## Leveraging Existing Codebase Patterns

### 1. Configuration Management
**From**: `/src/config/config_manager.py` and `search-training-platform/.agent/config/`

**Apply To Job Search Agent**:
- YAML configuration for:
  - LLM provider settings (model, temperature, max_tokens)
  - Job board credentials/API keys
  - Search parameters (max results per source, timeout)
  - Retry/rate limiting configs
- Environment variable overrides for secrets
- Pydantic models for validation

**File**: `job_search_agent/config/settings.yaml`

### 2. LLM Provider Architecture
**From**: `/src/core/llm_providers/base.py` and `chomsky.py`

**Apply To Job Search Agent**:
- Extend `BaseLLMProvider` for job search LLM interactions
- Reuse retry logic with exponential backoff
- Reuse token management and prompt sanitization
- Support multiple LLM providers (Claude, GPT-4, Gemini)

**Files**: 
- `job_search_agent/src/llm/job_search_llm_provider.py`
- Inherit retry, health check, response parsing

### 3. API Client Pattern
**From**: `/src/core/browse_api_client.py`

**Apply To Job Search Agent**:
- Build similar clients for job boards with APIs
- OAuth2 token management (file-based cache + auto-refresh)
- Automatic retry on 401/429/500
- Connection pooling via `requests.Session`
- Proxy support for rate limit avoidance

**Files**:
- `job_search_agent/src/clients/linkedin_client.py`
- `job_search_agent/src/clients/naukri_client.py`
- `job_search_agent/src/clients/indeed_client.py`

### 4. Parallel Web Scraping
**From**: `/scripts/blip2/scrape_images_parallel.py`

**Apply To Job Search Agent**:
- `aiohttp` for async parallel job board scraping
- Connection pooling with `TCPConnector`
- Rate limiting with configurable delays
- Persistent cache for resume capability (avoid re-scraping)
- Batch checkpointing for crash recovery
- Progress tracking

**File**: `job_search_agent/src/scrapers/parallel_job_scraper.py`

### 5. Prompt Management
**From**: `/src/core/prompt_registry.py` and `/config/prompts.yaml`

**Apply To Job Search Agent**:
- YAML-based prompt storage for:
  - Resume parsing prompts
  - Clarification question generation
  - Job relevance scoring
  - Deduplication logic
- Template variables with dynamic substitution
- Model-specific parameters

**File**: `job_search_agent/config/prompts.yaml`

### 6. Tracking & Monitoring
**From**: `search-training-platform/src/agentic_search_training/tools/tracking.py`

**Apply To Job Search Agent**:
- Track search iterations (how many searches, which sources)
- Monitor success rates per job board
- Log failures and auto-fix capabilities
- Persist search history (YAML/Markdown)

**File**: `job_search_agent/src/tracking/search_tracker.py`

---

## File Structure

```
other_repos/job_search_agent/
│
├── config/
│   ├── settings.yaml           # Main configuration (LLM, job boards, search params)
│   ├── prompts.yaml            # Prompt templates for LLM interactions
│   └── logging.yaml            # Logging configuration
│
├── src/
│   ├── agent/
│   │   ├── graph.py            # LangGraph state machine definition
│   │   ├── nodes.py            # Node implementations (input_processing, search, etc.)
│   │   └── state.py            # State schema (Pydantic models)
│   │
│   ├── llm/
│   │   ├── job_search_llm_provider.py  # Extends BaseLLMProvider
│   │   └── prompt_manager.py           # Prompt registry for job search
│   │
│   ├── parsers/
│   │   ├── resume_parser.py    # Extract info from resume
│   │   └── job_parser.py       # Parse job listings from HTML/JSON
│   │
│   ├── clients/
│   │   ├── base_client.py      # Base API client (retry, auth, pooling)
│   │   ├── linkedin_client.py  # LinkedIn scraper/API
│   │   ├── naukri_client.py    # Naukri scraper
│   │   ├── indeed_client.py    # Indeed API/scraper
│   │   └── web_search_client.py # Tavily/SerpAPI for general search
│   │
│   ├── scrapers/
│   │   ├── parallel_job_scraper.py  # Async parallel scraping
│   │   └── scraper_utils.py         # Rate limiting, caching
│   │
│   ├── models/
│   │   ├── candidate.py        # Candidate profile models
│   │   ├── job.py              # Job listing models
│   │   └── search.py           # Search query models
│   │
│   ├── core/
│   │   ├── aggregator.py       # Aggregate and deduplicate results
│   │   ├── ranker.py           # Rank jobs by relevance
│   │   └── formatter.py        # Output formatting (JSON, MD, CSV)
│   │
│   ├── tracking/
│   │   └── search_tracker.py   # Track search history and metrics
│   │
│   └── utils/
│       ├── config_loader.py    # Load configuration with overrides
│       ├── retry.py            # Retry decorators and utilities
│       └── cache.py            # File-based caching
│
├── tests/
│   ├── unit/                   # Unit tests for each component
│   └── integration/            # Integration tests for full workflow
│
├── data/
│   ├── cache/                  # Cached job listings
│   └── tracking/               # Search history logs
│
├── notebooks/
│   └── exploration.ipynb       # Experimentation and debugging
│
├── requirements.txt            # Python dependencies
├── README.md                   # Project documentation
└── .env.example                # Environment variable template
```

---

## Technology Stack & Dependencies

### Core Libraries
1. **LangGraph** (0.2.x): Agent orchestration and state management
2. **LangChain Core** (0.3.x): Message formatting and LLM abstractions
3. **Pydantic** (2.x): Data validation and settings management
4. **aiohttp**: Async HTTP for parallel scraping
5. **requests**: Synchronous HTTP for API clients

### LLM Providers
1. **anthropic**: Claude API
2. **openai**: GPT-4 API
3. **google-generativeai**: Gemini API (optional)

### Resume Parsing
1. **PyPDF2** or **pdfplumber**: PDF resume parsing
2. **python-docx**: Word document parsing
3. **pytesseract**: OCR for image-based resumes (optional)

### Web Scraping
1. **Playwright** or **Selenium**: Dynamic content scraping (LinkedIn)
2. **Beautiful Soup 4**: HTML parsing
3. **lxml**: Fast XML/HTML parsing

### Search & APIs
1. **tavily-python**: Tavily search API (for web search)
2. **serpapi**: Google search API (alternative)
3. **linkedin-api** (unofficial): LinkedIn data access (if available)

### Utilities
1. **pyyaml**: YAML configuration parsing
2. **python-dotenv**: Environment variable management
3. **orjson**: Fast JSON parsing (for large responses)
4. **tqdm**: Progress bars for scraping
5. **tenacity**: Retry logic with backoff
6. **cachetools**: In-memory caching

### Development
1. **pytest**: Testing framework
2. **black**: Code formatting
3. **ruff**: Linting
4. **mypy**: Type checking

---

## Development Approach - Step by Step

### Phase 1: Foundation Setup
**Goal**: Set up project structure and configuration

**Tasks**:
1. Create directory structure as defined above
2. Set up `requirements.txt` with initial dependencies
3. Create `settings.yaml` with base configuration structure
4. Create `prompts.yaml` with initial prompt templates
5. Set up `.env.example` for API keys and secrets
6. Initialize Pydantic models for Candidate, Job, and State
7. Set up logging configuration

**Deliverable**: Runnable skeleton with no functionality

### Phase 2: Resume Parser & Profile Manager
**Goal**: Extract candidate information from resume

**Tasks**:
1. Implement `resume_parser.py`:
   - PDF/DOCX reading
   - Text extraction
   - LLM-based information extraction (use prompt from registry)
2. Implement `candidate.py` Pydantic models:
   - PersonalInfo, Skills, Experience, Education, Preferences
3. Implement `job_search_llm_provider.py`:
   - Extend BaseLLMProvider from existing codebase
   - Add retry logic and token management
4. Test with sample resumes (various formats)

**Deliverable**: Working resume parser that outputs structured candidate profile

### Phase 3: Interactive Clarification
**Goal**: Ask follow-up questions to complete profile

**Tasks**:
1. Implement clarification logic in LangGraph node
2. Create prompt template for question generation
3. Implement conversational state management
4. Build CLI interface for Q&A (simple input/output)
5. Test with incomplete profiles

**Deliverable**: Agent can ask and receive answers to fill gaps

### Phase 4: Job Board Clients (Single Source First)
**Goal**: Build one working job board client (start with Indeed or Naukri)

**Tasks**:
1. Choose simplest job board (likely Naukri or Indeed)
2. Implement `base_client.py`:
   - Extend API client pattern from `browse_api_client.py`
   - Retry logic, connection pooling, auth
3. Implement specific client (e.g., `naukri_client.py`):
   - Search endpoint integration
   - Response parsing
   - Rate limiting
4. Implement `job.py` Pydantic models:
   - JobListing (title, company, source, salary, location, etc.)
5. Implement `job_parser.py`:
   - Parse HTML/JSON from job board into JobListing model
6. Test with real searches

**Deliverable**: Working job search from one job board

### Phase 5: Multi-Source Search
**Goal**: Add multiple job boards and parallel searching

**Tasks**:
1. Implement additional clients (LinkedIn, Indeed, etc.)
2. Build `parallel_job_scraper.py`:
   - Async parallel execution across sources
   - Use pattern from `scrape_images_parallel.py`
   - Connection pooling, rate limiting
3. Implement caching to avoid re-scraping
4. Add web search fallback (Tavily/SerpAPI)
5. Test parallel execution and error handling

**Deliverable**: Parallel search across 3+ job boards

### Phase 6: Aggregation & Deduplication
**Goal**: Combine and clean results

**Tasks**:
1. Implement `aggregator.py`:
   - Combine results from all sources
   - Fuzzy matching for deduplication (job title + company)
   - LLM-based duplicate detection for edge cases
2. Normalize data across sources (salary formats, location formats)
3. Test with overlapping results

**Deliverable**: Clean, deduplicated job list

### Phase 7: Relevance Ranking
**Goal**: Score and sort jobs by match to candidate

**Tasks**:
1. Implement `ranker.py`:
   - LLM-based scoring (skills match, experience match, etc.)
   - Weighted scoring system
   - Sort by relevance score
2. Create ranking prompt template
3. Test with various candidate profiles

**Deliverable**: Ranked job list by relevance

### Phase 8: LangGraph Integration
**Goal**: Wire all components into LangGraph state machine

**Tasks**:
1. Implement `state.py`:
   - JobSearchState Pydantic model
   - State transitions
2. Implement `nodes.py`:
   - Input processing node
   - Clarification node
   - Search planning node
   - Multi-source search node
   - Aggregation node
   - Ranking node
   - Output formatting node
3. Implement `graph.py`:
   - Define edges and conditional routing
   - Compile graph
4. Test full workflow end-to-end

**Deliverable**: Complete agent workflow from resume to ranked jobs

### Phase 9: Output Formatting & Export
**Goal**: Present results in multiple formats

**Tasks**:
1. Implement `formatter.py`:
   - JSON output (for API)
   - Markdown table (for CLI)
   - CSV export (for spreadsheet)
   - HTML report (optional)
2. Add output format selection to config
3. Test various output formats

**Deliverable**: Multi-format job search results

### Phase 10: Tracking & Monitoring
**Goal**: Track search history and success rates

**Tasks**:
1. Implement `search_tracker.py`:
   - Log each search (timestamp, sources used, results count)
   - Track success rates per job board
   - Persist to YAML/JSON
2. Add monitoring dashboard (optional, simple CLI stats)
3. Implement auto-fix for failing sources (skip and retry later)

**Deliverable**: Search tracking and monitoring system

### Phase 11: Testing & Refinement
**Goal**: Comprehensive testing and bug fixes

**Tasks**:
1. Write unit tests for each component
2. Write integration tests for full workflow
3. Test with various resume formats and profiles
4. Test error handling (failed scrapes, API timeouts, etc.)
5. Performance optimization (caching, parallel efficiency)
6. Documentation (README, inline comments)

**Deliverable**: Production-ready agent with tests

---

## Simple MVP Scope (First Release)

To keep the initial version simple, we'll focus on:

### Included in MVP:
1. ✅ Resume parsing (PDF/text only, no images)
2. ✅ Basic clarification (3-5 key questions max)
3. ✅ 2 job boards (Naukri + Indeed or LinkedIn)
4. ✅ Simple deduplication (exact title+company match)
5. ✅ Basic relevance scoring (skills match only)
6. ✅ JSON + Markdown output
7. ✅ CLI interface (no web UI)
8. ✅ File-based caching (no database)

### Deferred to Future Versions:
1. ❌ Advanced deduplication (ML-based similarity)
2. ❌ Real-time job alerts
3. ❌ Email notifications
4. ❌ Application tracking
5. ❌ Salary negotiation insights
6. ❌ Company reviews integration
7. ❌ Interview preparation suggestions
8. ❌ Web UI/dashboard
9. ❌ Multi-candidate support
10. ❌ Historical trend analysis

---

## Key Design Decisions

### 1. Why LangGraph?
- **State Management**: Built-in state persistence and transitions
- **Conditional Routing**: Easy to implement clarification loops
- **Parallel Execution**: Native support for parallel tool calls (multi-source search)
- **Debugging**: Visual graph representation and step-by-step execution
- **Extensibility**: Easy to add new nodes/edges as features grow

### 2. Why Not Pure LangChain?
- LangChain is more suited for simple chains and RAG
- LangGraph provides better control for multi-step agentic workflows
- Existing codebase uses minimal LangChain, so we're consistent

### 3. Web Scraping vs. APIs?
- **APIs Preferred**: More reliable, structured data, rate limits clear
- **Scraping Fallback**: Many job boards don't have public APIs (LinkedIn, Naukri)
- **Hybrid Approach**: Use API where available, scrape where necessary
- **Robots.txt Compliance**: Respect robots.txt and rate limits

### 4. LLM Provider Choice?
- **Primary**: Claude (Sonnet 4.5) for balance of cost and quality
- **Fallback**: GPT-4o for specific tasks if needed
- **Configurable**: User can choose provider via settings

### 5. Caching Strategy?
- **Job Listings**: Cache for 24 hours (jobs change daily)
- **Resume Parsing**: Cache indefinitely (resume doesn't change often)
- **LLM Responses**: Cache for session only (preferences may change)

### 6. Error Handling?
- **Graceful Degradation**: If one job board fails, continue with others
- **Retry Logic**: Exponential backoff for transient failures
- **User Notification**: Inform user which sources failed and why
- **Skip & Continue**: Don't block entire workflow on one failure

---

## Success Metrics (for MVP)

1. **Resume Parsing Accuracy**: 90%+ successful extraction of key fields
2. **Job Board Coverage**: At least 2 working sources with 50+ results total
3. **Deduplication Rate**: <5% duplicate jobs in final output
4. **Relevance Scoring**: Top 10 results have 70%+ skills match
5. **End-to-End Time**: <2 minutes from resume upload to ranked results
6. **Error Rate**: <10% failure rate across all job board requests
7. **User Satisfaction**: Clear output, no confusing errors, useful results

---

## Next Steps

1. **Get API Keys**: LinkedIn, Indeed, Tavily/SerpAPI, LLM provider (Claude/OpenAI)
2. **Set Up Dev Environment**: Python 3.10+, virtual env, install dependencies
3. **Start with Phase 1**: Create directory structure and configuration
4. **Implement Phase 2**: Resume parser (first working component)
5. **Iterate**: Build one phase at a time, test incrementally
6. **Feedback Loop**: Test with real resumes and job searches, refine based on results

---

## Timeline Estimate (Conservative)

- **Phase 1**: 1-2 hours (setup)
- **Phase 2**: 4-6 hours (resume parsing)
- **Phase 3**: 2-3 hours (clarification)
- **Phase 4**: 6-8 hours (first job board client)
- **Phase 5**: 8-10 hours (multi-source search)
- **Phase 6**: 3-4 hours (aggregation)
- **Phase 7**: 3-4 hours (ranking)
- **Phase 8**: 4-6 hours (LangGraph integration)
- **Phase 9**: 2-3 hours (output formatting)
- **Phase 10**: 2-3 hours (tracking)
- **Phase 11**: 4-6 hours (testing)

**Total**: ~40-55 hours for MVP

---

## Questions to Answer Before Starting

1. **LLM Provider**: Do you have API keys for Claude/OpenAI? Which do you prefer?
2. **Job Boards**: Which job boards are most important? (LinkedIn, Naukri, Indeed, others?)
3. **Geographic Focus**: India-focused (Naukri) or global (LinkedIn, Indeed)?
4. **Deployment**: CLI tool for personal use or API for integration?
5. **Budget**: Any concerns about LLM API costs or rate limits?
6. **Resume Format**: Primarily PDF or do we need to support DOCX/images too?

---

## Summary

This plan provides a **simple, extensible foundation** for a job search agent that:
- Leverages existing codebase patterns (LLM providers, API clients, scraping, config management)
- Uses LangGraph for robust state management and workflow orchestration
- Starts with an MVP (2 job boards, basic ranking) and grows incrementally
- Follows production-ready patterns (retry logic, caching, monitoring, testing)
- Can be extended with advanced features (ML-based matching, alerts, web UI) later

The key is to **start simple** (MVP in ~40-55 hours) and **iterate based on real usage**.
