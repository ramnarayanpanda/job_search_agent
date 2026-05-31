# Orchestrator Agent - Implementation Documentation

**Agent Type**: Main Coordinator  
**Integration Pattern**: Orchestrator-Worker with Send API  
**Purpose**: Entry point for application - handles authentication, loads conversation history, and routes user requests to specialized worker agents

---

## Architecture Overview

### Agent Role
- **Main Coordinator**: Entry point and session manager for the entire application
- **Stateful**: Maintains `chat_history` and `chat_history_summarized` across the session
- **Router**: Classifies user messages and routes to appropriate worker agents (Interview Prep, Resume Builder, Job Search)

### Integration Pattern: Orchestrator-Worker with Send API
- Orchestrator owns the conversation state
- Workers receive state copies via Send API
- Workers execute in their own subgraphs and return updated state
- Orchestrator appends worker results to both `chat_history` and `chat_history_summarized`
- Loop continues: Input → Route → Worker → Append → Input (until exit)

---

## File Structure

```
src/agents/orchestrator/
├── state.py          # OrchestratorState TypedDict
├── chains.py         # Chain definitions + LLM helper
├── nodes.py          # Node implementations (login, router, exit)
└── graph.py          # LangGraph workflow
```

---

## State Definition

**File**: `state.py`

### `OrchestratorState` (TypedDict)
State container for orchestrator workflow.

**CORE Fields**:
- `chat_history: List[BaseMessage]` - Full conversation history (for token counting, summarization)
- `chat_history_summarized: List[BaseMessage]` - Summarized conversation context (passed to workers)
- `user_id: str` - User identifier from authentication
- `user_name: str` - User's name from login/signup
- `session_id: str` - Session identifier created at login

**SESSION Fields**:
- `is_new_user: bool` - Flag indicating first-time user (for greeting customization)

**ROUTING Fields**:
- `routing_decision: str` - Classification result: 'interview_prep', 'resume_builder', 'job_search', 'not_related', 'exit'
- `current_user_input: str` - Latest user message

**STATUS Fields** (from workers):
- `agent_status: str` - Worker status: 'active', 'completed', 'error'
- `next_action: str` - Next action: 'continue', 'return_to_orchestrator'

---

## Chains & Helpers

**File**: `chains.py`

### Pydantic Models

#### `RouterOutput`
Structured output model for routing classification.

**Fields**:
- `routing_decision: str` - One of: 'interview_prep', 'resume_builder', 'job_search', 'not_related'

### Functions

#### `get_llm_for_agent(agent_name: str)`
Get LLM instance (ChomskyChat or ChatOpenAI) based on config.

**Process**:
1. Load config via `get_config()`
2. Check provider: "chomsky" or "openai"
3. Extract agent-specific settings (model, temperature=0.3, max_tokens=2000)
4. Return appropriate LLM instance

#### `create_router_chain()`
Create router chain with structured output for message classification.

**Process**:
1. Load prompt from `config/prompts.yaml` → `orchestrator.router_prompt`
2. Create ChatPromptTemplate with system prompt + placeholder for `chat_history_summarized`
3. Get LLM via `get_llm_for_agent("orchestrator")`
4. Apply `.with_structured_output(RouterOutput)` for Pydantic validation
5. Create chain: `prompt | structured_llm`

**Returns**: Chain that outputs `RouterOutput` object

---

## Nodes

**File**: `nodes.py`

### Global Variables
- `router_chain` - Initialized once via `initialize_chains()`

### Functions

#### `initialize_chains()`
Initialize all chains once before graph creation.

**Process**:
1. Call `create_router_chain()`
2. Store in global `router_chain`

#### `node_login_and_setup(state: OrchestratorState)`
Handle authentication, session creation, history loading, and greeting.

**Process**:
1. **Authentication Loop** (max 3 attempts):
   - Ask: "Login or Signup? (L/S)"
   - **Signup (S)**:
     - Collect: name, email, password
     - Check if email exists via `db.email_exists(email)`
     - If exists → error, retry
     - Create user via `db.create_user_with_credentials(email, password, name)`
     - Set `state['user_id']`, `state['user_name']`, `state['is_new_user'] = True`
   - **Login (L)**:
     - Collect: email, password
     - Authenticate via `db.authenticate_user(email, password)`
     - If invalid → error, retry
     - Set `state['user_id']`, `state['user_name']`, `state['is_new_user'] = False`
   - If max attempts exceeded → exit application

2. **Session Creation**:
   - Create session via `db.create_session(user_id)`
   - Set `state['session_id']`

3. **Load Previous Conversation**:
   - Initialize `VectorDB()`
   - Retrieve via `vector_db.retrieve()` with filters:
     - `user_id`, `agent_name="orchestrator"`, `source_type="message"`
   - If results exist → load as `chat_history_summarized` (List[BaseMessage])
   - Else → empty list

4. **Greeting**:
   - If `is_new_user == True`:
     - "Welcome {name}, I am your interview and job search assistant. How are you doing today, please feel free to ask any questions related to this."
   - Else:
     - "Welcome back {name}! How can I help you today?"
   - Append greeting to both `chat_history_summarized` and `chat_history`

**Input**: Empty state  
**Output**: Updates `user_id`, `user_name`, `session_id`, `is_new_user`, `chat_history_summarized`, `chat_history`

#### `node_router(state: OrchestratorState)`
Get user input, classify, and route to worker using Send API.

**Process**:
1. **Get User Input**:
   - `user_input = input("\nYou: ").strip()`
   - If empty → Send back to router (loop)

2. **Update State**:
   - Set `state['current_user_input']`
   - Append to `chat_history_summarized` and `chat_history` as HumanMessage

3. **Check Exit Keywords**:
   - Keywords: "exit", "quit", "bye", "done", "goodbye"
   - If detected → Send to `exit_node`

4. **Classify via Router Chain**:
   - Invoke `router_chain.invoke({'chat_history_summarized': state['chat_history_summarized']})`
   - Extract `routing_decision` from `RouterOutput`
   - Validate: must be in ['interview_prep', 'resume_builder', 'job_search', 'not_related']
   - If invalid or error → default to 'not_related'

5. **Handle Not Related**:
   - If `routing_decision == 'not_related'`:
     - Message: "I'm sorry, I can only help with interview preparation, resume building, and job search. Could you rephrase your question?"
     - Append to both histories
     - Print message
     - Send back to router (loop)

6. **Route to Worker**:
   - Send to appropriate worker node via Send API:
     - `Send("interview_prep_worker", state)`
     - `Send("resume_builder_worker", state)`
     - `Send("job_search_worker", state)`

**Input**: `state['chat_history_summarized']`  
**Output**: Returns `Send` command to appropriate worker or loops back

#### `node_exit(state: OrchestratorState)`
Call summarization agent, save session, and exit gracefully.

**Process**:
1. **Call Summarization Agent**:
   - Import and create `create_summarization_agent()`
   - Prepare input:
     - `chat_history`: Full conversation history
     - `chat_history_summarized`: Summarized context
     - `user_id`, `session_id`, `agent_name="orchestrator"`
     - `save_to_db=True` (persist to VectorDB)
   - Invoke summarizer
   - Summarizer saves to VectorDB automatically

2. **Update Session in SQLite**:
   - Call `db.update_session_activity()` with:
     - `session_id`
     - `message_count=len(chat_history)`
     - `total_tokens=count_message_tokens(chat_history)`

3. **Goodbye Message**:
   - Print: "Session saved. Goodbye! 👋"

**Input**: `state['chat_history']`, `state['chat_history_summarized']`, `state['user_id']`, `state['session_id']`  
**Output**: Saves to DB, ends workflow

---

## Graph Workflow

**File**: `graph.py`

### `create_orchestrator_agent()`
Create and compile the orchestrator agent workflow.

**Initialization**:
1. Call `initialize_chains()` to set up global chains
2. Create `StateGraph(OrchestratorState)`

**Workflow Structure**:
```
START
  ↓
login_and_setup (auth + load history + greet)
  ↓
router (get input + classify)
  ↓
  ├─→ interview_prep_worker (subgraph) ─→ router (loop)
  ├─→ resume_builder_worker (subgraph) ─→ router (loop)
  ├─→ job_search_worker (subgraph) ─→ router (loop)
  ├─→ [not_related handled internally in router] ─→ router (loop)
  └─→ exit_node ─→ END
```

**Nodes**:
- `login_and_setup` - Authentication and session setup
- `router` - Input collection and routing logic
- `interview_prep_worker` - Interview Prep Agent subgraph
- `resume_builder_worker` - Resume Builder Agent subgraph
- `job_search_worker` - Job Search Agent subgraph
- `exit_node` - Summarization and graceful shutdown

**Key Pattern - Send API**:
- Router returns `Send` commands instead of simple strings
- Send API automatically handles subgraph invocation
- Workers execute independently and return to router
- State flows: Orchestrator → Worker (copy) → Worker executes → Orchestrator (receives updated state)

**Edge Flow**:
- Entry: `START → login_and_setup`
- Static: `login_and_setup → router`
- Workers return: `{worker}_worker → router` (loop)
- Exit: `exit_node → END`

**Returns**: Compiled StateGraph

---

## Integration Pattern: How Workers Interact with Orchestrator

### Orchestrator → Worker Flow

**Orchestrator sends state** (via Send API):
```python
# In node_router()
if state['routing_decision'] == 'interview_prep':
    return [Send("interview_prep_worker", state)]
```

**Worker receives full state**:
- `chat_history` - Full conversation (for token management)
- `chat_history_summarized` - Context for understanding user intent
- `user_id`, `session_id` - For database operations
- `current_user_input` - Latest user message

**Worker executes**:
- Worker runs its complete subgraph (router → answer/search/build → check_tokens → exit)
- Worker appends its responses to `chat_history` and `chat_history_summarized`
- Worker may call its own infrastructure agents (Research, Summarization)

**Worker returns state**:
- Updated `chat_history` with full worker conversation
- Updated `chat_history_summarized` with worker responses
- `agent_status`: "completed" or "error"
- `next_action`: "return_to_orchestrator"

**Orchestrator receives and loops**:
- State automatically updated by Send API
- Workers have `add_edge("{worker}_worker", "router")` to return to router
- Router waits for next user input

### State Synchronization
- Workers append to BOTH `chat_history` and `chat_history_summarized`
- Orchestrator receives updated histories from workers
- All worker interactions preserved in orchestrator's state
- On exit, full conversation saved via summarization agent

---

## Key Design Patterns

### 1. **Send API for Worker Routing**
- Modern LangGraph pattern for orchestrator-worker communication
- Router returns `Send(node_name, state)` commands
- Automatic subgraph invocation and state passing
- No manual state copying or merging needed

### 2. **Dual History Tracking**
- `chat_history` - Full conversation for token counting and summarization
- `chat_history_summarized` - Compressed context for worker agents
- Workers append to BOTH to maintain consistency

### 3. **Authentication at Entry**
- Login/signup happens once at session start
- Email + password authentication via SQLiteDB
- Session created and tracked throughout
- Previous conversation loaded from VectorDB (if exists)

### 4. **Graceful Exit with Persistence**
- Exit keywords trigger summarization
- Conversation saved to VectorDB for next session
- Session metadata updated in SQLiteDB
- User can resume conversation in future sessions

### 5. **Not Related Handling**
- Handled directly in router (no separate node)
- Immediate feedback to user
- Loops back to router for clarification
- No worker agent invoked for out-of-scope questions

### 6. **Structured Routing Classification**
- Pydantic `RouterOutput` ensures valid categories
- LLM focuses on recent message + conversation context
- Low temperature (0.3) for consistent classification
- Fallback to 'not_related' on any error

---

## Configuration

### Settings (config/settings.yaml)
```yaml
agents:
  orchestrator:
    model: azure-chat-completions-gpt-5-2-2025-12-11-sandbox
    temperature: 0.3
    max_tokens: 2000
```

### Prompts (config/prompts.yaml)
```yaml
orchestrator:
  router_prompt: |
    You are an expert in classifying user questions to the below categories.
    Always focus on the recent message of the user and then the context 
    of the conversation.
    
    You strictly need to return either of these 4 values:
    - "interview_prep": Technical interview questions, coding practice, 
      research topics about interviews
    - "resume_builder": Resume creation, updates, formatting advice, 
      resume-related questions
    - "job_search": Finding jobs, job listings, career opportunities, 
      job search strategies
    - "not_related": Anything else unrelated to the above categories
    
    Conversation history: {chat_history_summarized}
```

### Database Schema (SQLiteDB)
```sql
CREATE TABLE users (
    user_id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    last_active TEXT NOT NULL
)

CREATE TABLE sessions (
    session_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    last_active TEXT NOT NULL,
    message_count INTEGER,
    total_tokens INTEGER
)
```

---

## Variable Naming Conventions

- `router_chain` - Global chain instance for classification
- `result_obj` - Pydantic RouterOutput from chain invocation
- `user_input` - Raw user input from terminal
- `classification` - Extracted routing decision string
- `greeting` - Welcome message for new/returning users
- `summarizer` - Summarization agent instance

---

## Error Handling

1. **Authentication Failure**:
   - Max 3 retry attempts
   - Clear error messages ("Email already registered", "Invalid credentials")
   - If max attempts exceeded → exit application cleanly

2. **Router Classification Failure**:
   - Fallback to 'not_related' category
   - User receives guidance message
   - Logs error for debugging

3. **VectorDB Load Failure**:
   - Falls back to empty `chat_history_summarized`
   - Session continues normally
   - Logs error but does not block

4. **Summarization Save Failure**:
   - Logs error but completes exit
   - Session metadata still updated in SQLiteDB
   - User sees "Session saved. Goodbye!" regardless

---

## Session Flow Example

**New User Flow**:
```
1. Login/Signup prompt → User selects "S"
2. Collect name, email, password
3. Create user in SQLiteDB
4. Create session
5. Load history (empty for new user)
6. Greet: "Welcome {name}, I am your interview and job search assistant..."
7. Router waits for input
8. User asks: "How to prepare for system design interview?"
9. Router classifies: "interview_prep"
10. Send to interview_prep_worker
11. Worker answers, returns state
12. Router waits for next input
... (conversation continues)
13. User types: "exit"
14. Router detects exit keyword
15. Call summarization agent → save to VectorDB
16. Update session in SQLiteDB
17. Print: "Session saved. Goodbye!"
```

**Returning User Flow**:
```
1. Login/Signup prompt → User selects "L"
2. Authenticate with email + password
3. Create new session
4. Load previous chat_history_summarized from VectorDB
5. Greet: "Welcome back {name}! How can I help you today?"
6. Router waits for input (with previous context loaded)
... (conversation continues with context awareness)
```

---

## Testing Approach

**Manual Testing** (Interactive):
1. Run `main.py` in terminal
2. Test signup flow with new email
3. Test login flow with existing credentials
4. Test routing to each worker (interview, resume, job search)
5. Test not_related handling
6. Test exit and persistence
7. Re-login and verify history loaded

**Integration Points to Verify**:
- SQLiteDB authentication methods work correctly
- VectorDB loads previous conversations
- Send API correctly routes to worker subgraphs
- Workers return updated state to orchestrator
- Summarization saves on exit
- Session metadata updated correctly

---

## Summary

**Agent Type**: Main Coordinator  
**Integration**: Orchestrator-Worker with Send API  
**Input**: User authentication + terminal input  
**Output**: Routes to appropriate worker agents, maintains conversation state  
**Key Features**: 
- Email/password authentication
- Conversation persistence across sessions (VectorDB)
- Send API for clean worker routing
- Dual history tracking (full + summarized)
- Graceful exit with summarization
**Code Pattern**: Chains → Nodes → Graph, global chain initialization, Send API routing
