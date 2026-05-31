# Phase 10: Orchestrator Agent - Implementation Plan

**Goal**: Build main orchestrator that routes between worker agents and manages user sessions

**Duration**: 3-4 days

**Status**: 📋 Ready for Implementation

**Type**: Orchestrator Agent (Coordination)

**Dependencies**: Phase 7 (Interview Prep), Phase 8 (Resume Builder), Phase 9 (Job Search), Phase 6 (Summarization Agent)

---

## Context

The Orchestrator Agent is the main entry point and coordinator that:
- Handles user login/signup
- Creates and manages user sessions
- Routes user questions to appropriate worker agents (Interview Prep, Resume Builder, Job Search)
- Receives completion signals from worker agents
- Manages orchestrator-level conversation context and summarization
- Provides helpful guidance when user's intent is unclear

---

## What's Correct in Original Flow ✅

1. Login/signup as entry point ✓
2. Question router for classification ✓
3. Routing to worker agents ✓

---

## Issues Fixed in This Plan ⚠️

### Issue 1: Incremental summarization complexity
**Fix**: MVP uses single chat_history_summarized field (500k token limit accepted). Incremental summarization moved to future work.

### Issue 2: No session management
**Fix**: Added **"session_create_or_retrieve"** node after login

### Issue 3: Unclear worker completion signals
**Fix**: Worker agents return `agent_status` and `next_action` in state

### Issue 4: No error handling for worker failures
**Fix**: Added error handling after worker returns

### Issue 5: "Prompt to enter related questions" too rigid
**Fix**: More helpful - detect intent, offer suggestions, allow general conversation

### Issue 6: No exit path
**Fix**: Added graceful exit with session save

---

## State Definition

### OrchestratorState (TypedDict)

```python
from typing import TypedDict, List, Optional, Dict
from langchain_core.messages import BaseMessage

class OrchestratorState(TypedDict):
    # CORE
    chat_history_summarized: str
    """Cumulative summarized conversation history (includes worker agent contributions).
    This is the ONLY chat history field at orchestrator level.
    Workers have separate chat_history which gets appended here after completion."""
    
    user_id: str
    """User identifier."""
    
    session_id: str
    """Session identifier."""
    
    # SESSION MANAGEMENT
    is_new_user: bool
    """Flag indicating if this is first-time user."""
    
    is_new_session: bool
    """Flag indicating if this is a new session."""
    
    session_created_at: str
    """ISO timestamp of session creation."""
    
    last_active: str
    """ISO timestamp of last activity."""
    
    # ROUTING
    routing_decision: str
    """Next action: 'interview_prep' | 'resume_builder' | 'job_search' | 'help' | 'exit'"""
    
    current_agent: Optional[str]
    """Currently active worker agent (None if at orchestrator level)."""
    
    # WORKER AGENT COMMUNICATION
    agent_status: Optional[str]
    """Status returned from worker agent: 'completed' | 'error' | None"""
    
    agent_error_message: Optional[str]
    """Error message if worker agent failed."""
    
    worker_chat_history: Optional[List[BaseMessage]]
    """Chat history returned from worker agent (to be appended to chat_history_summarized)."""
    
    # EXIT
    exit_requested: bool
    """Flag indicating user wants to exit."""
```

---

## Corrected & Improved Flow

```
Entry Point (START)
    ↓
[login_or_signup] → Authenticate user, get user_id
    ↓
[session_create_or_retrieve] → Get/create session_id, load chat_history_summarized from DB
    ↓
[welcome_or_resume] → First time? Welcome message : Resume past conversation
    ↓
[question_router] → Classify: interview_prep | resume_builder | job_search | help | exit
    ↓
    ├──> interview_prep → [prepare_worker_state] → [interview_prep_agent] (Phase 7)
    ├──> resume_builder → [prepare_worker_state] → [resume_builder_agent] (Phase 8)
    ├──> job_search → [prepare_worker_state] → [job_search_agent] (Phase 9)
    ├──> help → [show_capabilities] → [question_router]
    └──> exit → [save_session_to_db] → END
         ↓
[receive_worker_result] → Worker returns with chat_history
    ↓
[append_worker_chat_to_summary] → Append worker's chat_history to chat_history_summarized
    ↓
[save_to_db] → Save updated chat_history_summarized to ChromaDB (single source of truth)
    ↓
[check_agent_status] → Verify worker completion status
    ↓
    ├──> completed → [question_router] (continue)
    ├──> error → [handle_agent_error] → [question_router]
    └──> needs_user_input → [question_router] (continue)

NOTE: Orchestrator saves to DB after receiving worker results.
Workers DO NOT save to DB directly.
```

---

## Node Specifications

### Node 1: login_or_signup

**Logic**:
1. Check if user is authenticated
2. If not, create new user or authenticate existing
3. Return user_id

```python
def login_or_signup(state: OrchestratorState) -> OrchestratorState:
    from src.db_utils.sqlite_db import create_user, get_user_by_credentials
    
    # For MVP, auto-create user (real auth can be added later)
    # In production, this would check credentials
    
    user_id = state.get("user_id")
    
    if not user_id:
        # Create new user
        user_id = create_user()
        state["is_new_user"] = True
    else:
        state["is_new_user"] = False
    
    state["user_id"] = user_id
    
    return state
```

---

### Node 2: session_create_or_retrieve

**Logic**:
1. Check if active session exists for user
2. If not, create new session
3. Load chat_history_summarized from ChromaDB
4. Return session_id

```python
def session_create_or_retrieve(state: OrchestratorState) -> OrchestratorState:
    from src.db_utils.sqlite_db import create_session, get_active_session
    from src.db_utils.vector_db import VectorDB
    from datetime import datetime
    
    user_id = state["user_id"]
    
    # Try to get active session
    active_session = get_active_session(user_id)
    
    if active_session:
        state["session_id"] = active_session["session_id"]
        state["is_new_session"] = False
        state["session_created_at"] = active_session["created_at"]
        
        # Load chat_history_summarized from ChromaDB
        vector_db = VectorDB()
        # Retrieve most recent summary for this session
        results = vector_db.retrieve(
            query="",  # Empty query gets most recent
            metadata_filters={
                "user_id": user_id,
                "session_id": active_session["session_id"],
                "agent_name": "orchestrator",
                "source_type": "message"
            },
            top_k=1
        )
        
        if results:
            # Reconstruct chat_history_summarized from chunks
            state["chat_history_summarized"] = results[0]["content"]
        else:
            state["chat_history_summarized"] = ""
    else:
        # Create new session
        session_id = create_session(user_id)
        state["session_id"] = session_id
        state["is_new_session"] = True
        state["session_created_at"] = datetime.utcnow().isoformat()
        state["chat_history_summarized"] = ""
    
    state["last_active"] = datetime.utcnow().isoformat()
    
    return state
```

---

### Node 3: welcome_or_resume

**Logic**:
```python
def welcome_or_resume(state: OrchestratorState) -> OrchestratorState:
    if state["is_new_user"]:
        welcome_msg = """Welcome to the Job Search Assistant! 👋

I can help you with:
1. **Interview Preparation** - Practice technical questions, research topics
2. **Resume Building** - Create or update your professional resume
3. **Job Search** - Find relevant job opportunities across multiple platforms

What would you like to work on today?"""
        
        # Append to chat_history_summarized
        state["chat_history_summarized"] += f"\n[Assistant]: {welcome_msg}"
    
    elif state["is_new_session"]:
        greeting = "Welcome back! How can I assist you today?"
        state["chat_history_summarized"] += f"\n[Assistant]: {greeting}"
    
    # If resuming existing session, chat_history_summarized already loaded
    
    return state
```

---

### Node 4: question_router

**Logic**:
1. Classify user question
2. Categories: `interview_prep` | `resume_builder` | `job_search` | `help` | `exit`

```python
def question_router(state: OrchestratorState) -> OrchestratorState:
    from src.llm.llm_factory import LLMFactory
    from src.utils.config_loader import get_config
    
    config = get_config()
    llm = LLMFactory.create_provider("orchestrator", config)
    
    # Get latest user message from chat_history_summarized
    # In practice, the latest user input would come from the chat interface
    # For routing, we use the current user input (not stored in state yet)
    latest_message = state.get("current_user_input", "")
    
    # Check for exit intent first
    exit_keywords = ["exit", "quit", "goodbye", "bye", "close", "end"]
    if any(kw in latest_message.lower() for kw in exit_keywords):
        state["routing_decision"] = "exit"
        state["exit_requested"] = True
        return state
    
    # Check for help request
    help_keywords = ["help", "what can you do", "capabilities", "options"]
    if any(kw in latest_message.lower() for kw in help_keywords):
        state["routing_decision"] = "help"
        return state
    
    # Classify to worker agent
    prompt = f"""Classify the following user message into ONE category:

Categories:
- "interview_prep": Technical interview questions, practice, research on tech topics
- "resume_builder": Resume creation, updating resume, resume advice
- "job_search": Finding jobs, job listings, job applications
- "help": User needs guidance on what system can do

User message: {latest_message}

Respond with ONLY the category name."""
    
    response = llm.invoke([HumanMessage(content=prompt)])
    classification = response.content.strip().lower()
    
    valid_routes = ["interview_prep", "resume_builder", "job_search", "help"]
    if classification not in valid_routes:
        # Default: try to be helpful
        state["routing_decision"] = "help"
    else:
        state["routing_decision"] = classification
    
    # Append user message to chat_history_summarized
    state["chat_history_summarized"] += f"\n[User]: {latest_message}"
    
    return state
```

---

### Node 5: show_capabilities

**Logic**:
```python
def show_capabilities(state: OrchestratorState) -> OrchestratorState:
    capabilities_msg = """I can help you with:

1. **Interview Preparation** 🎯
   - Answer technical questions
   - Research latest tech topics
   - Practice interview scenarios

2. **Resume Building** 📄
   - Create professional resumes
   - Update existing resumes
   - Format in LaTeX/Overleaf

3. **Job Search** 🔍
   - Search LinkedIn, Indeed, Naukri
   - Filter by role, location, salary
   - Get tailored job recommendations

What would you like to focus on?"""
    
    state["chat_history_summarized"] += f"\n[Assistant]: {capabilities_msg}"
    
    return state
```

---

### Node 6: prepare_worker_state

**Logic**:
```python
def prepare_worker_state(state: OrchestratorState) -> OrchestratorState:
    """Prepare state for worker agent by creating initial chat_history from user input."""
    
    # Worker gets:
    # 1. chat_history: starts with current user message
    # 2. chat_history_summarized: orchestrator's full summary (for context)
    
    # Current user input is already in chat_history_summarized (added in router)
    # Worker will receive it as first message in their chat_history
    
    return state
```

---

### Node 7: Worker Agent Nodes (Phase 7, 8, 9)

**Integration**:
```python
# These are the actual worker agent subgraphs
from src.agents.interview_prep.graph import create_interview_prep_agent
from src.agents.resume_builder.graph import create_resume_builder_agent
from src.agents.job_search.graph import create_job_search_agent

interview_prep_agent = create_interview_prep_agent()
resume_builder_agent = create_resume_builder_agent()
job_search_agent = create_job_search_agent()

workflow.add_node("interview_prep_agent", interview_prep_agent)
workflow.add_node("resume_builder_agent", resume_builder_agent)
workflow.add_node("job_search_agent", job_search_agent)
```

---

### Node 8: receive_worker_result

**Logic**:
```python
def receive_worker_result(state: OrchestratorState) -> OrchestratorState:
    """Receive worker agent's chat_history after completion."""
    
    # Worker returns state with chat_history field
    # Store it for appending
    worker_chat = state.get("worker_chat_history", [])
    
    if worker_chat:
        # Store for next node to append
        state["worker_chat_history"] = worker_chat
    
    return state
```

---

### Node 9: append_worker_chat_to_summary

**Logic**:
```python
def append_worker_chat_to_summary(state: OrchestratorState) -> OrchestratorState:
    """Append worker's chat_history to orchestrator's chat_history_summarized."""
    
    worker_chat = state.get("worker_chat_history", [])
    
    if worker_chat:
        # Convert worker's chat to text and append
        for message in worker_chat:
            role = "User" if isinstance(message, HumanMessage) else "Assistant"
            content = message.content
            state["chat_history_summarized"] += f"\n[{role}]: {content}"
    
    return state
```

---

### Node 10: save_to_db

**Logic**:
```python
def save_to_db(state: OrchestratorState) -> OrchestratorState:
    """Save chat_history_summarized to ChromaDB (single source of truth)."""
    from src.db_utils.vector_db import VectorDB
    from src.llm.llm_factory import LLMFactory
    from src.utils.config_loader import get_config
    
    vector_db = VectorDB()
    
    # Generate summary heading using LLM
    config = get_config()
    llm = LLMFactory.create_provider("orchestrator", config)
    
    prompt = f"""Generate a 10-15 word heading for this conversation:

{state['chat_history_summarized'][-500:]}  # Last 500 chars

Heading:"""
    
    response = llm.invoke([HumanMessage(content=prompt)])
    summary_heading = response.content.strip()
    
    # Store to ChromaDB (VectorDB handles chunking)
    summary_id = vector_db.store_message_chunks(
        user_id=state["user_id"],
        session_id=state["session_id"],
        agent_name="orchestrator",
        summary_heading=summary_heading,
        messages_text=state["chat_history_summarized"]
    )
    
    logger.info(f"Saved to ChromaDB: summary_id={summary_id}")
    
    return state
```

---

### Node 11: check_agent_status

**Logic**:
```python
def check_agent_status(state: OrchestratorState) -> OrchestratorState:
    """Check status returned from worker agent."""
    
    agent_status = state.get("agent_status")
    
    if not agent_status:
        # Worker didn't set status, assume completed
        state["routing_decision"] = "completed"
    elif agent_status == "completed":
        state["routing_decision"] = "completed"
    elif agent_status == "error":
        state["routing_decision"] = "error"
    else:
        state["routing_decision"] = "unknown"
    
    return state
```

---

### Node 12: handle_agent_error

**Logic**:
```python
def handle_agent_error(state: OrchestratorState) -> OrchestratorState:
    """Handle error from worker agent."""
    
    error_msg = state.get("agent_error_message", "An error occurred")
    
    error_response = f"Sorry, I encountered an issue: {error_msg}\n\nWould you like to:\n1. Try again\n2. Switch to a different task"
    
    state["chat_history_summarized"] += f"\n[Assistant]: {error_response}"
    
    state["current_agent"] = None
    
    return state
```

---

### Node 13: save_session_to_db

**Logic**:
```python
def save_session_to_db(state: OrchestratorState) -> OrchestratorState:
    from src.db_utils.sqlite_db import update_session_activity
    from src.utils.token_counter import count_tokens_from_text
    
    # First save to ChromaDB (via save_to_db logic)
    save_to_db(state)
    
    # Update session in SQLite
    update_session_activity(
        session_id=state["session_id"],
        total_tokens=count_tokens_from_text(state["chat_history_summarized"])
    )
    
    goodbye_msg = "Session saved. Goodbye! 👋"
    state["chat_history_summarized"] += f"\n[Assistant]: {goodbye_msg}"
    
    return state
```

---

## Graph Implementation

```python
from langgraph.graph import StateGraph, END

def create_orchestrator_agent():
    workflow = StateGraph(OrchestratorState)
    
    # Import worker agents
    from src.agents.interview_prep.graph import create_interview_prep_agent
    from src.agents.resume_builder.graph import create_resume_builder_agent
    from src.agents.job_search.graph import create_job_search_agent
    
    interview_prep = create_interview_prep_agent()
    resume_builder = create_resume_builder_agent()
    job_search = create_job_search_agent()
    
    # Add nodes
    workflow.add_node("login", login_or_signup)
    workflow.add_node("session", session_create_or_retrieve)
    workflow.add_node("welcome", welcome_or_resume)
    workflow.add_node("router", question_router)
    workflow.add_node("show_help", show_capabilities)
    workflow.add_node("prepare_worker", prepare_worker_state)
    workflow.add_node("interview_prep_agent", interview_prep)
    workflow.add_node("resume_builder_agent", resume_builder)
    workflow.add_node("job_search_agent", job_search)
    workflow.add_node("receive_worker", receive_worker_result)
    workflow.add_node("append_worker_chat", append_worker_chat_to_summary)
    workflow.add_node("save_db", save_to_db)
    workflow.add_node("check_status", check_agent_status)
    workflow.add_node("handle_error", handle_agent_error)
    workflow.add_node("save_session", save_session_to_db)
    
    # Entry point
    workflow.set_entry_point("login")
    
    # Initial flow
    workflow.add_edge("login", "session")
    workflow.add_edge("session", "welcome")
    workflow.add_edge("welcome", "router")
    
    # Router
    workflow.add_conditional_edges(
        "router",
        lambda state: state["routing_decision"],
        {
            "interview_prep": "prepare_worker",
            "resume_builder": "prepare_worker",
            "job_search": "prepare_worker",
            "help": "show_help",
            "exit": "save_session"
        }
    )
    
    workflow.add_edge("show_help", "router")
    
    # Prepare worker and route to specific agent
    workflow.add_conditional_edges(
        "prepare_worker",
        lambda state: state["routing_decision"],
        {
            "interview_prep": "interview_prep_agent",
            "resume_builder": "resume_builder_agent",
            "job_search": "job_search_agent"
        }
    )
    
    # Worker agent returns
    workflow.add_edge("interview_prep_agent", "receive_worker")
    workflow.add_edge("resume_builder_agent", "receive_worker")
    workflow.add_edge("job_search_agent", "receive_worker")
    
    # Process worker result
    workflow.add_edge("receive_worker", "append_worker_chat")
    workflow.add_edge("append_worker_chat", "save_db")
    workflow.add_edge("save_db", "check_status")
    
    # Status check
    workflow.add_conditional_edges(
        "check_status",
        lambda state: state["routing_decision"],
        {
            "completed": "router",
            "error": "handle_error",
            "unknown": "router"
        }
    )
    
    workflow.add_edge("handle_error", "router")
    
    # Exit
    workflow.add_edge("save_session", END)
    
    return workflow.compile()
```

---

## Configuration

### config/settings.yaml

```yaml
agents:
  orchestrator:
    model: azure-chat-completions-gpt-5-2-2025-12-11-sandbox
    temperature: 0.3
    max_tokens: 2000
    summary_threshold: 5000
```

---

## SQLite Schema Extensions

### sessions table

```sql
CREATE TABLE sessions (
    session_id TEXT PRIMARY KEY,
    user_id TEXT,
    created_at TIMESTAMP,
    last_active TIMESTAMP,
    message_count INTEGER,
    total_tokens INTEGER,
    is_active BOOLEAN DEFAULT 1,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);
```

---

## Testing Checklist

- [ ] User login/signup
- [ ] Session creation and retrieval
- [ ] Load chat_history_summarized from ChromaDB on resume
- [ ] Welcome message for new users
- [ ] Question routing to correct worker agent
- [ ] Help/capabilities display
- [ ] Worker agent completion handling
- [ ] Worker agent error handling
- [ ] Receive worker's chat_history
- [ ] Append worker's chat_history to chat_history_summarized
- [ ] Save to ChromaDB (single source of truth)
- [ ] Exit and session save
- [ ] Multi-agent conversation flow
- [ ] Orchestrator maintains only chat_history_summarized
- [ ] Workers return full chat_history

---

## What's New in This Plan

1. ✅ **State Structure**: Orchestrator has only chat_history_summarized (cumulative)
2. ✅ **Worker Integration**: Workers return chat_history which gets appended to orchestrator's summary
3. ✅ **Single DB Save Point**: Only orchestrator saves to ChromaDB (single source of truth)
4. ✅ **Natural Flow**: Context flows via chat_history_summarized, no explicit handoff_context
5. ✅ **Session Management**: SQLite-based sessions + ChromaDB for chat history
6. ✅ **Error Handling**: Worker agent failures handled gracefully
7. ✅ **Completion Signals**: agent_status, next_action
8. ✅ **Help System**: Capabilities display
9. ✅ **Session Persistence**: Save on exit and after each worker return
10. ✅ **MVP Approach**: Accept 500k token limit, incremental summarization moved to future work

---

**Status**: Ready for Implementation ✅  
**Dependencies**: Phase 7 (Interview Prep), Phase 8 (Resume Builder), Phase 9 (Job Search), Phase 6 (Summarization)
