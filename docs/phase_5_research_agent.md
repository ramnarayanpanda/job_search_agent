# Phase 5: Research Agent - Implementation Guide

**Goal**: Build a standalone research agent that conducts in-depth research on any topic through parallel web searches

**Duration**: 2-3 days

**Status**: 📋 Ready for Implementation

**Type**: Infrastructure Agent (Used as Subgraph)

---

## Context

The Research Agent is a **reusable infrastructure agent** that can be embedded as a subgraph into any worker agent (Interview Prep, Resume Builder, Job Search, etc.). It breaks down research queries into focused sub-topics, performs parallel web searches, and synthesizes findings into a coherent summary.

**Key Design Principle**: This agent is **always used as a subgraph**, never called directly by users. It returns its results to the parent agent that invoked it.

---

## State Definition

### ResearchState (TypedDict)

```python
from typing import TypedDict, List, Dict, Optional

class ResearchState(TypedDict):
    # INPUT from parent agent
    query: str
    """
    Original research query from parent agent
    Example: "What's new in React 19?"
    Use case: Starting point for topic breakdown
    """
    
    max_topics: Optional[int]
    """
    Maximum number of sub-topics to create (default: 5)
    Example: 3, 5, 7
    Use case: Control breadth of research
    """
    
    search_timeout: Optional[int]
    """
    Timeout per web search in seconds (default: 30)
    Example: 20, 30, 60
    Use case: Prevent hanging on slow searches
    """
    
    # INTERMEDIATE processing
    sub_topics: List[str]
    """
    Broken down research topics for parallel searching
    Example: ["React 19 new features", "React 19 performance", "React 19 breaking changes"]
    Use case: Parallel web search targets
    """
    
    search_results: List[Dict[str, str]]
    """
    Raw search results from parallel searches
    Example: [
        {"topic": "React 19 new features", "result": "React 19 introduces..."},
        {"topic": "React 19 performance", "result": "Performance improvements include..."}
    ]
    Use case: Individual search outputs before synthesis
    """
    
    # OUTPUT to parent agent
    synthesized_summary: str
    """
    Final coherent summary combining all search results
    Example: "React 19 brings several major updates: 1. New features include..."
    Use case: Main output consumed by parent agent
    """
    
    sources: List[str]
    """
    List of source URLs/references used
    Example: ["https://react.dev/blog/2024/12/react-19", "https://..."]
    Use case: Allow parent agent to include citations
    """
    
    research_successful: bool
    """
    Indicates if research completed successfully
    Example: True | False
    Use case: Parent agent can check if research failed and handle gracefully
    """
```

---

## Tools Used

### 1. **Web Search Tool (MCP Tool or Fallback)**

**Primary**: Web search MCP tool (if available in environment)
- Performs actual web searches
- Returns search results with URLs

**Fallback**: LLM knowledge with current date context
- When web search unavailable
- Uses LLM's training data + current date awareness
- Less accurate but functional

**Usage in parallel_web_search node**:
```python
# Check if web search tool available
if mcp_web_search_available:
    results = await web_search_tool.search(topic)
else:
    # Fallback to LLM
    results = llm.invoke([
        SystemMessage(f"Current date: {current_date}. Research this topic: {topic}")
    ])
```

### 2. **LLM Provider (via LLMFactory)**

**Purpose**: 
- Topic breakdown
- Result synthesis
- Fallback web search

**Configuration**:
```yaml
agents:
  researcher:
    model: "gpt-4o-mini"      # Lighter model for efficiency
    temperature: 0.5          # Balanced creativity/accuracy
    max_tokens: 2000
```

### 3. **ThreadPoolExecutor (Parallel Execution)**

**Purpose**: Execute multiple web searches concurrently

**Configuration**:
```python
from concurrent.futures import ThreadPoolExecutor

with ThreadPoolExecutor(max_workers=5) as executor:
    futures = [executor.submit(search_web, topic) for topic in sub_topics]
    results = [future.result(timeout=search_timeout) for future in futures]
```

---

## Logic Flow

### Graph Structure

```
Entry Point
    ↓
[break_down_topics]
    ↓
[parallel_web_search] (5 concurrent workers)
    ↓
[synthesize_results]
    ↓
END (returns to parent agent)
```

### Node Specifications

#### **Node 1: break_down_topics**

**Input**: `state["query"]`, `state["max_topics"]`

**Logic**:
1. Load LLM provider for researcher
2. Create breakdown prompt with query
3. LLM generates 3-5 focused sub-topics
4. Parse LLM output (expect JSON array)
5. Validate: remove duplicates, limit to max_topics
6. Update state: `sub_topics`

**Example**:
```
Input: "What's new in React 19?"
Output: [
    "React 19 new features and APIs",
    "React 19 performance improvements",
    "React 19 breaking changes and migration",
    "React 19 server components updates",
    "React 19 hooks changes"
]
```

**Error Handling**:
- If LLM fails to return JSON: fallback to single topic (original query)
- If parsing fails: use original query as single sub-topic

---

#### **Node 2: parallel_web_search**

**Input**: `state["sub_topics"]`, `state["search_timeout"]`

**Logic**:
1. Initialize ThreadPoolExecutor with 5 workers
2. For each sub-topic, submit search task to executor
3. Each task:
   - Try web search tool (if available)
   - Fallback to LLM knowledge
   - Return {topic, result} dict
4. Collect all results with timeout
5. Update state: `search_results`

**Parallelization**:
```python
def search_single_topic(topic: str) -> Dict[str, str]:
    try:
        if web_search_available:
            result = web_search_tool.search(topic)
        else:
            result = llm_fallback_search(topic)
        return {"topic": topic, "result": result}
    except Exception as e:
        return {"topic": topic, "result": f"Search failed: {str(e)}"}

with ThreadPoolExecutor(max_workers=5) as executor:
    futures = {executor.submit(search_single_topic, topic): topic 
               for topic in state["sub_topics"]}
    
    results = []
    for future in as_completed(futures, timeout=state["search_timeout"]):
        results.append(future.result())
```

**Error Handling**:
- Individual search failures: continue with other searches
- Timeout on single search: skip and continue
- All searches fail: set `research_successful = False`

---

#### **Node 3: synthesize_results**

**Input**: `state["search_results"]`

**Logic**:
1. Combine all search results into single text
2. Extract unique sources/URLs from results
3. Create synthesis prompt with all findings
4. LLM generates coherent summary
5. Update state: `synthesized_summary`, `sources`, `research_successful`

**Synthesis Prompt Structure**:
```
You are synthesizing research findings on: {original_query}

Research findings from {N} sources:
1. {topic_1}: {result_1}
2. {topic_2}: {result_2}
...

Create a coherent summary (under 500 words) that:
- Combines all findings into logical flow
- Highlights key insights and latest developments
- Organizes by themes, not sources
- Includes actionable takeaways

Summary:
```

**Output Quality**:
- Clear structure (intro, body, conclusion)
- Factual, no hallucination
- Cites sources if URLs available
- Under 500 words for readability

**Error Handling**:
- If synthesis fails: concatenate raw results
- Always set `research_successful` based on outcome

---

## Configuration

### Settings (config/settings.yaml)

```yaml
agents:
  researcher:
    model: "gpt-4o-mini"           # Efficient model for research
    temperature: 0.5                # Balanced
    max_tokens: 2000                # Enough for synthesis
    max_topics: 5                   # Default sub-topics
    search_timeout: 30              # Seconds per search
    parallel_workers: 5             # Concurrent searches
```

### Prompts (config/prompts.yaml)

```yaml
researcher:
  topic_breakdown_prompt: |
    Break down the following research query into {{max_topics}} focused sub-topics that can be searched independently.
    
    Requirements:
    - Each sub-topic should be specific and searchable
    - Cover different aspects of the query
    - No overlap between topics
    - Return ONLY a JSON array of strings
    
    Research query: {{query}}
    
    Example output format:
    ["topic 1", "topic 2", "topic 3"]
    
    Sub-topics:
  
  synthesis_prompt: |
    Synthesize the following research findings into a coherent summary.
    
    Original query: {{query}}
    
    Research findings:
    {{#each search_results}}
    {{@index}}. {{this.topic}}:
    {{this.result}}
    
    {{/each}}
    
    Requirements:
    - Combine all findings into logical flow
    - Highlight key insights and latest developments
    - Organize by themes, not by sources
    - Include actionable takeaways if applicable
    - Keep under 500 words
    - If URLs are available, cite them inline
    
    Summary:
  
  llm_fallback_search_prompt: |
    Current date: {{current_date}}
    
    Research the following topic using your knowledge up to your cutoff date.
    Be specific about what's current vs what might have changed.
    
    Topic: {{topic}}
    
    Provide a concise summary (under 200 words):
```

---

## File Structure

```
src/agents/researcher/
├── __init__.py
├── state.py                    # ResearchState TypedDict
├── nodes.py                    # break_down_topics, parallel_web_search, synthesize_results
├── graph.py                    # Research agent StateGraph
└── utils.py                    # search_single_topic, llm_fallback_search helpers
```

---

## Implementation Details

### graph.py

```python
from langgraph.graph import StateGraph, END
from .state import ResearchState
from .nodes import break_down_topics, parallel_web_search, synthesize_results

def create_research_agent() -> StateGraph:
    """
    Creates the research agent subgraph.
    This is meant to be used as a subgraph node in parent agents.
    """
    workflow = StateGraph(ResearchState)
    
    # Add nodes
    workflow.add_node("breakdown", break_down_topics)
    workflow.add_node("search", parallel_web_search)
    workflow.add_node("synthesize", synthesize_results)
    
    # Define flow
    workflow.set_entry_point("breakdown")
    workflow.add_edge("breakdown", "search")
    workflow.add_edge("search", "synthesize")
    workflow.add_edge("synthesize", END)
    
    return workflow.compile()
```

### Usage as Subgraph (Example from Interview Prep Agent)

```python
# In parent agent (e.g., Interview Prep)
from src.agents.researcher.graph import create_research_agent

# Create research subgraph
research_subgraph = create_research_agent()

# Add as node in parent graph
parent_workflow.add_node("researcher", research_subgraph)

# Parent state mapping (if needed)
# ResearchState fields are populated from parent state:
# - query: from parent's research_request
# - max_topics: from config or parent state
# - Returns: synthesized_summary flows back to parent state
```

---

## Dependencies

### Python Packages

```txt
langgraph>=0.2.0              # StateGraph, subgraph support
langchain-core>=0.3.0         # BaseMessage types
concurrent.futures (built-in) # ThreadPoolExecutor for parallel search
```

### External Tools (Optional)

- **Web Search MCP Tool**: If available, provides real-time search
- **Fallback**: None required - uses LLM knowledge

---

## Testing Strategy

### Unit Tests (tests/test_researcher.py)

**Test Cases**:

1. **test_topic_breakdown**
   - Input: "What's new in Python 3.12?"
   - Assert: Returns 3-5 focused sub-topics
   - Assert: No duplicates

2. **test_parallel_search_with_web_tool**
   - Mock web search tool
   - Assert: All topics searched in parallel
   - Assert: Results collected correctly

3. **test_parallel_search_fallback**
   - Disable web search tool
   - Assert: Falls back to LLM
   - Assert: Returns reasonable results

4. **test_synthesis**
   - Input: Multiple search results
   - Assert: Summary is coherent
   - Assert: Under 500 words
   - Assert: Sources extracted

5. **test_error_handling**
   - Simulate search failures
   - Assert: research_successful = False
   - Assert: Partial results still synthesized

### Integration Tests

**Test Scenarios**:

1. **Full research flow**: Query → Breakdown → Search → Synthesize
2. **Subgraph integration**: Use in mock parent agent
3. **Timeout handling**: Slow search timeout
4. **Concurrent execution**: Verify parallel searches

### Manual Testing Checklist

- [ ] Research technical topic (e.g., "What's new in Rust?")
- [ ] Research non-technical topic (e.g., "Job market trends 2024")
- [ ] Test with web search tool enabled
- [ ] Test with web search tool disabled (fallback)
- [ ] Verify synthesis quality
- [ ] Check source extraction
- [ ] Test timeout handling
- [ ] Verify parallel execution (check logs)

---

## Performance Expectations

- **Topic Breakdown**: ~2-3 seconds (single LLM call)
- **Parallel Search**: ~10-30 seconds (5 concurrent searches, depends on web tool)
- **Synthesis**: ~3-5 seconds (single LLM call)
- **Total**: ~15-40 seconds end-to-end

**Optimization Notes**:
- Uses `gpt-4o-mini` for cost/speed efficiency
- Parallel execution reduces total time 5x
- Timeout prevents hanging indefinitely

---

## Verification & Success Criteria

✅ **Functional Requirements**:
- Breaks down query into 3-5 focused sub-topics
- Performs parallel web searches (or LLM fallback)
- Synthesizes coherent summary under 500 words
- Extracts and returns sources
- Returns control to parent agent with results

✅ **Non-Functional Requirements**:
- Completes within 40 seconds (95% of cases)
- Handles web tool unavailability gracefully
- Handles individual search failures without crashing
- Thread-safe parallel execution

✅ **Integration Requirements**:
- Works as subgraph in any parent agent
- State properly flows to/from parent
- No side effects on parent state
- Can be used multiple times in same session

---

## Future Enhancements (Not in Scope)

1. **Multi-source search**: Google, Bing, academic papers, GitHub
2. **Smart topic selection**: Prioritize topics by relevance
3. **Incremental synthesis**: Stream results as searches complete
4. **Citation formatting**: APA, MLA, Chicago styles
5. **Research depth levels**: Quick (3 topics) vs Deep (10 topics)
6. **Result caching**: Cache recent research to avoid duplication
7. **Visual outputs**: Generate diagrams, charts from research data

---

## Implementation Checklist

### Day 1: Core Structure
- [ ] Install dependencies (langgraph)
- [ ] Create file structure (`src/agents/researcher/`)
- [ ] Define `ResearchState` in `state.py`
- [ ] Add researcher config to `config/settings.yaml`
- [ ] Add researcher prompts to `config/prompts.yaml`

### Day 2: Node Implementation
- [ ] Implement `break_down_topics` node
- [ ] Implement `parallel_web_search` node
- [ ] Implement `synthesize_results` node
- [ ] Create helper functions in `utils.py`
- [ ] Build graph in `graph.py`
- [ ] Test web search fallback logic

### Day 3: Testing & Integration
- [ ] Write unit tests
- [ ] Write integration tests
- [ ] Manual testing with various queries
- [ ] Performance testing
- [ ] Documentation review
- [ ] Prepare for Phase 7 integration

---

## Usage Examples

### Example 1: Technical Research

```python
# Parent agent triggers research
state = {
    "query": "What's new in TypeScript 5.5?",
    "max_topics": 5,
    "search_timeout": 30
}

# Research agent processes
result = research_agent.invoke(state)

# Returns to parent
result = {
    "synthesized_summary": "TypeScript 5.5 introduces several key features: ...",
    "sources": ["https://devblogs.microsoft.com/typescript/...", ...],
    "research_successful": True
}
```

### Example 2: Market Research

```python
# From Resume Builder agent
state = {
    "query": "What skills are in demand for data engineers in 2024?",
    "max_topics": 4,
    "search_timeout": 30
}

result = research_agent.invoke(state)
# Returns skills analysis from multiple sources
```

---

## Related Documentation

- [Phase 1: LLM Setup](./phase_1_llm_setup.md) - LLM provider integration
- [Phase 6: Summarization Agent](./phase_6_summarization_agent.md) - Sibling infrastructure agent
- [Phase 7: Interview Prep Agent](./phase_7_interview_prep_agent.md) - Example usage as subgraph

---

**Last Updated**: 2026-05-25  
**Author**: Claude Code  
**Status**: Ready for Implementation ✅
