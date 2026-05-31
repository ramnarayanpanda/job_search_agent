# Skeleton Worker Agents - Blueprint

**Purpose**: Define minimal structure for worker agents (job finder, resume builder, interview helper)

**Status**: Skeleton implementation only - to be fully implemented in later phases

---

## Overview

Each worker agent follows the same structure:
- `state.py` - State schema (Pydantic/TypedDict)
- `nodes.py` - Node implementations (business logic)
- `graph.py` - LangGraph workflow definition

For now, each agent has minimal state and returns placeholder responses.

---

## Job Finder Agent

### File: `src/job_finder_agent/state.py`

```python
"""Job finder agent state definition."""

from typing import TypedDict, List, Dict, Optional


class JobFinderState(TypedDict):
    """State for job finder agent (skeleton)."""
    
    # User profile
    user_profile: Dict  # Will contain skills, experience, preferences
    
    # Response
    response: str
```

### File: `src/job_finder_agent/nodes.py`

```python
"""Job finder agent nodes (skeleton)."""

from typing import Dict, Any
from .state import JobFinderState


def job_search_node(state: JobFinderState) -> Dict[str, Any]:
    """
    Job search node (SKELETON).
    
    TODO: Implement:
    - Parse user profile
    - Search multiple job boards (LinkedIn, Naukri, Indeed)
    - Aggregate and deduplicate results
    - Rank by relevance
    - Format output
    """
    return {
        "response": "Job search functionality coming soon!"
    }
```

### File: `src/job_finder_agent/graph.py`

```python
"""Job finder agent graph (skeleton)."""

from langgraph.graph import StateGraph, END
from .state import JobFinderState
from .nodes import job_search_node


def create_job_finder_graph():
    """Create job finder graph."""
    workflow = StateGraph(JobFinderState)
    
    # Add nodes
    workflow.add_node("search", job_search_node)
    
    # Set entry and exit
    workflow.set_entry_point("search")
    workflow.add_edge("search", END)
    
    return workflow.compile()
```

---

## Resume Builder Agent

### File: `src/resume_builder_agent/state.py`

```python
"""Resume builder agent state definition."""

from typing import TypedDict, Optional


class ResumeBuilderState(TypedDict):
    """State for resume builder agent (skeleton)."""
    
    # Input resume (if any)
    resume_text: Optional[str]
    
    # User preferences
    target_role: Optional[str]
    
    # Response
    response: str
```

### File: `src/resume_builder_agent/nodes.py`

```python
"""Resume builder agent nodes (skeleton)."""

from typing import Dict, Any
from .state import ResumeBuilderState


def resume_build_node(state: ResumeBuilderState) -> Dict[str, Any]:
    """
    Resume building node (SKELETON).
    
    TODO: Implement:
    - Parse existing resume (if provided)
    - Extract user details interactively
    - Generate resume sections (summary, experience, skills)
    - Format as PDF/DOCX
    - Store in vector DB
    """
    return {
        "response": "Resume building functionality coming soon!"
    }
```

### File: `src/resume_builder_agent/graph.py`

```python
"""Resume builder agent graph (skeleton)."""

from langgraph.graph import StateGraph, END
from .state import ResumeBuilderState
from .nodes import resume_build_node


def create_resume_builder_graph():
    """Create resume builder graph."""
    workflow = StateGraph(ResumeBuilderState)
    
    # Add nodes
    workflow.add_node("build", resume_build_node)
    
    # Set entry and exit
    workflow.set_entry_point("build")
    workflow.add_edge("build", END)
    
    return workflow.compile()
```

---

## Interview Helper Agent

### File: `src/interview_helper_agent/state.py`

```python
"""Interview helper agent state definition."""

from typing import TypedDict, Optional


class InterviewHelperState(TypedDict):
    """State for interview helper agent (skeleton)."""
    
    # User context
    target_role: Optional[str]
    company: Optional[str]
    
    # Question type
    question_type: str  # "interview_prep" or "technical_help"
    
    # Response
    response: str
```

### File: `src/interview_helper_agent/nodes.py`

```python
"""Interview helper agent nodes (skeleton)."""

from typing import Dict, Any
from .state import InterviewHelperState


def interview_prep_node(state: InterviewHelperState) -> Dict[str, Any]:
    """
    Interview preparation node (SKELETON).
    
    TODO: Implement:
    - Generate common interview questions for role
    - Provide tips and best practices
    - Conduct mock interviews
    - Evaluate answers
    """
    return {
        "response": "Interview preparation functionality coming soon!"
    }


def technical_help_node(state: InterviewHelperState) -> Dict[str, Any]:
    """
    Technical help node (SKELETON).
    
    TODO: Implement:
    - Answer coding questions
    - Explain programming concepts
    - Provide code examples
    - Debug code snippets
    """
    return {
        "response": "Technical help functionality coming soon!"
    }
```

### File: `src/interview_helper_agent/graph.py`

```python
"""Interview helper agent graph (skeleton)."""

from langgraph.graph import StateGraph, END
from .state import InterviewHelperState
from .nodes import interview_prep_node, technical_help_node


def create_interview_helper_graph():
    """Create interview helper graph."""
    workflow = StateGraph(InterviewHelperState)
    
    # Add nodes
    workflow.add_node("interview_prep", interview_prep_node)
    workflow.add_node("technical_help", technical_help_node)
    
    # Routing logic
    def route_question_type(state: InterviewHelperState) -> str:
        """Route based on question type."""
        qtype = state.get("question_type", "interview_prep")
        if qtype == "technical_help":
            return "technical_help"
        return "interview_prep"
    
    # Set entry point (conditional routing)
    workflow.set_entry_point("interview_prep")
    
    # Add edges
    workflow.add_edge("interview_prep", END)
    workflow.add_edge("technical_help", END)
    
    return workflow.compile()
```

---

## Future Implementation Roadmap

### Job Finder Agent - Full Implementation

**Planned workflow**:
```
START
  ↓
Parse User Profile → Extract skills, experience, preferences from resume or conversation
  ↓
Clarification → Ask missing info (location, salary, job type)
  ↓
Generate Search Queries → Create queries for each job board
  ↓
Multi-Source Search → Parallel scraping (LinkedIn, Naukri, Indeed)
  ↓
Aggregate Results → Combine all results
  ↓
Deduplicate → Remove duplicate jobs
  ↓
Rank by Relevance → Score jobs based on profile match
  ↓
Format Output → Return structured job list
  ↓
END
```

**Tools needed**:
- LinkedIn scraper (Playwright)
- Naukri scraper (BeautifulSoup)
- Indeed API client
- Web search fallback (Tavily/SerpAPI)
- Deduplication logic
- Relevance scoring algorithm

**State additions**:
```python
class JobFinderState(TypedDict):
    user_profile: Dict
    clarification_needed: bool
    search_queries: List[str]
    raw_results: List[Dict]  # From all sources
    deduplicated_results: List[Dict]
    ranked_results: List[Dict]
    response: str
```

---

### Resume Builder Agent - Full Implementation

**Planned workflow**:
```
START
  ↓
Parse Existing Resume → If user provides resume, extract info
  ↓
Collect User Details → Interactive Q&A for missing info
  ↓
Generate Resume Sections → Summary, experience, skills, education
  ↓
Format Resume → Create PDF/DOCX with professional template
  ↓
Store in Vector DB → Save for future reference
  ↓
Return Resume → Provide download link or display
  ↓
END
```

**Tools needed**:
- Resume parser (PyPDF2 + LLM extraction)
- Template engine (reportlab or docx for generation)
- PDF/DOCX formatter

**State additions**:
```python
class ResumeBuilderState(TypedDict):
    resume_text: Optional[str]
    extracted_info: Dict
    missing_fields: List[str]
    clarification_qa: List[Dict]
    generated_resume: Dict
    output_path: str
    response: str
```

---

### Interview Helper Agent - Full Implementation

**Planned workflow**:
```
START
  ↓
Route by Type → Interview prep OR Technical help
  ↓
[Interview Prep Path]
  Generate Questions → Based on role and company
  ↓
  Mock Interview → Ask questions, evaluate answers
  ↓
  Provide Feedback → Tips and improvements
  
[Technical Help Path]
  Answer Question → Provide explanation and code examples
  ↓
  Debug if Needed → Help fix code issues
  
Both paths → END
```

**Tools needed**:
- Question bank (interview questions by role)
- Code execution sandbox (for technical help)
- Answer evaluation (LLM-based scoring)

**State additions**:
```python
class InterviewHelperState(TypedDict):
    question_type: str
    target_role: Optional[str]
    company: Optional[str]
    questions_asked: List[str]
    user_answers: List[str]
    feedback: List[str]
    code_snippet: Optional[str]
    response: str
```

---

## How to Extend Skeleton Agents

When ready to implement full functionality:

### 1. Add detailed state fields
Replace minimal state with full state schema including all intermediate data.

### 2. Implement node logic
Replace placeholder functions with actual business logic:
- API calls
- Web scraping
- LLM interactions
- Data processing

### 3. Add more nodes
Break complex workflows into multiple nodes:
```python
workflow.add_node("parse_profile", parse_profile_node)
workflow.add_node("clarify", clarification_node)
workflow.add_node("search", search_node)
workflow.add_node("aggregate", aggregation_node)
workflow.add_node("rank", ranking_node)
```

### 4. Add conditional routing
Use `add_conditional_edges` for decision points:
```python
def should_clarify(state):
    if state["clarification_needed"]:
        return "clarify"
    return "search"

workflow.add_conditional_edges("parse_profile", should_clarify, {
    "clarify": "clarify",
    "search": "search"
})
```

### 5. Add error handling
Wrap node logic in try/except:
```python
def search_node(state):
    try:
        results = perform_search(state)
        return {"raw_results": results}
    except Exception as e:
        return {"error": str(e), "raw_results": []}
```

### 6. Add tests
Create tests for each node:
```python
def test_search_node():
    state = {"user_profile": {...}}
    result = search_node(state)
    assert "raw_results" in result
    assert len(result["raw_results"]) > 0
```

---

## Integration with Orchestrator

The orchestrator currently calls skeleton worker agents like this:

```python
# In src/orchestrator_agent/nodes.py

def job_finder_node(state: OrchestratorState):
    """Skeleton: returns placeholder."""
    return {"agent_response": "Coming soon!"}
```

When you implement the full job_finder_agent, update this to:

```python
from job_finder_agent.graph import create_job_finder_graph

def job_finder_node(state: OrchestratorState):
    """Call job finder agent."""
    # Extract relevant state for job finder
    job_finder_state = {
        "user_profile": extract_profile_from_conversation(state),
        "response": ""
    }
    
    # Run job finder graph
    job_finder_graph = create_job_finder_graph()
    result = job_finder_graph.invoke(job_finder_state)
    
    # Return response to orchestrator
    return {"agent_response": result["response"]}
```

---

## Summary

**Current state**: All worker agents are skeletons returning placeholder messages.

**When to implement**:
- **Job Finder**: Phase 4-6 (resume parsing, web scraping, ranking)
- **Resume Builder**: Phase 7-8 (document generation, templates)
- **Interview Helper**: Phase 9-10 (question bank, code execution)

**How to implement**: Follow the roadmap above - add state fields, implement nodes, add routing, test thoroughly.

---

This blueprint provides the foundation for all worker agents. Start with skeleton implementations, test the orchestrator routing, then gradually build out each agent's full functionality.
