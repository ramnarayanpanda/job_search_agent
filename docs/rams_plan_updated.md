# Job Search Assistant - Complete Implementation Plan (Updated)

## Overview

Build a multi-agent assistant focused on:

- **Job search** - Find relevant job opportunities based on candidate profile
- **Resume building** - Create and improve resumes
- **Interview preparation** - Practice and preparation assistance
- **Technical questions** - Help with coding, languages, and frameworks

The system uses the **LangGraph orchestrator-worker pattern** where the main orchestrator routes questions to specialized worker agents.

**Current Build Scope**: 
- Build the **orchestrator agent fully**
- Create **skeleton worker agents** (job finder, resume builder, interview helper)
- Implement **configuration, LLM, and database layers**
- Add detailed logic to worker agents in later phases

---

## 1. Configuration Layer

Create a hierarchical configuration system supporting multiple levels of settings.

### 1.1 Project-level config

**File**: `config/settings.yaml`

Store values such as:
- Paths to vector database (ChromaDB directory)
- SQLite database path
- Storage location for user uploads and artifacts
- LLM provider selection (OpenAI or Chomsky)
- Global application settings

**Example**:
```yaml
project:
  sqlite_path: data/sqlite/job_assistant.db
  vector_db:
    provider: chromadb
    persist_directory: data/vector_db/chromadb
  storage:
    user_uploads: data/user_uploads
    artifacts: data/artifacts

llm:
  provider: openai  # or chomsky
  fallback_provider: chomsky
```

### 1.2 Agent-level config

Store settings that differ by agent:
- LLM model to use for each agent
- Temperature, max tokens
- Tool availability per agent
- Conversation summary threshold (token limit before summarization)

**Example**:
```yaml
agents:
  orchestrator:
    model: gpt-4o
    temperature: 0.3
    max_tokens: 2000
    summary_threshold: 5000
    
  job_finder:
    model: gpt-4o
    temperature: 0.2
    max_tokens: 3000
    summary_threshold: 5000
    tools:
      - linkedin_scraper
      - naukri_scraper
      - indeed_api
    max_results_per_source: 50
    cache_ttl_hours: 24
    
  resume_builder:
    model: gpt-4o
    temperature: 0.7
    max_tokens: 4000
    summary_threshold: 5000
    
  interview_helper:
    model: gpt-4o-mini
    temperature: 0.5
    max_tokens: 2000
    summary_threshold: 5000
```

### 1.3 Other config sections

**Conversation history config**:
```yaml
conversation_history:
  chunk_size_tokens: 500  # Chunk size for vector DB storage
  summary_threshold_tokens: 5000  # When to trigger summarization
  summary_target_tokens: 300  # Target size for summary
  storage_backend: chromadb
```

**Retrieval config**:
```yaml
retrieval:
  vector_db_top_k: 5  # Number of chunks to retrieve
  use_metadata_filter: true
  embedding_model: text-embedding-3-small
```

---

## 2. LLM Call Setup

Set up LLM calling through either OpenAI or Chomsky, configurable via settings.

### 2.1 LLM Provider Abstraction

Create an abstraction layer so the rest of the app doesn't care which LLM backend is being used.

**Files**:
- `src/llm/base_llm_provider.py` - Abstract base class
- `src/llm/openai_provider.py` - OpenAI integration via LangChain
- `src/llm/chomsky_provider.py` - Chomsky integration (will be provided later)
- `src/llm/llm_factory.py` - Factory to choose provider based on config

### 2.2 Environment Variables

**File**: `.env`

Store API keys and secrets:
```
OPENAI_API_KEY=sk-...
CHOMSKY_API_URL=...
CHOMSKY_API_KEY=...
# Add other keys as needed
```

---

## 3. Database Architecture

### 3.1 SQLite Database (Metadata Only)

**Purpose**: Store user authentication and session metadata

**Tables**:

**Table 1: users**
```sql
CREATE TABLE users (
    userid TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**Table 2: sessions**
```sql
CREATE TABLE sessions (
    sessionid TEXT PRIMARY KEY,
    userid TEXT NOT NULL,
    agentname TEXT NOT NULL,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ended_at TIMESTAMP,
    total_summaries INTEGER DEFAULT 0,
    FOREIGN KEY (userid) REFERENCES users(userid)
);
```

**Why so simple?**
- Users table = authentication only
- Sessions table = track user sessions and summary counts
- **All conversation messages stored in Vector DB** (no duplication)

### 3.2 ChromaDB (Vector Database - Primary Storage)

**Purpose**: Store conversation chunks, user documents, and LLM artifacts with embeddings

**Collection 1: `conversation_chunks`**

Stores conversation messages chunked into 500-600 token pieces for optimal retrieval.

**Document structure**:
```python
{
    "id": "u123_s1_summary1_chunk1",
    "document": '[{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]',
    "metadata": {
        "userid": "u123",
        "sessionid": "s1",
        "summaryid": "summary1",
        "chunk_number": 1,
        "chunk_total": 10,
        "agentname": "job_finder",
        "created_at": "2024-05-24T10:30:00",
        "summary_heading": "Python jobs - salary discussion",
        "message_range": "1-10",
        "token_count": 500
    },
    "embedding": [0.1, 0.2, ...]  # Auto-generated by ChromaDB
}
```

**Collection 2: `documents`**

Stores user-uploaded documents (resumes, cover letters) and LLM-generated artifacts, chunked if large.

**Document structure**:
```python
{
    "id": "u123_s1_doc_user_shared_chunk1",
    "document": "John Doe\nSenior Python Engineer\n...",
    "metadata": {
        "userid": "u123",
        "sessionid": "s1",
        "doctype": "user_shared",  # or "llm_generated"
        "doc_summary": "Senior Python engineer resume",
        "created_at": "2024-05-24T10:00:00",
        "file_path": "data/user_uploads/u123/docs/resume_v1.pdf",
        "chunk_number": 1,
        "chunk_total": 3
    },
    "embedding": [0.3, 0.4, ...]
}
```

### 3.3 Why Vector DB for Messages?

**Advantages**:
1. **Semantic search** - "What salary did I mention?" retrieves relevant chunks
2. **No duplication** - Single source of truth
3. **RAG-native** - Designed for this use case
4. **Automatic embeddings** - ChromaDB generates them
5. **Metadata filtering** - Filter by user, session, agent, date

**How chunking works**:
- Every 5000 tokens → Split into chunks of 500-600 tokens each
- Each chunk stored separately with same `summaryid`
- Retrieval returns most relevant chunks, not entire 5000-token blob
- No information loss - all raw messages preserved

### 3.4 Save Strategy

```
1. User sends message → Append to state.messages (in-memory)

2. Track token count in state.current_token_count

3. When current_token_count > 5000:
   a. Split state.messages into chunks (500-600 tokens each)
   b. Store all chunks in ChromaDB conversation_chunks (8-10 documents)
   c. Update SQLite sessions.total_summaries += 1
   d. Generate 300-token summary for STATE context (LLM receives this)
   e. Trim state: Keep (summary + last 10 messages)
   f. Reset state.current_token_count

4. On session end:
   - Store remaining messages as chunks (even if < 5000 tokens)
   - Update sessions.ended_at in SQLite
```

---

## 4. Resume Parsing

For now, support only:
- **PDF files** - Use PyPDF2 or pdfplumber
- **Word files** - Use python-docx

**Approach**:
1. Extract raw text from file
2. Use LLM (via configured provider) with structured prompt to extract:
   - Name, email, phone
   - Skills (list)
   - Experience (list of jobs with title, company, duration)
   - Education (list of degrees)
3. Store extracted data in Pydantic model
4. Store raw document in ChromaDB documents collection (chunked)

**File**: `src/parsing/resume_parser.py`

---

## 5. Graph, Node, and State Setup

Build the orchestration flow using the **LangGraph orchestrator-worker pattern**.

### 5.1 Orchestrator Agent

**Files**:
- `src/orchestrator_agent/state.py` - State schema
- `src/orchestrator_agent/nodes.py` - Node implementations
- `src/orchestrator_agent/graph.py` - Graph definition

**State Schema**:
```python
class OrchestratorState(TypedDict):
    userid: str
    sessionid: str
    conversation_id: str
    messages: List[Dict]  # Current chat history
    current_token_count: int
    current_question: str
    question_type: str  # "job_search", "resume_builder", etc.
    agent_response: str
    is_logged_in: bool
    error: Optional[str]
```

**Nodes**:
1. **Login Node** - Authenticate user, load context
2. **Question Router Node** - Classify question type using LLM
3. **Agent Router** - Route to appropriate worker agent
4. **Job Finder Node** - Skeleton (returns dummy response for now)
5. **Resume Builder Node** - Skeleton (returns dummy response)
6. **Interview Helper Node** - Skeleton (returns dummy response)

**Graph Flow**:
```
START → Login → Question Router → [Conditional Routing]
                                        ├→ Job Finder → END
                                        ├→ Resume Builder → END
                                        ├→ Interview Helper → END
                                        └→ Out of Scope Response → END
```

### 5.2 Login Node Details

**Purpose**: Authenticate existing users and load user context

**Input**: Email and password from state

**Process**:
1. Query SQLite users table
2. Verify password hash
3. If valid:
   - Set `state.is_logged_in = True`
   - Load user's `userid`
   - Load recent conversation summaries from ChromaDB
   - Initialize session in SQLite
4. If invalid:
   - Set `state.error = "Invalid credentials"`

**Output**: Updated state with user context

**Response**: "Welcome [email], how can I help you?"

### 5.3 Question Router Node Details

**Purpose**: Classify incoming question into supported categories

**Categories**:
- `job_search` - Route to job finder agent
- `resume_builder` - Route to resume builder agent
- `interview_prep` - Route to interview helper agent
- `technical_help` - Route to interview helper agent (handles coding questions)
- `out_of_scope` - Respond with scope limitation

**LLM Prompt** (from `config/prompts.yaml`):
```yaml
question_router:
  template: |
    Classify the following user question into one of these categories:
    - job_search: Questions about finding jobs, job opportunities, job boards
    - resume_builder: Questions about creating, updating, or improving resumes
    - interview_prep: Questions about interview preparation, practice, tips
    - technical_help: Questions about coding, programming languages, frameworks
    - out_of_scope: Anything else
    
    User question: {question}
    
    Respond with ONLY the category name.
  model: gpt-4o
  temperature: 0.1
```

**Out of Scope Response**:
> "I can only help with job search, resume building, interview preparation, and related technical questions. Could you rephrase your question to match one of these topics?"

### 5.4 Worker Agents (Skeleton for Now)

Each worker agent has its own:
- State definition (`state.py`)
- Node implementations (`nodes.py`)
- Graph definition (`graph.py`)

**For Phase 3, these return dummy responses**:
```python
def job_finder_node(state: JobFinderState) -> JobFinderState:
    return {
        **state,
        "response": "Job finder agent - Coming soon! I'll help you find jobs based on your profile."
    }
```

Later phases will add full implementations.

---

## 6. Conversation History and Summarization

Track state and conversation history for each agent separately.

### 6.1 Token Threshold Handling

When conversation history reaches **5000 tokens** (configurable per agent):

1. **Trigger summarization node**
   - Input: Previous summary (if exists) + current messages
   - Output: 300-token summary capturing key facts

2. **Chunk messages for storage**
   - Split 5000 tokens into 8-10 chunks of 500-600 tokens each
   - Store each chunk in ChromaDB `conversation_chunks`

3. **Update state**
   - Replace full message history with: (summary + last 10 messages)
   - Reset token count
   - Continue conversation with reduced context

### 6.2 Token Counting

Use simple approximation:
```python
def estimate_tokens(text: str) -> int:
    # Rough estimate: word count * 1.3
    word_count = len(text.split())
    return int(word_count * 1.3)
```

For more accuracy, use `tiktoken` library (OpenAI's tokenizer).

### 6.3 Summarization Prompt

```yaml
conversation_summary:
  template: |
    Summarize the following conversation, focusing on key facts, decisions, and user preferences.
    Keep the summary under 300 tokens.
    
    Previous summary (if any): {previous_summary}
    
    Recent messages:
    {messages}
    
    Summary:
  model: gpt-4o
  temperature: 0.3
  max_tokens: 400
```

### 6.4 Retrieval for Context

When user asks question that needs historical context:

1. **Semantic search** ChromaDB `conversation_chunks`:
   ```python
   results = conversation_collection.query(
       query_texts=[user_question],
       where={"userid": userid, "agentname": current_agent},
       n_results=5
   )
   ```

2. **Parse retrieved chunks** - Extract raw messages from JSON

3. **Add to LLM context** - Prepend to current conversation

---

## 7. Vector Database Design

### 7.1 ChromaDB Setup

**Provider**: ChromaDB (local, persistent)

**Location**: `data/vector_db/chromadb/`

**Collections**: 2 collections (conversation_chunks, documents)

### 7.2 Conversation Chunks Collection

**Purpose**: Store conversation messages in retrievable chunks

**Chunk size**: 500-600 tokens per chunk

**Metadata schema**:
```python
{
    "userid": str,           # Filter by user
    "sessionid": str,        # Filter by session
    "summaryid": str,        # Group chunks from same 5000-token cycle
    "chunk_number": int,     # 1, 2, 3...
    "chunk_total": int,      # Total chunks in this summary
    "agentname": str,        # Which agent created these messages
    "created_at": str,       # ISO timestamp
    "summary_heading": str,  # 20-token summary for scanning
    "message_range": str,    # "1-10", "11-20"
    "token_count": int       # Actual tokens in this chunk
}
```

### 7.3 Documents Collection

**Purpose**: Store user documents and LLM artifacts

**Chunk size**: 500-800 tokens (larger documents split into chunks)

**Metadata schema**:
```python
{
    "userid": str,
    "sessionid": str,
    "doctype": str,          # "user_shared" or "llm_generated"
    "doc_summary": str,      # Brief summary of document
    "created_at": str,
    "file_path": str,        # Path to original file
    "chunk_number": int,
    "chunk_total": int
}
```

### 7.4 Retrieval Flow

**Recommended retrieval approach**:

1. **Filter by metadata first**:
   ```python
   where={"userid": "u123", "agentname": "job_finder"}
   ```

2. **Run vector similarity search** on filtered set:
   ```python
   results = collection.query(
       query_texts=["What jobs did we discuss?"],
       where={"userid": "u123"},
       n_results=5
   )
   ```

3. **Send retrieved context to LLM** for fact extraction or response generation

### 7.5 User-based Storage

**All vector database storage is user-specific**, not global.

- Each user has isolated data via `userid` metadata filter
- Login identifies the user
- All retrieval and storage scoped to current user

---

## 8. Job Finder Agent - Detailed Workflow (Future Phase)

While the orchestrator is built in Phase 3, the job finder agent will remain a skeleton. Here's the planned internal workflow for future implementation:

### 8.1 Internal State Machine

```
START
  ↓
Resume Analysis → Extract skills, experience, preferences
  ↓
Clarification → Ask missing info (salary, location, job type)
  ↓
Search Planning → Generate search queries for each job board
  ↓
Multi-Source Search → Parallel scraping/API calls
  ↓
Aggregation → Combine results, remove duplicates
  ↓
Ranking → Score jobs by relevance
  ↓
Output → Format results
  ↓
END
```

### 8.2 Job Finder Tools (Future)

- **LinkedIn Scraper**: Playwright-based, respect rate limits
- **Naukri Scraper**: BeautifulSoup + requests
- **Indeed API**: Official API with fallback to scraping
- **Web Search Fallback**: Tavily/SerpAPI for broader search

### 8.3 Job Matching Algorithm (Future)

Weighted scoring system:
- **Skills match**: 40% weight (keyword + semantic similarity)
- **Experience level match**: 30% weight
- **Location match**: 15% weight
- **Salary match**: 15% weight
- **Final score**: 0-100, sort descending

### 8.4 Output Format (Future)

```python
{
    "jobs": [
        {
            "company": "Google",
            "title": "Senior Python Engineer",
            "source": "LinkedIn",
            "salary": "$150k-$200k",
            "location": "Remote",
            "match_score": 92,
            "apply_link": "https://...",
            "posted_date": "2024-05-20",
            "requirements": "5+ years Python, Django, AWS..."
        },
        # ...
    ]
}
```

---

## 9. Error Handling Strategy

### 9.1 Job Board Failures (Future)

- If scraper fails, continue with other sources
- Log failure, notify user which sources succeeded
- Retry transient failures (3x with exponential backoff)

### 9.2 LLM Provider Failures

- Fallback to secondary provider (OpenAI → Chomsky or vice versa)
- Cache successful responses to reduce repeat calls
- Log errors for debugging

### 9.3 Invalid Input Handling

- **Resume parsing failures**: Ask user to re-upload or enter manually
- **Out-of-scope questions**: Politely redirect to supported topics
- **Login failures**: Clear error messages, suggest password reset

---

## 10. Prompt Registry & Templates

**File**: `config/prompts.yaml`

Store all LLM prompts in YAML format with:
- Template variables for dynamic substitution
- Model-specific parameters (model, temperature, max_tokens)
- Version tracking for prompt evolution

**Example prompts**:
- `question_router` - Classify user questions
- `conversation_summary` - Summarize chat history
- `resume_parser` - Extract structured data from resume
- `job_relevance_scorer` - Score job match (future)
- `clarification_generator` - Generate follow-up questions (future)

---

## 11. Testing & Verification

### 11.1 Unit Tests

Test each component in isolation:
- **LLM providers**: Mock responses for deterministic testing
- **Database utils**: Create/read/update/delete operations
- **Agent nodes**: Test state transitions
- **Prompt templates**: Validate variable substitution

**Test files**:
- `tests/test_llm/test_openai_provider.py`
- `tests/test_llm/test_chomsky_provider.py`
- `tests/test_utils/test_sqlite_db_utils.py`
- `tests/test_utils/test_vector_db_utils.py`
- `tests/test_orchestrator/test_login_node.py`
- `tests/test_orchestrator/test_question_router.py`

### 11.2 Integration Tests

Test full workflows:
- **Login → route → execute → return**
- **Summarization flow**: Accumulate 5000 tokens → chunk → store → retrieve
- **Document upload**: Upload → parse → store → retrieve

**Test files**:
- `tests/test_orchestrator/test_graph_flow.py`
- `tests/integration/test_full_workflow.py`

### 11.3 End-to-End Tests

Test with real services (in staging mode):
- Real LLM calls with test accounts
- Real ChromaDB operations
- Verify user data isolation

---

## 12. Project Structure

```
other_repos/job_search_agent/
│
├── config/
│   ├── settings.yaml           # Main configuration
│   ├── prompts.yaml            # Prompt templates
│   ├── logging.yaml            # Logging configuration
│   └── .env.example            # Environment variable template
│
├── data/
│   ├── sqlite/
│   │   └── job_assistant.db    # SQLite database
│   ├── user_uploads/
│   │   └── {userid}/
│   │       └── docs/           # User uploaded documents
│   ├── artifacts/
│   │   └── {userid}/           # LLM-generated artifacts
│   └── vector_db/
│       └── chromadb/           # ChromaDB persistent storage
│
├── src/
│   ├── llm/
│   │   ├── base_llm_provider.py      # Abstract base class
│   │   ├── openai_provider.py        # OpenAI integration
│   │   ├── chomsky_provider.py       # Chomsky integration
│   │   └── llm_factory.py            # Provider factory
│   │
│   ├── utils/
│   │   ├── config_loader.py          # Load configuration
│   │   ├── sqlite_db_utils.py        # SQLite CRUD operations
│   │   ├── vector_db_utils.py        # ChromaDB operations
│   │   ├── token_counter.py          # Token counting utilities
│   │   └── chunk_utils.py            # Message chunking utilities
│   │
│   ├── parsing/
│   │   ├── resume_parser.py          # Extract info from resumes
│   │   └── document_parser.py        # General document parsing
│   │
│   ├── orchestrator_agent/
│   │   ├── state.py                  # Orchestrator state schema
│   │   ├── nodes.py                  # Node implementations
│   │   └── graph.py                  # Graph definition
│   │
│   ├── job_finder_agent/
│   │   ├── state.py                  # Job finder state (skeleton)
│   │   ├── nodes.py                  # Nodes (skeleton)
│   │   └── graph.py                  # Graph (skeleton)
│   │
│   ├── resume_builder_agent/
│   │   ├── state.py                  # Resume builder state (skeleton)
│   │   ├── nodes.py                  # Nodes (skeleton)
│   │   └── graph.py                  # Graph (skeleton)
│   │
│   ├── interview_helper_agent/
│   │   ├── state.py                  # Interview helper state (skeleton)
│   │   ├── nodes.py                  # Nodes (skeleton)
│   │   └── graph.py                  # Graph (skeleton)
│   │
│   ├── web_scraping/              # Future implementation
│   │   ├── linkedin_scraper.py
│   │   ├── naukri_scraper.py
│   │   └── indeed_scraper.py
│   │
│   └── main.py                    # Main entry point
│
├── tests/
│   ├── test_llm/
│   │   ├── test_openai_provider.py
│   │   └── test_chomsky_provider.py
│   ├── test_utils/
│   │   ├── test_sqlite_db_utils.py
│   │   ├── test_vector_db_utils.py
│   │   └── test_chunk_utils.py
│   ├── test_orchestrator/
│   │   ├── test_login_node.py
│   │   ├── test_question_router.py
│   │   └── test_graph_flow.py
│   ├── test_job_finder/          # Empty for now
│   ├── test_resume_builder/      # Empty for now
│   ├── test_interview_helper/    # Empty for now
│   └── integration/
│       └── test_full_workflow.py
│
├── docs/
│   ├── rams_plan.md              # Original plan
│   ├── rams_plan_updated.md      # This file
│   ├── phase_1_llm_setup.md      # Phase 1 detailed guide
│   ├── phase_2_database_setup.md # Phase 2 detailed guide
│   ├── phase_3_orchestrator_agent.md  # Phase 3 detailed guide
│   ├── skeleton_agents_blueprint.md   # Worker agent blueprints
│   └── project_structure.md      # File structure reference
│
├── requirements.txt              # Python dependencies
├── README.md                     # Project documentation
└── .env                          # Environment variables (not in git)
```

---

## 13. Implementation Phases

### **Phase 1: LLM Setup** (Days 1-2)

**Goal**: Working LLM calls via OpenAI and Chomsky

**Deliverables**:
- Environment setup (.env, config/settings.yaml)
- LLM provider abstraction (base, OpenAI, Chomsky, factory)
- Tests for both providers

**See**: `docs/phase_1_llm_setup.md`

---

### **Phase 2: Database Setup** (Days 3-4)

**Goal**: Working SQLite and ChromaDB with CRUD operations

**Deliverables**:
- SQLite database (users, sessions tables)
- ChromaDB setup (2 collections)
- Database utilities (create user, store chunks, retrieve)
- Storage folder structure
- Tests for all database operations

**See**: `docs/phase_2_database_setup.md`

---

### **Phase 3: Orchestrator Agent** (Days 5-7)

**Goal**: Working orchestrator that routes to skeleton worker agents

**Deliverables**:
- Orchestrator state, nodes, graph
- Login node (authentication)
- Question router node (classification)
- Skeleton worker agents (dummy responses)
- Main entry point
- Tests for orchestrator flow

**See**: `docs/phase_3_orchestrator_agent.md`

---

### **Future Phases** (Not in Current Scope)

- **Phase 4**: Resume parsing and profile management
- **Phase 5**: Job finder agent implementation
- **Phase 6**: Web scraping (LinkedIn, Naukri, Indeed)
- **Phase 7**: Resume builder agent implementation
- **Phase 8**: Interview helper agent implementation
- **Phase 9**: Advanced features (ranking, deduplication, caching)

---

## 14. Technology Stack

### Core Libraries
- **LangGraph** (0.2.x) - Agent orchestration and state management
- **LangChain Core** (0.3.x) - LLM abstractions and message formatting
- **Pydantic** (2.x) - Data validation and settings management
- **ChromaDB** (0.4.x) - Vector database for embeddings

### LLM Providers
- **openai** - OpenAI API (GPT-4, GPT-3.5)
- **Chomsky integration** - Custom provider (code to be provided)

### Database
- **SQLite** (built-in) - User and session metadata
- **ChromaDB** - Conversation and document storage with embeddings

### Document Parsing
- **PyPDF2** or **pdfplumber** - PDF parsing
- **python-docx** - Word document parsing

### Utilities
- **pyyaml** - YAML configuration parsing
- **python-dotenv** - Environment variable management
- **tiktoken** - Token counting (OpenAI tokenizer)
- **bcrypt** - Password hashing

### Development
- **pytest** - Testing framework
- **black** - Code formatting
- **ruff** - Linting

---

## 15. Key Design Decisions

### Why ChromaDB for Messages?
- Semantic search built-in
- No duplication (single source of truth)
- RAG-native design
- Local deployment (no API keys)
- Can migrate to Pinecone later if needed

### Why Chunking at 500-600 Tokens?
- Optimal for retrieval quality
- Within all embedding model limits
- Prevents information averaging across disparate topics
- Better than storing 5000-token blobs

### Why Not Store Messages in SQLite?
- Avoids duplication
- Vector search is the primary use case
- SQLite would just be a redundant backup
- Simpler architecture

### Why Summarization at 5000 Tokens?
- Keeps LLM context manageable
- Prevents token limit errors
- Improves response quality (less noise)
- Summary stored in STATE, raw messages in ChromaDB

---

## 16. Success Metrics (MVP)

1. **Authentication**: Users can login successfully (100% success rate)
2. **Question Routing**: 90%+ accurate classification
3. **Chunking & Storage**: Messages properly chunked and retrieved
4. **Summarization**: Summaries capture key facts (manual review)
5. **End-to-End Time**: <2 seconds from question → routed response
6. **Error Rate**: <5% failure rate across all operations

---

## 17. Next Steps

1. **Review this plan** - Confirm alignment with vision
2. **Phase 1 implementation** - LLM setup
3. **Phase 2 implementation** - Database setup
4. **Phase 3 implementation** - Orchestrator agent
5. **Iterate** - Test with real scenarios, refine based on feedback

---

*This plan provides a complete roadmap for building a production-ready job search assistant with proper architecture, clear phases, and extensibility for future features.*
