# Phase 7: Interview Prep Agent - Implementation Guide

**Goal**: Build an intelligent interview preparation agent with research capabilities using LangGraph

**Duration**: 2-3 days

**Status**: 📋 Ready for Implementation

**Type**: Worker Agent (Domain-Specific)

**Dependencies**: Phase 5 (Research Agent), Phase 6 (Summarization Agent)

---

## Context

The Interview Prep Agent is the **first specialized worker agent** in the multi-agent job search system. It helps users:
- Answer technical interview questions with detailed explanations
- Research latest trends and technologies on-demand (via Phase 5 Research Agent)
- Handle follow-up questions and clarifications
- Automatically compress conversation context when exceeding 5k tokens (via Phase 6 Summarization Agent)

This agent operates as a node in the larger orchestrator graph and can route non-technical questions back to the orchestrator for proper handling.

**Architectural Pattern**:
- **Uses Research Agent** (Phase 5) as **subgraph** for in-depth topic research
- **Uses Summarization Agent** (Phase 6) via **handoff** for conversation compression
- **Routes to Orchestrator** for non-technical questions (resume, job search)

---

## Architecture Overview

### High-Level Flow

```
Orchestrator Graph
    ↓
Interview Prep Agent (Main Graph)
    ├── Token Management Node
    │   └── (if >5k tokens) → Handoff to Summarization Agent (Phase 6) → Return
    ├── Answer Technical Question Node
    ├── Routing Decision Node
    │   ├── Research Request → Research Agent Subgraph (Phase 5) → Answer
    │   ├── Technical Followup → Answer
    │   └── Non-Technical → Route to Orchestrator
    └── END
```

### Agent Dependencies

**Phase 5: Research Agent (Subgraph)**
- Embedded as subgraph node `"researcher"`
- Triggered when user asks research questions
- Returns synthesized research summary
- See [Phase 5 Documentation](./phase_5_research_agent.md)

**Phase 6: Summarization Agent (Handoff)**
- Called via handoff when token_count > 5k
- Returns compressed summary
- Stores chunks in ChromaDB
- See [Phase 6 Documentation](./phase_6_summarization_agent.md)

---

## State Definition

### InterviewPrepState (TypedDict)

```python
from typing import TypedDict, List, Optional
from langchain_core.messages import BaseMessage

class InterviewPrepState(TypedDict):
    # INPUT/CORE
    messages: List[BaseMessage]
    """
    Conversation history
    Example: [HumanMessage("Explain closures"), AIMessage("Closures are...")]
    Use case: Track conversation flow, provide context to LLM
    """
    
    user_id: str
    """
    User identifier
    Example: "user_123"
    Use case: ChromaDB filtering, session tracking
    """
    
    session_id: str
    """
    Session identifier
    Example: "session_456"
    Use case: Group related conversations
    """
    
    # TOKEN MANAGEMENT
    token_count: int
    """
    Current conversation token count
    Example: 5234
    Use case: Trigger summarization at 5k threshold
    """
    
    # CONTEXT RETRIEVAL
    context_chunks: Optional[List[str]]
    """
    Retrieved context from past conversations (ChromaDB)
    Example: ["Previous discussion: User asked about promises...", ...]
    Use case: Provide continuity across sessions
    """
    
    # RESEARCH INTEGRATION (Phase 5)
    research_query: Optional[str]
    """
    Research request extracted from user message
    Example: "What's new in React 19?"
    Use case: Input to Research Agent subgraph
    """
    
    research_results: Optional[str]
    """
    Synthesized research summary from Research Agent
    Example: "React 19 introduces server components, new hooks..."
    Use case: Include in answer to user
    """
    
    # ROUTING
    routing_decision: str
    """
    Next action: "continue" | "research" | "route_to_orchestrator"
    Example: "research"
    Use case: Conditional edge routing
    """
    
    # HANDOFF (to Summarization Agent or Orchestrator)
    handoff_to: Optional[str]
    """
    Target agent for handoff
    Example: "summarization_agent" | "orchestrator_agent"
    Use case: Control flow handoff
    """
```

---

## Tools Used

### 1. **LLM Provider (via LLMFactory)**

**Purpose**: Answer technical questions, classify routing

**Configuration**:
```yaml
agents:
  interview_prep:
    model: "gpt-4o"
    temperature: 0.7
    max_tokens: 2000
```

### 2. **ChromaDB (via VectorDB)**

**Purpose**: Retrieve past conversation context

**Usage**:
```python
from src.db_utils.vector_db import VectorDB

vector_db = VectorDB(config)
context = vector_db.retrieve(
    query=state["messages"][-1].content,
    metadata_filter={"user_id": user_id, "agent_name": "interview_prep"}
)
```

### 3. **Token Counter**

**Purpose**: Monitor conversation length

**Usage**:
```python
from src.utils.token_counter import count_message_tokens

token_count = count_message_tokens(state["messages"])
```

### 4. **Research Agent (Phase 5) - Subgraph**

**Purpose**: Conduct in-depth research on technical topics

**Integration**: Embedded as subgraph node

### 5. **Summarization Agent (Phase 6) - Handoff**

**Purpose**: Compress conversation when >5k tokens

**Integration**: Called via handoff mechanism

---

## Logic Flow

### Graph Structure

```
Entry Point
    ↓
[check_token_threshold]
    ↓
  (>5k?) ──YES──> [handoff_to_summarizer] → (Summarization Agent) → [receive_summary]
    ↓                                                                        ↓
   NO                                                                        ↓
    ↓ ←──────────────────────────────────────────────────────────────────────
    ↓
[retrieve_context] (optional)
    ↓
[answer_technical_question]
    ↓
[classify_routing]
    ↓
    ├──> "research" → [prepare_research] → [researcher_subgraph] → [answer with results]
    ├──> "continue" → [answer_technical_question] (loop)
    └──> "route_to_orchestrator" → [route_out] → END
```

---

## Component Specifications

### 1. Main Interview Prep Graph

**File**: `src/agents/interview_prep/graph.py`

**Nodes**:

#### **Node 1: check_token_threshold**

**Input**: `state["messages"]`

**Logic**:
1. Count tokens using `count_message_tokens(state["messages"])`
2. Update `state["token_count"]`
3. If token_count > 5000: route to handoff_to_summarizer
4. Else: proceed to retrieve_context

**Returns**: Updated state with `token_count`

---

#### **Node 2: handoff_to_summarizer**

**Input**: `state["messages"]`, `state["user_id"]`, `state["session_id"]`

**Logic**:
1. Prepare handoff to Summarization Agent (Phase 6)
2. Set `state["handoff_to"] = "summarization_agent"`
3. Package state for summarization:
   ```python
   {
       "messages": state["messages"],
       "user_id": state["user_id"],
       "session_id": state["session_id"],
       "agent_name": "interview_prep",
       "source_type": "message"
   }
   ```

**Handoff**: Control transfers to Summarization Agent

---

#### **Node 3: receive_summary**

**Input**: Summary result from Summarization Agent

**Logic**:
1. Receive `summary_message` (AIMessage) from Summarization Agent
2. Replace `state["messages"]` with `[summary_message]`
3. Update `state["token_count"]` to summary token count
4. Verify `stored = True` (chunks saved in ChromaDB)

**Returns**: Updated state with compressed conversation

---

#### **Node 4: retrieve_context** (Optional)

**Input**: `state["messages"][-1]` (latest user message)

**Logic**:
1. Check if context retrieval enabled in config
2. Semantic search in ChromaDB with metadata filter:
   ```python
   filter = {
       "user_id": state["user_id"],
       "agent_name": "interview_prep",
       "source_type": "message"
   }
   ```
3. Retrieve top-k relevant chunks (k=5)
4. Add to `state["context_chunks"]`

**Use Case**: Provide continuity when user references past discussions

---

#### **Node 5: answer_technical_question**

**Input**: `state["messages"]`, `state["context_chunks"]`, `state["research_results"]`

**Logic**:
1. Build prompt with system message, context chunks (if any), research results (if any), and conversation
2. Call LLM via `LLMFactory.create_provider("interview_prep")`
3. LLM generates technical answer
4. Append AIMessage to `state["messages"]`

**Prompt Structure**:
```python
prompt = [
    SystemMessage("You are a technical interview coach..."),
    # Include context if available
    *[HumanMessage(f"[Context]: {chunk}") for chunk in state.get("context_chunks", [])],
    # Include research results if available
    *[AIMessage(f"[Research]: {state['research_results']}")] if state.get("research_results") else [],
    # Current conversation
    *state["messages"]
]
```

**Returns**: Updated state with AI response

---

#### **Node 6: classify_routing**

**Input**: `state["messages"][-1]` (latest user message)

**Logic**:
1. Use LLM with classification prompt
2. Classify into: "technical_followup" | "research_request" | "non_technical"
3. Set `state["routing_decision"]`

**Classification Prompt**:
```
Classify: "{user_message}"
Categories:
- "continue": Technical followup or clarification
- "research": "What's new in X?", "latest trends", research requests
- "route_to_orchestrator": Resume, job search, non-technical

Respond with ONLY the category.
```

**Returns**: Updated state with routing decision

---

#### **Node 7: prepare_research**

**Input**: `state["messages"][-1]`

**Logic**:
1. Extract research query from user message
2. Set `state["research_query"]`
3. Prepare input for Research Agent subgraph

**Example**:
```python
# User: "What's new in Python 3.12?"
state["research_query"] = "What's new in Python 3.12?"
```

**Returns**: State ready for Research Agent

---

#### **Node 8: researcher_subgraph**

**Type**: Subgraph node (Phase 5 Research Agent)

**Input**: `state["research_query"]`

**Logic**:
- Research Agent (Phase 5) executes:
  1. Break down query into sub-topics
  2. Parallel web searches
  3. Synthesize results
- Returns `synthesized_summary` and `sources`

**Output**: 
```python
state["research_results"] = research_agent_output["synthesized_summary"]
state["research_sources"] = research_agent_output["sources"]
```

**Integration**:
```python
from src.agents.researcher.graph import create_research_agent

research_subgraph = create_research_agent()
workflow.add_node("researcher", research_subgraph)
```

---

#### **Node 9: route_to_orchestrator**

**Input**: `state["messages"]`, routing context

**Logic**:
1. Prepare handoff to orchestrator
2. Add context message: "Routing to appropriate agent for {topic}"
3. Set `state["handoff_to"] = "orchestrator_agent"`

**Returns**: Control transfers to Orchestrator

---

### 2. Graph Implementation

```python
from langgraph.graph import StateGraph, END
from src.agents.researcher.graph import create_research_agent  # Phase 5

def create_interview_prep_agent():
    workflow = StateGraph(InterviewPrepState)
    
    # Initialize Research Agent subgraph (Phase 5)
    research_subgraph = create_research_agent()
    
    # Add nodes
    workflow.add_node("check_tokens", check_token_threshold)
    workflow.add_node("handoff_summarizer", handoff_to_summarizer)
    workflow.add_node("receive_summary", receive_summary)
    workflow.add_node("retrieve_context", retrieve_context)
    workflow.add_node("answer", answer_technical_question)
    workflow.add_node("classify", classify_routing)
    workflow.add_node("prepare_research", prepare_research)
    workflow.add_node("researcher", research_subgraph)  # Phase 5 subgraph
    workflow.add_node("route_out", route_to_orchestrator)
    
    # Entry point
    workflow.set_entry_point("check_tokens")
    
    # Conditional: check if summarization needed
    workflow.add_conditional_edges(
        "check_tokens",
        lambda state: "handoff_summarizer" if state["token_count"] > 5000 else "retrieve_context",
        {
            "handoff_summarizer": "handoff_summarizer",
            "retrieve_context": "retrieve_context"
        }
    )
    
    # Note: handoff_summarizer triggers Phase 6 Summarization Agent
    # Control returns to receive_summary node after summarization completes
    workflow.add_edge("receive_summary", "retrieve_context")
    
    # After context retrieval, proceed to answer
    workflow.add_edge("retrieve_context", "answer")
    
    # After answering, classify next action
    workflow.add_edge("answer", "classify")
    
    # Conditional: route based on classification
    workflow.add_conditional_edges(
        "classify",
        lambda state: state["routing_decision"],
        {
            "continue": "answer",              # Loop back for follow-up
            "research": "prepare_research",    # Prepare then trigger Phase 5
            "route_to_orchestrator": "route_out"
        }
    )
    
    # Research flow: prepare → subgraph → answer with results
    workflow.add_edge("prepare_research", "researcher")
    workflow.add_edge("researcher", "answer")
    
    # Exit point
    workflow.add_edge("route_out", END)
    
    return workflow.compile()
```

**Key Integration Points**:
- **Phase 5 (Research Agent)**: Embedded as subgraph node `"researcher"`
- **Phase 6 (Summarization Agent)**: Called via handoff when token_count > 5k

---

## Configuration

**File**: `src/agents/interview_prep/researcher/graph.py`

**Purpose**: Conduct in-depth research on technical topics by breaking down the query, performing parallel web searches, and synthesizing results.

**Nodes**:

1. **`break_down_topics`**
   - Input: `state["query"]` (research request from parent)
   - Use LLM to break research query into 3-5 focused sub-topics
   - Example: 
     - Query: "What's new in React 19?"
     - Sub-topics: ["React 19 new features", "React 19 performance improvements", "React 19 breaking changes", "React 19 server components", "React 19 hooks"]
   - Set `sub_topics` in state

2. **`parallel_web_search`**
   - For each sub-topic in `state["sub_topics"]`:
     - Call web search API/tool in parallel
     - Each search returns summarized findings
   - Store results in `search_results` as:
     ```python
     [
         {"topic": "React 19 new features", "result": "..."},
         {"topic": "React 19 performance", "result": "..."},
         ...
     ]
     ```
   - **Implementation**: Use ThreadPoolExecutor or LangGraph parallel execution
   - **Fallback**: If web search MCP tool unavailable, use LLM knowledge with timestamp context

3. **`synthesize_results`**
   - Combine all search results from `state["search_results"]`
   - Use LLM to create coherent summary
   - Include sources/links if available
   - Set `synthesized_summary` in state
   - This summary flows back to parent Interview Prep Agent

**Graph Structure**:

```python
researcher_workflow = StateGraph(ResearchState)

researcher_workflow.add_node("breakdown", break_down_topics)
researcher_workflow.add_node("search", parallel_web_search)
researcher_workflow.add_node("synthesize", synthesize_results)

researcher_workflow.set_entry_point("breakdown")
researcher_workflow.add_edge("breakdown", "search")
researcher_workflow.add_edge("search", "synthesize")
researcher_workflow.add_edge("synthesize", END)

researcher_subgraph = researcher_workflow.compile()
```

**State Flow to Parent**:

The `synthesized_summary` from research subgraph automatically flows back to parent via shared state keys. Parent Interview Prep Agent receives it and includes it in the next answer.

---

## Integration Points

### 1. LLM Provider Integration

**Usage in nodes**:
```python
from src.llm.llm_factory import LLMFactory

# In node function
config = load_config()
llm_provider = LLMFactory.create_provider(
    agent_name="interview_prep",
    config=config
)

response = llm_provider.invoke(state["messages"])
```

### 2. ChromaDB Message Storage

**When to trigger**: After `check_token_threshold` detects >5k tokens

**Storage flow**:
```python
from src.db_utils.vector_db import VectorDB
from src.utils.chunk_utils import chunk_messages
from src.utils.token_counter import count_message_tokens

# 1. Count tokens
token_count = count_message_tokens(state["messages"])

# 2. If threshold exceeded
if token_count > 5000:
    # 3. Generate summary
    summary = llm_provider.invoke([
        SystemMessage("Summarize this conversation concisely"),
        *state["messages"]
    ])
    
    # 4. Chunk messages
    chunks = chunk_messages(state["messages"], chunk_size=500)
    
    # 5. Store chunks
    vector_db = VectorDB(config)
    vector_db.store_message_chunks(
        user_id=state["user_id"],
        session_id=state["session_id"],
        messages=chunks,
        agent_name="interview_prep",
        summary_heading="Technical Interview Q&A"
    )
    
    # 6. Clear conversation, keep summary
    state["messages"] = [summary]
    state["token_count"] = count_message_tokens([summary])
```

### 3. Context Retrieval

**When to trigger**: Optionally at start of conversation or when user references past topics

**Retrieval flow**:
```python
from src.db_utils.vector_db import VectorDB

vector_db = VectorDB(config)
retrieved_chunks = vector_db.retrieve(
    query=state["messages"][-1].content,  # Latest user message
    top_k=5,
    metadata_filter={
        "user_id": state["user_id"],
        "agent_name": "interview_prep",
        "source_type": "message"
    }
)

# Add to state for context
state["context_chunks"] = [chunk["content"] for chunk in retrieved_chunks]
```

---

## Configuration

### Settings File

**File**: `config/settings.yaml`

Add interview prep agent configuration:

```yaml
agents:
  interview_prep:
    model: "gpt-4o"           # Or use Chomsky model
    temperature: 0.7
    max_tokens: 2000
    token_threshold: 5000      # When to trigger Phase 6 Summarization Agent
    retrieve_context: true     # Enable context retrieval from ChromaDB
    research_enabled: true     # Enable Phase 5 Research Agent subgraph

# Note: Phase 5 (researcher) and Phase 6 (summarization) have their own config sections
# See phase_5_research_agent.md and phase_6_summarization_agent.md
```

### Prompts File

**File**: `config/prompts.yaml`

Add prompts:

```yaml
interview_prep:
  system_prompt: |
    You are an expert technical interview coach. Help users prepare for technical interviews by:
    - Answering technical questions clearly and accurately
    - Providing examples and analogies when helpful
    - Explaining concepts at appropriate depth
    - Supporting follow-up questions and clarifications
    
    If the user asks about resume building or job searching, politely indicate you'll route them to the appropriate agent.
  
  classification_prompt: |
    Classify the following user message into ONE category:
    - "technical_followup": Technical question or clarification about interview topics
    - "research_request": Request to research latest trends, technologies, or "what's new" questions
    - "non_technical": Questions about resume, job search, or unrelated topics
    
    User message: {user_message}
    
    Respond with ONLY the category name.
  
  summarization_prompt: |
    Summarize the following technical interview conversation concisely.
    Focus on key questions asked and main concepts discussed.
    Keep it under 200 words.

researcher:
  topic_breakdown_prompt: |
    Break down the following research query into 3-5 focused sub-topics that can be searched independently.
    Each sub-topic should be a specific, searchable question or keyword phrase.
    
    Research query: {query}
    
    Return as JSON array: ["topic1", "topic2", ...]
  
  synthesis_prompt: |
    Synthesize the following research findings into a coherent summary.
    Include key insights, latest developments, and sources if available.
    Make it informative but concise (under 500 words).
    
    Research findings: {findings}
```

---

## File Structure

```
src/agents/interview_prep/
├── __init__.py
├── state.py                    # InterviewPrepState, ResearchState TypedDict
├── nodes.py                    # All main graph node functions
├── graph.py                    # Main StateGraph setup
├── researcher/
│   ├── __init__.py
│   ├── state.py               # ResearchState (can import from parent)
│   ├── nodes.py               # breakdown, search, synthesize nodes
│   └── graph.py               # Research subgraph
└── utils.py                    # Helper functions (token counting, etc.)

config/
├── settings.yaml               # Updated with interview_prep settings
└── prompts.yaml                # Updated with interview_prep prompts
```

---

## Dependencies

### New Dependencies to Add

**File**: `requirements.txt`

```txt
# Existing dependencies...
langgraph>=0.2.0               # For StateGraph, subgraphs
langchain-core>=0.3.0          # For message types
```

**Note**: Web search functionality depends on:
- MCP tools (if available in environment)
- OR fallback to LLM knowledge with current date context

---

## Testing Strategy

### Unit Tests

**File**: `tests/test_interview_prep_agent.py`

Test cases:
1. **Token threshold detection**: Verify >5k tokens triggers summarization
2. **Message storage**: Verify chunks stored with correct metadata
3. **Context retrieval**: Verify semantic search returns relevant chunks
4. **Routing classification**: Test LLM correctly classifies message types
5. **Research subgraph**: 
   - Topic breakdown generates 3-5 topics
   - Parallel search returns results for each topic
   - Synthesis combines results coherently

### Integration Tests

**File**: `tests/integration/test_interview_prep_flow.py`

Test scenarios:
1. **Technical Q&A flow**: User asks question → agent answers → follow-up → agent answers
2. **Research flow**: User asks "What's new in X?" → subgraph triggers → results returned → agent presents
3. **Storage flow**: Conversation exceeds 5k tokens → auto-summarize → store → verify retrieval
4. **Routing flow**: User asks about resume → agent routes to orchestrator

### Manual Testing Checklist

- [ ] Ask a technical question (e.g., "Explain closures in JavaScript")
- [ ] Ask follow-up question
- [ ] Trigger research mode ("What's new in React?")
- [ ] Verify research results include multiple aspects
- [ ] Have a long conversation (>5k tokens)
- [ ] Verify auto-summarization and storage
- [ ] Start new session, verify context retrieval
- [ ] Ask non-technical question (e.g., "Help me build my resume")
- [ ] Verify routing back to orchestrator

---

## Verification & Success Criteria

### Functional Requirements

✅ **Core Q&A**:
- Agent answers technical questions accurately
- Supports follow-up questions and clarifications
- Maintains conversation context

✅ **Research Capability**:
- Detects research requests ("what's new", "latest trends")
- Breaks down query into sub-topics
- Performs parallel web searches
- Synthesizes results into coherent summary
- Results flow back to parent agent

✅ **Token Management**:
- Monitors token count in real-time
- Triggers summarization at 5k token threshold
- Stores chunked messages in ChromaDB with correct metadata
- Retrieves relevant context when needed

✅ **Routing**:
- Correctly classifies technical vs non-technical questions
- Routes non-technical questions to orchestrator
- Maintains state during routing

### Non-Functional Requirements

✅ **Performance**:
- Answer latency <5 seconds for simple questions
- Research mode completes within 30 seconds (parallel searches)
- Context retrieval latency <2 seconds

✅ **Reliability**:
- Handles LLM API failures gracefully (retry logic from Phase 1)
- Handles missing web search tools (fallback to LLM knowledge)
- State persists correctly between graph transitions

✅ **Maintainability**:
- Clean separation between main graph and subgraph
- Reusable node functions
- Configuration-driven prompts and settings

---

## Future Enhancements (Not in Scope)

These improvements are documented for future phases but NOT to be implemented now:

1. **Practice Mode**: Agent generates interview questions and evaluates answers
2. **Code Execution**: Safe execution of Python/JS snippets for coding questions
3. **Difficulty Levels**: Adjust answer complexity (beginner/intermediate/advanced)
4. **Resource Linking**: Include official documentation links in answers
5. **Multi-turn Reasoning**: For complex questions requiring step-by-step breakdown
6. **Performance Analytics**: Track question types, response times, user satisfaction

---

## Implementation Checklist

### Phase 5A: Main Graph Setup (Day 1-2)

- [ ] Install langgraph dependency
- [ ] Create file structure (`src/agents/interview_prep/`)
- [ ] Define `InterviewPrepState` in `state.py`
- [ ] Implement `check_token_threshold` node
- [ ] Implement `answer_technical_question` node
- [ ] Implement `classify_routing` node
- [ ] Implement `summarize_and_store` node
- [ ] Implement `route_to_orchestrator` node
- [ ] Build main graph in `graph.py`
- [ ] Add prompts to `config/prompts.yaml`
- [ ] Add settings to `config/settings.yaml`
- [ ] Write unit tests
- [ ] Manual testing of Q&A flow

### Phase 5B: Research Subgraph (Day 2-3)

- [ ] Create `researcher/` subdirectory
- [ ] Define `ResearchState` in `researcher/state.py`
- [ ] Implement `break_down_topics` node
- [ ] Implement `parallel_web_search` node (with fallback)
- [ ] Implement `synthesize_results` node
- [ ] Build research subgraph in `researcher/graph.py`
- [ ] Integrate subgraph as node in main graph
- [ ] Add researcher prompts to `config/prompts.yaml`
- [ ] Add researcher settings to `config/settings.yaml`
- [ ] Write unit tests for subgraph
- [ ] Manual testing of research flow

### Phase 5C: Integration & Testing (Day 3-4)

- [ ] Test state flow: subgraph → parent → orchestrator
- [ ] Test ChromaDB integration (storage + retrieval)
- [ ] Test token threshold triggering
- [ ] Integration tests
- [ ] End-to-end manual testing
- [ ] Performance testing (latency measurements)
- [ ] Documentation review
- [ ] Code review and cleanup

---

## Notes

1. **Subgraph Implementation**: Using "Add a subgraph as a node" approach for cleaner state management
2. **Parallel Searches**: Research subgraph performs parallel web searches using ThreadPoolExecutor or LangGraph's built-in parallelization
3. **State Flow**: Research results automatically flow back to parent Interview Prep Agent via shared state
4. **Orchestrator Integration**: Parent orchestrator consumes Interview Prep Agent's state for routing decisions
5. **Web Search**: Graceful fallback to LLM knowledge if web search tools unavailable
6. **Token Counting**: Uses `tiktoken` via existing `src/utils/token_counter.py`
7. **Message Format**: LangChain message objects (HumanMessage, AIMessage) throughout for consistency with Phase 1

---

## Related Documentation

### Dependencies
- **[Phase 5: Research Agent](./phase_5_research_agent.md)** - Research subgraph (REQUIRED)
- **[Phase 6: Summarization Agent](./phase_6_summarization_agent.md)** - Summarization via handoff (REQUIRED)

### Foundation
- [Phase 1: LLM Setup](./phase_1_llm_setup.md) - LLM provider integration
- [Phase 2: Database Setup](./phase_2_database_setup.md) - ChromaDB message storage
- [Phase 3: Document Parser](./PHASE3_PARSER_IMPLEMENTATION.md) - Resume parsing
- [Phase 4: Job Scraper](./PHASE4_SCRAPER_SUMMARY.md) - Job search

### Integration
- [Phase 8: Orchestrator Agent](./phase_8_orchestrator_agent.md) - Parent orchestrator (future)

---

**Last Updated**: 2026-05-25  
**Author**: Claude Code  
**Status**: Ready for Implementation ✅  
**Implementation Order**: Phase 5 → Phase 6 → Phase 7
