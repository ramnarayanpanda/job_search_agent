# Phase 5, 6, 7: Infrastructure & Interview Prep Agent - Implementation Plan

**Date**: 2026-05-25  
**Status**: 📋 Ready for Implementation

---

## Overview

This document provides a high-level overview of the three-phase implementation plan for the Interview Prep Agent system, including its infrastructure dependencies.

### Architecture Pattern

```
Infrastructure Layer (Reusable):
├── Phase 5: Research Agent (Standalone - Used as Subgraph)
└── Phase 6: Summarization Agent (Standalone - Used via Handoff)

Worker Layer (Domain-Specific):
└── Phase 7: Interview Prep Agent
    ├── Uses Phase 5 as subgraph
    └── Uses Phase 6 via handoff
```

---

## Phase 5: Research Agent

**Type**: Infrastructure Agent (Subgraph)  
**Duration**: 2-3 days  
**Doc**: [phase_5_research_agent.md](./phase_5_research_agent.md)

### Purpose
Standalone research agent that can be embedded as a subgraph into any worker agent. Breaks down research queries, performs parallel web searches, and synthesizes findings.

### State
```python
class ResearchState(TypedDict):
    query: str                            # Research query
    sub_topics: List[str]                 # Broken down topics
    search_results: List[Dict[str, str]]  # {topic, result} pairs
    synthesized_summary: str              # Final output
    sources: List[str]                    # URLs/references
    research_successful: bool             # Success flag
```

### Tools
- Web Search (MCP tool or LLM fallback)
- LLM Provider (gpt-4o-mini for efficiency)
- ThreadPoolExecutor (5 parallel workers)

### Logic Flow
```
Entry → Break Down Topics → Parallel Web Search → Synthesize Results → END
```

### Key Features
- 3-5 focused sub-topics per query
- Parallel searches (5 concurrent workers)
- Graceful fallback if web search unavailable
- 15-40 second execution time
- Returns to parent agent automatically

### Usage
```python
# Used as subgraph
from src.agents.researcher.graph import create_research_agent

research_subgraph = create_research_agent()
parent_workflow.add_node("researcher", research_subgraph)
```

### Will Be Used By
- ✅ Phase 7: Interview Prep Agent
- 🔄 Phase 8: Resume Builder Agent (future)
- 🔄 Phase 9: Job Search Agent (future)

---

## Phase 6: Summarization Agent

**Type**: Infrastructure Agent (Handoff)  
**Duration**: 1-2 days  
**Doc**: [phase_6_summarization_agent.md](./phase_6_summarization_agent.md)

### Purpose
Standalone summarization agent called via handoff when conversations exceed 5k tokens. Compresses messages, stores chunks in ChromaDB, and returns summary to calling agent.

### State
```python
class SummarizationState(TypedDict):
    messages: List[BaseMessage]           # Messages to summarize
    user_id: str                          # User identifier
    session_id: str                       # Session identifier
    agent_name: str                       # Calling agent name
    summary_message: AIMessage            # Output summary
    stored: bool                          # Storage confirmation
    summary_token_count: int              # Summary token count
    handoff_to: str                       # Return target
```

### Tools
- LLM Provider (gpt-4o for quality)
- ChromaDB (via VectorDB)
- Token Counter (tiktoken)
- Chunking Utility (500 token chunks)

### Logic Flow
```
Entry → Validate → Generate Summary → Chunk Messages → Store in ChromaDB → Prepare Handoff → END
```

### Key Features
- High-quality summaries (150-300 words)
- Chunked storage in ChromaDB (~500 tokens/chunk)
- Agent-specific summarization prompts
- Metadata: user_id, session_id, agent_name, source_type
- 5-8 second execution time
- Hands control back to calling agent

### Usage
```python
# Called via handoff
def handoff_to_summarizer(state: ParentState):
    return {
        "handoff_to": "summarization_agent",
        "summarization_input": {
            "messages": state["messages"],
            "user_id": state["user_id"],
            "session_id": state["session_id"],
            "agent_name": "interview_prep"
        }
    }

def receive_summary(state: ParentState, summary_result: dict):
    state["messages"] = [summary_result["summary_message"]]
    state["token_count"] = summary_result["summary_token_count"]
```

### Will Be Used By
- ✅ Phase 7: Interview Prep Agent
- 🔄 Phase 8: Resume Builder Agent (future)
- 🔄 Phase 9: Job Search Agent (future)
- 🔄 Phase 10: Orchestrator Agent (future)

---

## Phase 7: Interview Prep Agent

**Type**: Worker Agent (Domain-Specific)  
**Duration**: 2-3 days  
**Doc**: [phase_7_interview_prep_agent.md](./phase_7_interview_prep_agent.md)  
**Dependencies**: Phase 5, Phase 6

### Purpose
First specialized worker agent that helps users prepare for technical interviews by answering questions, conducting research, and managing conversation context.

### State
```python
class InterviewPrepState(TypedDict):
    messages: List[BaseMessage]           # Conversation history
    user_id: str                          # User identifier
    session_id: str                       # Session identifier
    token_count: int                      # Current token count
    context_chunks: Optional[List[str]]   # Retrieved context
    research_query: Optional[str]         # Research request
    research_results: Optional[str]       # Research output
    routing_decision: str                 # Routing choice
    handoff_to: Optional[str]             # Handoff target
```

### Tools
- LLM Provider (gpt-4o)
- ChromaDB (context retrieval)
- Token Counter
- Phase 5: Research Agent (subgraph)
- Phase 6: Summarization Agent (handoff)

### Logic Flow
```
Entry
  ↓
Check Token Threshold
  ↓
(>5k?) ──YES──> Handoff to Summarization (Phase 6) → Receive Summary
  ↓
 NO
  ↓
Retrieve Context (ChromaDB)
  ↓
Answer Technical Question
  ↓
Classify Routing
  ├──> "research" → Prepare Research → Research Subgraph (Phase 5) → Answer with Results
  ├──> "continue" → Answer (loop)
  └──> "route_to_orchestrator" → Route Out → END
```

### Key Features
- Answer technical interview questions
- Research mode via Phase 5 (subgraph integration)
- Auto-summarization via Phase 6 (handoff integration)
- Context retrieval from past conversations
- Intelligent routing (technical/research/non-technical)
- Conversational memory management

### Integration Pattern
```python
from src.agents.researcher.graph import create_research_agent
from src.agents.summarization.graph import create_summarization_agent

def create_interview_prep_agent():
    workflow = StateGraph(InterviewPrepState)
    
    # Embed Phase 5 as subgraph
    research_subgraph = create_research_agent()
    workflow.add_node("researcher", research_subgraph)
    
    # Phase 6 called via handoff (external)
    workflow.add_node("handoff_summarizer", handoff_to_summarizer)
    workflow.add_node("receive_summary", receive_summary)
    
    # ... rest of nodes and edges
    
    return workflow.compile()
```

---

## Implementation Order

### Prerequisites (Already Complete)
- ✅ Phase 1: LLM Setup
- 🔄 Phase 2: Database Setup (implement if not done)
- ✅ Phase 3: Document Parser
- ✅ Phase 4: Job Scraper

### New Implementation (Sequential)

#### Week 1: Infrastructure Agents

**Phase 5: Research Agent (Days 1-3)**
- Day 1: Core structure, state definition, topic breakdown node
- Day 2: Parallel web search node, synthesis node, graph assembly
- Day 3: Testing, web search fallback, performance tuning

**Phase 6: Summarization Agent (Days 3-4)**
- Day 3: Core structure, state definition, summarization node
- Day 4: ChromaDB storage node, handoff mechanism, testing

#### Week 2: Worker Agent

**Phase 7: Interview Prep Agent (Days 5-7)**
- Day 5: Core structure, state definition, answer & classify nodes
- Day 6: Integrate Phase 5 (research subgraph), integrate Phase 6 (summarization handoff)
- Day 7: Context retrieval, routing logic, end-to-end testing

---

## Dependencies Graph

```
Phase 1 (LLM Setup)
    ↓
    ├──> Phase 5 (Research Agent)
    │        └──> Phase 7 (Interview Prep)
    │
    └──> Phase 6 (Summarization Agent)
             └──> Phase 7 (Interview Prep)

Phase 2 (Database Setup)
    └──> Phase 6 (Summarization Agent)
             └──> Phase 7 (Interview Prep)
```

---

## Testing Strategy

### Unit Tests
- Phase 5: Topic breakdown, parallel search, synthesis
- Phase 6: Validation, summarization, chunking, storage
- Phase 7: Token management, routing, integration

### Integration Tests
- Phase 5 + Phase 7: Research subgraph integration
- Phase 6 + Phase 7: Summarization handoff integration
- Phase 7 full flow: Q&A → Research → Summarization → Context Retrieval

### End-to-End Tests
- User asks technical question → Interview Prep answers
- User asks "What's new in X?" → Research triggered → Results presented
- Conversation exceeds 5k tokens → Auto-summarization → Context compressed
- Long conversation → Context retrieval → Continuity maintained

---

## Success Criteria

### Phase 5: Research Agent ✅
- Breaks down query into 3-5 sub-topics
- Parallel web searches complete within 30 seconds
- Synthesis produces coherent 500-word summary
- Works as subgraph in Phase 7

### Phase 6: Summarization Agent ✅
- Summarizes conversations into 150-300 words
- Chunks and stores in ChromaDB with correct metadata
- Completes within 10 seconds
- Returns summary to calling agent via handoff

### Phase 7: Interview Prep Agent ✅
- Answers technical questions accurately
- Triggers research mode on user request
- Auto-summarizes at 5k token threshold
- Routes non-technical questions to orchestrator
- Maintains context across sessions

---

## File Structure

```
src/agents/
├── researcher/                    # Phase 5
│   ├── __init__.py
│   ├── state.py
│   ├── nodes.py
│   ├── graph.py
│   └── utils.py
│
├── summarization/                 # Phase 6
│   ├── __init__.py
│   ├── state.py
│   ├── nodes.py
│   ├── graph.py
│   └── utils.py
│
└── interview_prep/                # Phase 7
    ├── __init__.py
    ├── state.py
    ├── nodes.py
    ├── graph.py
    └── utils.py

tests/
├── test_researcher.py
├── test_summarization.py
├── test_interview_prep.py
└── integration/
    ├── test_research_integration.py
    ├── test_summarization_integration.py
    └── test_interview_prep_full_flow.py
```

---

## Configuration

### config/settings.yaml

```yaml
agents:
  # Phase 5: Research Agent
  researcher:
    model: "gpt-4o-mini"
    temperature: 0.5
    max_tokens: 2000
    max_topics: 5
    search_timeout: 30
    parallel_workers: 5
  
  # Phase 6: Summarization Agent
  summarization:
    model: "gpt-4o"
    temperature: 0.3
    max_tokens: 1000
    chunk_size: 500
  
  # Phase 7: Interview Prep Agent
  interview_prep:
    model: "gpt-4o"
    temperature: 0.7
    max_tokens: 2000
    token_threshold: 5000
    retrieve_context: true
    research_enabled: true
```

### config/prompts.yaml

```yaml
# Phase 5 prompts
researcher:
  topic_breakdown_prompt: |
    Break down the following research query...
  synthesis_prompt: |
    Synthesize the following research findings...

# Phase 6 prompts
summarization:
  default_summarization_prompt: |
    Summarize the following conversation...
  interview_prep_summarization_prompt: |
    Summarize this technical interview conversation...

# Phase 7 prompts
interview_prep:
  system_prompt: |
    You are an expert technical interview coach...
  classification_prompt: |
    Classify the following user message...
```

---

## Next Steps After Phase 7

1. **Phase 8: Resume Builder Agent**
   - Uses Research Agent (Phase 5) for industry trends
   - Uses Summarization Agent (Phase 6) for long resume discussions
   - Similar architecture to Interview Prep

2. **Phase 9: Job Search Agent**
   - Uses Research Agent (Phase 5) for company research
   - Uses Summarization Agent (Phase 6) for conversation management
   - Integrates with Phase 4 Job Scraper

3. **Phase 10: Orchestrator Agent**
   - Routes between Interview Prep, Resume Builder, Job Search
   - Uses Summarization Agent (Phase 6) for orchestrator-level context
   - Manages login, authentication, session state

---

## Key Architectural Decisions

### 1. Why Separate Infrastructure Agents?

**Problem**: All worker agents need research and summarization  
**Solution**: Build once, reuse everywhere via subgraph/handoff  
**Benefit**: DRY principle, single source of truth, easy maintenance

### 2. Why Subgraph for Research?

**Pattern**: Research is integrated functionality within a task  
**Behavior**: Executes, returns results, parent continues  
**Analogy**: "Use this tool" not "Hand off to someone else"

### 3. Why Handoff for Summarization?

**Pattern**: Summarization is a service task that interrupts flow  
**Behavior**: Temporary delegation, returns control after completion  
**Analogy**: "Do this for me then come back" not "Merge into my workflow"

### 4. Why Interview Prep First?

**Simplest**: Clear input/output, well-defined scope  
**Validation**: Tests infrastructure agents (Phase 5 & 6) thoroughly  
**Foundation**: Patterns reused in Resume Builder and Job Search agents

---

## Risks & Mitigations

| Risk | Mitigation |
|------|-----------|
| Web search unavailable | LLM fallback with current date context |
| ChromaDB storage failure | Flag stored=False, retry mechanism |
| Phase 5/6 not ready | Phase 7 waits, sequential implementation |
| State flow complexity | Detailed state documentation, integration tests |
| Token counting drift | Regular validation against tiktoken |

---

## Performance Expectations

| Component | Target | Max |
|-----------|--------|-----|
| Research Agent (Phase 5) | 15-30s | 40s |
| Summarization Agent (Phase 6) | 5-8s | 10s |
| Interview Prep Answer | 2-5s | 8s |
| Interview Prep + Research | 20-35s | 50s |
| Interview Prep + Summarization | 10-15s | 20s |

---

## Resources

- [LangGraph Documentation](https://langchain-ai.github.io/langgraph/)
- [Phase 5: Research Agent](./phase_5_research_agent.md)
- [Phase 6: Summarization Agent](./phase_6_summarization_agent.md)
- [Phase 7: Interview Prep Agent](./phase_7_interview_prep_agent.md)

---

**Status**: All 3 phases documented and ready for implementation ✅  
**Implementation Start**: When Phase 2 (Database) is complete  
**Estimated Completion**: 7 days (1 week) for all 3 phases
