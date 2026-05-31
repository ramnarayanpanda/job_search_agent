# Research Agent - Implementation Documentation

**Agent Type**: Infrastructure Agent  
**Integration Pattern**: Wrapper (Stateless Subgraph)  
**Purpose**: Break down conversation into topics, perform parallel research, synthesize results with sources

---

## Architecture Overview

### Agent Role
- **Infrastructure Agent**: Provides in-depth research service to worker agents
- **Stateless**: Takes `chat_history_summarized` as universal input, returns synthesized answer
- **Parallel Execution**: Breaks question into 3 topics and searches concurrently

### Integration Pattern: Wrapper
- Worker agents call Research Agent via `ResearchAgentWrapper`
- Wrapper makes agent look like a simple function call
- Input: `chat_history_summarized`
- Output: `{"answer": "...", "sources": [...]}`

---

## File Structure

```
src/agents/researcher/
├── state.py          # ResearchState TypedDict
├── chains.py         # Chain definitions + LLM helper
├── nodes.py          # Node implementations
├── graph.py          # LangGraph workflow
└── utils.py          # Helper functions (search, source extraction)
```

---

## State Definition

**File**: `state.py`

### `ResearchState` (TypedDict)
State container for research workflow.

**INPUT Field** (universal input):
- `chat_history_summarized: List[BaseMessage]` - Conversation context from parent agent

**INTERMEDIATE Fields** (processing):
- `sub_topics: List[str]` - Broken down research topics (max 3)
- `search_results: List[Dict[str, str]]` - Raw search results from parallel searches
  - Format: `[{"topic": "...", "result": "..."}, ...]`

**OUTPUT Fields** (to parent agent):
- `synthesized_summary: str` - Final coherent summary combining all search results
- `sources: List[str]` - List of source URLs/references used
- `research_successful: bool` - Indicates if research completed successfully

---

## Chains & Helpers

**File**: `chains.py`

### Pydantic Models

#### `TopicBreakdownOutput`
Structured output model for topic breakdown.

**Fields**:
- `topics: List[str]` - List of 3 focused research sub-topics

### Functions

#### `get_llm_for_agent(agent_name: str)`
Get LLM instance (ChomskyChat or ChatOpenAI) based on config.

**Process**:
1. Load config via `get_config()`
2. Check provider: "chomsky" or "openai"
3. Extract agent-specific settings (model, temperature, max_tokens)
4. Return appropriate LLM instance

#### `create_breakdown_chain()`
Create topic breakdown chain with structured output.

**Process**:
1. Load prompt from `config/prompts.yaml` → `researcher.topic_breakdown_prompt`
2. Create ChatPromptTemplate with system prompt + placeholder for chat_history_summarized
3. Get LLM via `get_llm_for_agent("researcher")`
4. Apply `.with_structured_output(TopicBreakdownOutput)` for Pydantic validation
5. Create chain: `prompt | structured_llm`

**Returns**: Chain that outputs `TopicBreakdownOutput` object

---

## Nodes

**File**: `nodes.py`

### Global Variables
- `breakdown_chain` - Initialized once via `initialize_chains()`

### Functions

#### `initialize_chains()`
Initialize all chains once before graph creation.

**Process**:
1. Call `create_breakdown_chain()`
2. Store in global `breakdown_chain`

#### `break_down_topics(state: ResearchState)`
Break down conversation into 3 focused research topics.

**Process**:
1. Invoke `breakdown_chain.invoke({'chat_history_summarized': state['chat_history_summarized']})`
2. Extract `topics` from `TopicBreakdownOutput`
3. Limit to max 3 topics: `topics[:3]`
4. Update `state['sub_topics']`

**Fallback**: If error or empty, use latest message as single topic

**Input**: `state['chat_history_summarized']`  
**Output**: Updates `state['sub_topics']` with 3 topics

#### `parallel_web_search(state: ResearchState)`
Perform parallel web searches for each sub-topic.

**Process**:
1. Get sub_topics from state
2. Create `search_topic(topic)` closure that calls `search_single_topic_llm_fallback()`
3. Use `ThreadPoolExecutor(max_workers=3)` for parallel execution
4. Submit all topics concurrently
5. Collect results with `as_completed()` (timeout: 30s total, 5s per future)
6. Update `state['search_results']`

**Fallback**: If search fails, return `{"topic": topic, "result": "Search failed: error"}`

**Input**: `state['sub_topics']`  
**Output**: Updates `state['search_results']` with search results

#### `synthesize_results(state: ResearchState)`
Synthesize search results with focus on user's actual question.

**Process**:
1. Extract sources via `extract_sources_from_results(search_results)`
2. Load synthesis prompt from `config/prompts.yaml` → `researcher.synthesis_prompt`
3. Build `conversation_context` from `chat_history_summarized` messages
4. Build `research_findings` from all search results
5. Format prompt with placeholders: `{conversation_context}` and `{research_findings}`
6. Get LLM and invoke with formatted prompt
7. Update `state['synthesized_summary']`, `state['sources']`, `state['research_successful']`

**Fallback**: If synthesis fails, concatenate raw results

**Input**: `state['search_results']`, `state['chat_history_summarized']`  
**Output**: Updates `state['synthesized_summary']`, `state['sources']`, `state['research_successful']`

---

## Utility Functions

**File**: `utils.py`

### `search_single_topic_llm_fallback(topic: str, llm_provider)`
Fallback search using LLM knowledge when web search unavailable.

**Process**:
1. Create prompt with current date and research request
2. Invoke LLM with topic
3. Return `{"topic": topic, "result": response.content}`

**Note**: Currently used as placeholder until Web Search MCP tool is integrated

### `extract_sources_from_results(search_results: list)`
Extract unique sources/URLs from search results.

**Process**:
1. Iterate through all search results
2. Use regex to find URLs: `https?://[^\s<>"{}|\\^`\[\]]+`
3. Collect and deduplicate URLs
4. Return list of unique source URLs

### `parse_json_topics(llm_response: str)` [UNUSED]
Parse LLM response to extract topic list (legacy, not used with structured output).

---

## Graph Workflow

**File**: `graph.py`

### `create_research_agent()`
Create and compile the research agent subgraph.

**Workflow Structure**:
```
Entry → breakdown → search → synthesize → END
```

**Nodes**:
- `breakdown` - Break conversation into 3 topics
- `search` - Parallel web search for all topics
- `synthesize` - Combine results into coherent answer

**Flow**:
- Linear flow: breakdown → search → synthesize → END
- No conditional edges

**Returns**: Compiled StateGraph

---

## Integration Pattern: How Worker Agents Use It

### Wrapper Class (in interview_prep/chains.py)

#### `ResearchAgentWrapper`
Makes Research Agent callable like a chain.

**Initialization**:
```python
def __init__(self):
    from src.agents.researcher.graph import create_research_agent
    self.research_agent = create_research_agent()
```

**Invocation**:
```python
def invoke(self, chat_history_summarized: List[BaseMessage]) -> Dict[str, Any]:
    # Prepare research input with universal input format
    research_input = {
        "chat_history_summarized": chat_history_summarized,
        "sub_topics": [],
        "search_results": [],
        "synthesized_summary": "",
        "sources": [],
        "research_successful": False
    }
    
    # Call research agent
    result = self.research_agent.invoke(research_input)
    
    # Extract and return results
    return {
        "answer": result.get("synthesized_summary", "No research results"),
        "sources": result.get("sources", [])
    }
```

### Example: Interview Prep Agent Usage

```python
# In interview_prep/nodes.py → node_research_subgraph()

# Call research wrapper (initialized globally)
result_obj = research_wrapper.invoke(state['chat_history_summarized'])

# Format answer with sources
answer = result_obj['answer']
if result_obj.get('sources'):
    answer += "\n\n**Sources:**\n"
    for i, src in enumerate(result_obj['sources'][:5], 1):
        answer += f"{i}. {src}\n"

# Update state
state['chat_history_summarized'].append(AIMessage(content=answer))
state['chat_history'].append(AIMessage(content=answer))
```

---

## Key Design Patterns

### 1. **Universal Input Pattern**
- All agents use `chat_history_summarized` as input
- Ensures consistency across infrastructure agents
- Parent agents don't need to format special inputs

### 2. **Wrapper Pattern**
- `ResearchAgentWrapper` abstracts LangGraph complexity
- Makes subgraph look like simple function
- Hides state initialization and result extraction

### 3. **Parallel Execution**
- Uses `ThreadPoolExecutor` for concurrent searches
- Max 3 workers (matching max 3 topics)
- Timeout handling: 30s total, 5s per future

### 4. **Structured Output**
- Uses Pydantic `TopicBreakdownOutput` model
- Guarantees topics are returned as list
- Ensures valid structure from LLM

### 5. **Focus on User Question**
- Synthesis prompt receives `conversation_context` to understand user's actual question
- Filters and combines only relevant search results
- Avoids dumping raw search data

---

## Configuration

### Settings (config/settings.yaml)
```yaml
agents:
  researcher:
    model: azure-chat-completions-gpt-5-2-2025-12-11-sandbox
    temperature: 0.5
    max_tokens: 2000
    max_topics: 5  # Currently hardcoded to 3 in code
    search_timeout: 30
    parallel_workers: 5  # Currently hardcoded to 3
```

### Prompts (config/prompts.yaml)
```yaml
researcher:
  topic_breakdown_prompt: |
    Break down the conversation context into 3 focused research topics with web search keywords.
    
    Requirements:
    - Read the full conversation to understand what the user is asking
    - Create 3 specific, searchable topics relevant to the user's question
    - Each topic should be web-search friendly with keywords
    - No overlap between topics
    - Return as JSON array of strings
    
    Example output: ["topic 1 keywords", "topic 2 keywords", "topic 3 keywords"]
    
    Conversation: {chat_history_summarized}
  
  synthesis_prompt: |
    You are a research assistant. The user asked a question in the conversation below.
    Review the research findings and create a focused answer to the user's specific question.
    
    Conversation context:
    {conversation_context}
    
    Research findings:
    {research_findings}
    
    Requirements:
    - Focus ONLY on answering what the user actually asked
    - Use research findings that are relevant to the question
    - Ignore irrelevant search results
    - Combine relevant findings into a clear, logical answer
    - Highlight key insights
    - Keep under 400 words
    - Be direct and specific
    
    Answer to user's question:
```

---

## Variable Naming Conventions

- `breakdown_chain` - Global chain instance
- `result_obj` - Pydantic output from chain invocation
- `sub_topics` - List of research topics (max 3)
- `search_results` - List of dicts with topic and result
- `synthesized_summary` - Final answer string
- `sources` - List of URLs extracted from results
- `conversation_context` - Formatted chat history for synthesis
- `research_findings` - Formatted search results for synthesis

---

## Error Handling

1. **Topic Breakdown Failure**:
   - Fallback to using latest message as single topic
   - Logs error but continues workflow

2. **Search Failures**:
   - Individual search timeout: 5 seconds
   - Total search timeout: 30 seconds
   - Failed searches return error message in result dict
   - Workflow continues with partial results

3. **Synthesis Failure**:
   - Fallback to concatenating raw search results
   - Sets `research_successful=False`
   - Still returns result (not empty)

---

## Future Enhancements

### Web Search MCP Tool Integration
Currently uses LLM fallback. When Web Search MCP tool is available:

**In `nodes.py` → `parallel_web_search()`**:
```python
def search_topic(topic: str) -> Dict[str, str]:
    try:
        # TODO: Replace with Web Search MCP tool
        # web_search_result = web_search_tool.invoke(topic)
        # return {"topic": topic, "result": web_search_result}
        
        # Current: LLM fallback
        return search_single_topic_llm_fallback(topic, llm)
    except Exception as e:
        return {"topic": topic, "result": f"Search failed: {str(e)}"}
```

---

## Testing

**Test File**: `tests/test_interview_prep_agent.py` → Test 4 (Component Initialization)

**Validates**:
- Research wrapper creation
- Integration with Interview Prep Agent
- Chain initialization

**Sample Test**:
```python
from src.agents.interview_prep.chains import ResearchAgentWrapper

research_wrapper = ResearchAgentWrapper()
# Wrapper successfully initializes research agent
```

**Full Flow Test**: Test 2 (Research Flow) validates structure but requires user input

---

## Summary

**Agent Type**: Infrastructure (service provider)  
**Integration**: Wrapper pattern (stateless subgraph)  
**Input**: `chat_history_summarized` (universal input)  
**Output**: `{"answer": str, "sources": List[str]}`  
**Key Feature**: Parallel search (3 topics), focused synthesis  
**Code Pattern**: Chains → Nodes → Graph → Wrapper, global chain initialization  
**Future**: Web Search MCP tool integration for real web search
