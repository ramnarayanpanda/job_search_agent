# Phase 3: Orchestrator Agent - Detailed Implementation Guide

**Goal**: Build fully functional orchestrator agent that routes questions to skeleton worker agents

**Duration**: Days 5-7

**Deliverables**:
- ✅ Orchestrator state schema
- ✅ Login node implementation
- ✅ Question router node implementation
- ✅ Agent routing logic
- ✅ Skeleton worker agents (job finder, resume builder, interview helper)
- ✅ LangGraph graph definition
- ✅ Main entry point (CLI interface)
- ✅ Tests for orchestrator flow

---

## Step 3.1: Create Prompt Templates

### File: `config/prompts.yaml`

**Purpose**: Store all LLM prompts in structured format

```yaml
# Question routing prompt
question_router:
  template: |
    You are a routing assistant. Classify the following user question into ONE of these categories:
    
    Categories:
    - job_search: Questions about finding jobs, job opportunities, job boards, job applications
    - resume_builder: Questions about creating, updating, improving, or reviewing resumes
    - interview_prep: Questions about interview preparation, practice questions, interview tips
    - technical_help: Questions about coding, programming languages, frameworks, debugging
    - out_of_scope: Anything that doesn't fit the above categories
    
    User question: {question}
    
    Respond with ONLY the category name (job_search, resume_builder, interview_prep, technical_help, or out_of_scope).
    Do not include any explanation or additional text.
  model: gpt-4o
  temperature: 0.1
  max_tokens: 50

# Conversation summarization prompt
conversation_summary:
  template: |
    Summarize the following conversation, focusing on key facts, decisions, and user preferences.
    Keep the summary under 300 tokens. Be concise but preserve important details.
    
    {previous_summary}
    
    Recent messages:
    {messages}
    
    Summary:
  model: gpt-4o
  temperature: 0.3
  max_tokens: 400

# Out of scope response
out_of_scope_response:
  template: |
    I apologize, but I can only help with the following topics:
    - Job search (finding jobs, job opportunities)
    - Resume building (creating or improving resumes)
    - Interview preparation (practice and tips)
    - Technical questions (coding, programming languages, frameworks)
    
    Your question seems to be about something else. Could you rephrase it to match one of these topics, or ask a different question?
```

---

## Step 3.2: Create Prompt Manager

### File: `src/utils/prompt_manager.py`

**Purpose**: Load and format prompts from YAML

```python
"""Prompt management utilities."""

from pathlib import Path
from typing import Dict, Any, Optional
import yaml


class PromptManager:
    """Manage prompt templates from YAML file."""
    
    def __init__(self, prompts_path: Optional[Path] = None):
        """
        Initialize prompt manager.
        
        Args:
            prompts_path: Path to prompts YAML file
        """
        if prompts_path is None:
            project_root = Path(__file__).parent.parent.parent
            prompts_path = project_root / "config" / "prompts.yaml"
        
        self.prompts_path = prompts_path
        self.prompts = self._load_prompts()
    
    def _load_prompts(self) -> Dict[str, Any]:
        """Load prompts from YAML file."""
        if not self.prompts_path.exists():
            raise FileNotFoundError(f"Prompts file not found: {self.prompts_path}")
        
        with open(self.prompts_path, 'r') as f:
            return yaml.safe_load(f)
    
    def get_prompt(self, prompt_name: str, **variables) -> str:
        """
        Get formatted prompt.
        
        Args:
            prompt_name: Name of prompt in YAML
            **variables: Variables to substitute in template
            
        Returns:
            Formatted prompt text
        """
        if prompt_name not in self.prompts:
            raise ValueError(f"Unknown prompt: {prompt_name}")
        
        prompt_config = self.prompts[prompt_name]
        template = prompt_config["template"]
        
        return template.format(**variables)
    
    def get_prompt_config(self, prompt_name: str) -> Dict[str, Any]:
        """
        Get full prompt configuration.
        
        Args:
            prompt_name: Name of prompt
            
        Returns:
            Prompt config dict with template, model, temperature, etc.
        """
        if prompt_name not in self.prompts:
            raise ValueError(f"Unknown prompt: {prompt_name}")
        
        return self.prompts[prompt_name]


# Global prompt manager instance
_prompt_manager: Optional[PromptManager] = None


def get_prompt_manager() -> PromptManager:
    """Get global prompt manager instance."""
    global _prompt_manager
    if _prompt_manager is None:
        _prompt_manager = PromptManager()
    return _prompt_manager
```

---

## Step 3.3: Create Orchestrator State

### File: `src/orchestrator_agent/state.py`

**Purpose**: Define orchestrator state schema

```python
"""Orchestrator agent state definition."""

from typing import TypedDict, List, Dict, Optional


class OrchestratorState(TypedDict):
    """State for orchestrator agent."""
    
    # User context
    userid: str
    sessionid: str
    email: str
    is_logged_in: bool
    
    # Conversation
    messages: List[Dict[str, str]]  # List of {"role": "...", "content": "..."}
    current_token_count: int
    summary: Optional[str]  # Current conversation summary
    
    # Current query
    current_question: str
    question_type: str  # Classified type (job_search, resume_builder, etc.)
    
    # Agent response
    agent_response: str
    
    # Error handling
    error: Optional[str]
    
    # Workflow control
    next_action: str  # "login", "route", "respond", "end"
```

---

## Step 3.4: Create Orchestrator Nodes

### File: `src/orchestrator_agent/nodes.py`

**Purpose**: Implement orchestrator agent nodes

```python
"""Orchestrator agent node implementations."""

from typing import Dict, Any
from src.utils.sqlite_db_utils import SQLiteDB
from src.llm.llm_factory import LLMFactory
from src.utils.prompt_manager import get_prompt_manager
from .state import OrchestratorState


# Initialize utilities
db = SQLiteDB()
prompt_manager = get_prompt_manager()


def login_node(state: OrchestratorState) -> Dict[str, Any]:
    """
    Login node - authenticate user and load context.
    
    Expects state to have:
    - email: User email
    - password: User password (temporary, for login only)
    
    Returns:
    - Updated state with userid and is_logged_in
    """
    email = state.get("email", "")
    password = state.get("password", "")
    
    if not email or not password:
        return {
            "is_logged_in": False,
            "error": "Email and password required",
            "agent_response": "Please provide email and password to login.",
            "next_action": "end"
        }
    
    # Attempt login
    userid = db.login_user(email, password)
    
    if userid:
        # Create new session
        sessionid = db.create_session(userid, "orchestrator")
        
        return {
            "userid": userid,
            "sessionid": sessionid,
            "email": email,
            "is_logged_in": True,
            "messages": [],
            "current_token_count": 0,
            "summary": None,
            "error": None,
            "agent_response": f"Welcome {email}! How can I help you today?",
            "next_action": "route"
        }
    else:
        return {
            "is_logged_in": False,
            "error": "Invalid credentials",
            "agent_response": "Invalid email or password. Please try again.",
            "next_action": "end"
        }


def question_router_node(state: OrchestratorState) -> Dict[str, Any]:
    """
    Question router node - classify user question.
    
    Uses LLM to classify question into:
    - job_search
    - resume_builder
    - interview_prep
    - technical_help
    - out_of_scope
    
    Returns:
    - Updated state with question_type
    """
    question = state.get("current_question", "")
    
    if not question:
        return {
            "question_type": "out_of_scope",
            "agent_response": "I didn't receive a question. How can I help you?",
            "next_action": "end"
        }
    
    # Get prompt
    prompt = prompt_manager.get_prompt("question_router", question=question)
    prompt_config = prompt_manager.get_prompt_config("question_router")
    
    # Call LLM
    try:
        llm = LLMFactory.create_provider(
            agent_name="orchestrator",
            model=prompt_config.get("model"),
            temperature=prompt_config.get("temperature"),
            max_tokens=prompt_config.get("max_tokens")
        )
        
        messages = [{"role": "user", "content": prompt}]
        response = llm.generate_response(messages)
        
        # Extract category (should be one word)
        question_type = response.strip().lower()
        
        # Validate category
        valid_types = ["job_search", "resume_builder", "interview_prep", "technical_help", "out_of_scope"]
        if question_type not in valid_types:
            question_type = "out_of_scope"
        
        return {
            "question_type": question_type,
            "next_action": "dispatch"
        }
    
    except Exception as e:
        return {
            "question_type": "out_of_scope",
            "error": f"Routing failed: {str(e)}",
            "next_action": "end"
        }


def out_of_scope_node(state: OrchestratorState) -> Dict[str, Any]:
    """
    Handle out-of-scope questions.
    
    Returns polite message explaining scope limitations.
    """
    response = prompt_manager.get_prompt("out_of_scope_response")
    
    return {
        "agent_response": response,
        "next_action": "end"
    }


# ========== SKELETON WORKER AGENT NODES ==========

def job_finder_node(state: OrchestratorState) -> Dict[str, Any]:
    """
    Job finder agent node (SKELETON).
    
    TODO: Implement full job search logic in later phase.
    """
    return {
        "agent_response": (
            "Job Finder Agent (Coming Soon!)\n\n"
            "I will help you find relevant job opportunities based on your skills and preferences. "
            "This feature is currently under development."
        ),
        "next_action": "end"
    }


def resume_builder_node(state: OrchestratorState) -> Dict[str, Any]:
    """
    Resume builder agent node (SKELETON).
    
    TODO: Implement full resume building logic in later phase.
    """
    return {
        "agent_response": (
            "Resume Builder Agent (Coming Soon!)\n\n"
            "I will help you create and improve your resume. "
            "This feature is currently under development."
        ),
        "next_action": "end"
    }


def interview_helper_node(state: OrchestratorState) -> Dict[str, Any]:
    """
    Interview helper agent node (SKELETON).
    
    Handles both interview_prep and technical_help questions.
    
    TODO: Implement full interview preparation logic in later phase.
    """
    question_type = state.get("question_type", "")
    
    if question_type == "technical_help":
        message = (
            "Technical Help Agent (Coming Soon!)\n\n"
            "I will help you with coding questions, programming languages, and frameworks. "
            "This feature is currently under development."
        )
    else:
        message = (
            "Interview Helper Agent (Coming Soon!)\n\n"
            "I will help you prepare for interviews with practice questions and tips. "
            "This feature is currently under development."
        )
    
    return {
        "agent_response": message,
        "next_action": "end"
    }
```

---

## Step 3.5: Create Orchestrator Graph

### File: `src/orchestrator_agent/graph.py`

**Purpose**: Define LangGraph workflow for orchestrator

```python
"""Orchestrator agent graph definition."""

from typing import Literal
from langgraph.graph import StateGraph, END
from .state import OrchestratorState
from .nodes import (
    login_node,
    question_router_node,
    out_of_scope_node,
    job_finder_node,
    resume_builder_node,
    interview_helper_node
)


def create_orchestrator_graph():
    """Create and compile orchestrator graph."""
    
    # Create graph
    workflow = StateGraph(OrchestratorState)
    
    # Add nodes
    workflow.add_node("login", login_node)
    workflow.add_node("question_router", question_router_node)
    workflow.add_node("out_of_scope", out_of_scope_node)
    workflow.add_node("job_finder", job_finder_node)
    workflow.add_node("resume_builder", resume_builder_node)
    workflow.add_node("interview_helper", interview_helper_node)
    
    # Define routing logic
    def route_after_login(state: OrchestratorState) -> Literal["question_router", "end"]:
        """Route after login based on success."""
        if state.get("is_logged_in"):
            return "question_router"
        return "end"
    
    def route_to_agent(state: OrchestratorState) -> str:
        """Route to appropriate agent based on question type."""
        question_type = state.get("question_type", "out_of_scope")
        
        routing_map = {
            "job_search": "job_finder",
            "resume_builder": "resume_builder",
            "interview_prep": "interview_helper",
            "technical_help": "interview_helper",
            "out_of_scope": "out_of_scope"
        }
        
        return routing_map.get(question_type, "out_of_scope")
    
    # Set entry point
    workflow.set_entry_point("login")
    
    # Add edges
    workflow.add_conditional_edges(
        "login",
        route_after_login,
        {
            "question_router": "question_router",
            "end": END
        }
    )
    
    workflow.add_conditional_edges(
        "question_router",
        route_to_agent,
        {
            "job_finder": "job_finder",
            "resume_builder": "resume_builder",
            "interview_helper": "interview_helper",
            "out_of_scope": "out_of_scope"
        }
    )
    
    # All worker nodes end the workflow
    workflow.add_edge("job_finder", END)
    workflow.add_edge("resume_builder", END)
    workflow.add_edge("interview_helper", END)
    workflow.add_edge("out_of_scope", END)
    
    # Compile graph
    app = workflow.compile()
    
    return app
```

---

## Step 3.6: Create Main Entry Point

### File: `src/main.py`

**Purpose**: CLI interface for orchestrator agent

```python
"""Main entry point for job search assistant."""

import sys
from orchestrator_agent.graph import create_orchestrator_graph
from orchestrator_agent.state import OrchestratorState


def main():
    """Run job search assistant CLI."""
    print("=" * 60)
    print("Job Search Assistant - CLI Interface")
    print("=" * 60)
    print()
    
    # Get login credentials
    email = input("Email: ").strip()
    password = input("Password: ").strip()
    print()
    
    if not email or not password:
        print("Error: Email and password required")
        return
    
    # Get user question
    question = input("How can I help you? ").strip()
    print()
    
    if not question:
        print("Error: Please ask a question")
        return
    
    # Create initial state
    initial_state: OrchestratorState = {
        "email": email,
        "password": password,
        "current_question": question,
        "userid": "",
        "sessionid": "",
        "is_logged_in": False,
        "messages": [],
        "current_token_count": 0,
        "summary": None,
        "question_type": "",
        "agent_response": "",
        "error": None,
        "next_action": "login"
    }
    
    # Create and run graph
    print("Processing...")
    print()
    
    try:
        graph = create_orchestrator_graph()
        final_state = graph.invoke(initial_state)
        
        # Display response
        print("=" * 60)
        print("Response:")
        print("=" * 60)
        print()
        print(final_state.get("agent_response", "No response"))
        print()
        
        # Display debug info
        if final_state.get("error"):
            print(f"Error: {final_state['error']}")
        
        print(f"Question type: {final_state.get('question_type', 'unknown')}")
        print()
    
    except Exception as e:
        print(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
```

---

## Step 3.7: Create User Registration Script

### File: `scripts/create_user.py`

**Purpose**: Helper script to create test users

```python
"""Script to create user accounts."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from utils.sqlite_db_utils import SQLiteDB


def main():
    """Create a new user."""
    print("=" * 60)
    print("Create New User")
    print("=" * 60)
    print()
    
    email = input("Email: ").strip()
    password = input("Password: ").strip()
    confirm_password = input("Confirm password: ").strip()
    print()
    
    if not email or not password:
        print("Error: Email and password required")
        return
    
    if password != confirm_password:
        print("Error: Passwords don't match")
        return
    
    # Create user
    db = SQLiteDB()
    
    try:
        userid = db.create_user(email, password)
        print(f"✓ User created successfully!")
        print(f"  User ID: {userid}")
        print(f"  Email: {email}")
        print()
        print("You can now login with these credentials.")
    except ValueError as e:
        print(f"Error: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
```

---

## Step 3.8: Create Tests

### File: `tests/test_orchestrator/test_login_node.py`

```python
"""Tests for login node."""

import pytest
from src.orchestrator_agent.nodes import login_node
from src.utils.sqlite_db_utils import SQLiteDB


@pytest.fixture
def test_db():
    """Create test database with a user."""
    db = SQLiteDB("data/sqlite/test_orchestrator.db")
    
    # Create test user
    try:
        db.create_user("test@example.com", "testpassword")
    except ValueError:
        pass  # User already exists
    
    yield db
    
    db.close()


def test_login_success(test_db):
    """Test successful login."""
    state = {
        "email": "test@example.com",
        "password": "testpassword"
    }
    
    result = login_node(state)
    
    assert result["is_logged_in"] is True
    assert result["userid"] is not None
    assert result["sessionid"] is not None
    assert result["error"] is None
    assert "Welcome" in result["agent_response"]


def test_login_invalid_credentials(test_db):
    """Test login with invalid credentials."""
    state = {
        "email": "test@example.com",
        "password": "wrongpassword"
    }
    
    result = login_node(state)
    
    assert result["is_logged_in"] is False
    assert result["error"] == "Invalid credentials"


def test_login_missing_credentials():
    """Test login with missing credentials."""
    state = {
        "email": "",
        "password": ""
    }
    
    result = login_node(state)
    
    assert result["is_logged_in"] is False
    assert "Email and password required" in result["error"]
```

### File: `tests/test_orchestrator/test_question_router.py`

```python
"""Tests for question router node."""

import pytest
from src.orchestrator_agent.nodes import question_router_node


@pytest.mark.skipif(
    not pytest.config.getoption("--run-llm-tests", default=False),
    reason="Requires LLM API access"
)
def test_route_job_search():
    """Test routing job search question."""
    state = {
        "current_question": "I'm looking for Python developer jobs in San Francisco"
    }
    
    result = question_router_node(state)
    
    assert result["question_type"] == "job_search"


@pytest.mark.skipif(
    not pytest.config.getoption("--run-llm-tests", default=False),
    reason="Requires LLM API access"
)
def test_route_resume_builder():
    """Test routing resume question."""
    state = {
        "current_question": "Can you help me improve my resume?"
    }
    
    result = question_router_node(state)
    
    assert result["question_type"] == "resume_builder"
```

---

## Step 3.9: Manual End-to-End Test

### Step 1: Create a test user

```bash
cd /Users/rampanda/Documents/llm-algo-eval/other_repos/job_search_agent
source venv/bin/activate
python scripts/create_user.py
```

Enter:
- Email: `test@example.com`
- Password: `test123`

### Step 2: Run the orchestrator

```bash
python src/main.py
```

Enter:
- Email: `test@example.com`
- Password: `test123`
- Question: `I'm looking for Python jobs`

### Expected Output:

```
============================================================
Job Search Assistant - CLI Interface
============================================================

Email: test@example.com
Password: test123

How can I help you? I'm looking for Python jobs

Processing...

============================================================
Response:
============================================================

Job Finder Agent (Coming Soon!)

I will help you find relevant job opportunities based on your skills and preferences.
This feature is currently under development.

Question type: job_search
```

---

## Step 3.10: Run Unit Tests

```bash
# Run all orchestrator tests
pytest tests/test_orchestrator/ -v

# Run with LLM tests (requires API key)
pytest tests/test_orchestrator/ -v --run-llm-tests
```

---

## Verification Checklist

After completing Phase 3, verify:

- ✅ `config/prompts.yaml` created with routing and summary prompts
- ✅ Prompt manager loads and formats prompts correctly
- ✅ Orchestrator state defined
- ✅ Login node authenticates users
- ✅ Question router classifies questions correctly
- ✅ Skeleton worker agents return "coming soon" messages
- ✅ Graph compiles without errors
- ✅ Main CLI accepts input and displays responses
- ✅ User creation script works
- ✅ End-to-end test shows successful routing

---

## Common Issues & Solutions

### Issue: `ModuleNotFoundError: No module named 'src'`

**Solution**: Run from project root:
```bash
cd /Users/rampanda/Documents/llm-algo-eval/other_repos/job_search_agent
python src/main.py
```

### Issue: `sqlite3.OperationalError: no such table: users`

**Solution**: Database tables are auto-created on first SQLiteDB() initialization. Check that the database file exists in `data/sqlite/`.

### Issue: Login fails even with correct credentials

**Solution**: Verify user was created:
```bash
python scripts/create_user.py
```

### Issue: Question router always returns "out_of_scope"

**Solution**: Check:
1. OPENAI_API_KEY is set in `.env`
2. Prompt template is correctly formatted in `config/prompts.yaml`
3. LLM provider is healthy (run Phase 1 manual test)

---

## Next Steps

Once Phase 3 is complete:

1. **Test full workflow** - Create users, login, ask different question types
2. **Implement worker agents** - Add full logic to job_finder, resume_builder, interview_helper
3. **Add conversation history** - Store messages in vector DB, implement summarization
4. **Add web scraping** - Integrate job board scrapers

---

**Phase 3 Complete! ✅**

You now have a working orchestrator agent that authenticates users and routes questions to specialized worker agents (currently skeletons).
