# Summarization Agent - Implementation Documentation

**Agent Type**: Infrastructure Agent  
**Integration Pattern**: Handoff  
**Purpose**: Compress conversation history with 70% focus on recent messages and optionally store in ChromaDB

---

## Architecture Overview

### Agent Role
- **Infrastructure Agent**: Provides summarization service to worker agents
- **Stateless**: Takes input, processes, returns output
- **Conditional DB Storage**: Uses `save_to_db` flag to control ChromaDB persistence

### Integration Pattern: Handoff
- Worker agents explicitly call Summarization Agent
- Pass full state with conversation history
- Receive compressed summary as output
- Worker agent decides what to do with summary

---

## File Structure

```
src/agents/summarization/
├── state.py          # SummarizationState TypedDict
├── chains.py         # Chain definitions + LLM helper
├── nodes.py          # Node implementations
└── graph.py          # LangGraph workflow
```

---

## State Definition

**File**: `state.py`

### `SummarizationState` (TypedDict)
State container for summarization workflow.

**INPUT Fields** (from calling agent):
- `chat_history: List[BaseMessage]` - Full conversation history to be summarized
- `chat_history_summarized: List[BaseMessage]` - Previously summarized context for 70/30 weighting
- `user_id: str` - User identifier for ChromaDB storage
- `session_id: str` - Session identifier for ChromaDB storage
- `agent_name: str` - Name of calling agent (e.g., 'interview_prep', 'resume_builder')
- `save_to_db: bool` - If True, store in ChromaDB; if False, skip DB storage

**OUTPUT Fields** (to calling agent):
- `summary_message: AIMessage` - Compressed summary as AIMessage
- `summary_heading: str` - Brief 10-15 word heading for conversation

---

## Chains & Helpers

**File**: `chains.py`

### Pydantic Models

#### `SummaryOutput`
Structured output model for summary generation.

**Fields**:
- `heading: str` - Brief 10-15 word heading for the conversation
- `summary: str` - Concise 200-300 word summary focusing on recent context

### Functions

#### `get_llm_for_agent(agent_name: str)`
Get LLM instance (ChomskyChat or ChatOpenAI) based on config.

**Process**:
1. Load config via `get_config()`
2. Check provider: "chomsky" or "openai"
3. Extract agent-specific settings (model, temperature, max_tokens)
4. Return appropriate LLM instance

#### `create_summary_chain()`
Create summarization chain with structured output.

**Process**:
1. Load prompt from `config/prompts.yaml` → `summarization.default_summarization_prompt`
2. Create ChatPromptTemplate with system prompt + placeholder for chat_history
3. Get LLM via `get_llm_for_agent("summarization")`
4. Apply `.with_structured_output(SummaryOutput)` for Pydantic validation
5. Create chain: `prompt | structured_llm`

**Returns**: Chain that outputs `SummaryOutput` object

---

## Nodes

**File**: `nodes.py`

### Global Variables
- `summary_chain` - Initialized once via `initialize_chains()`

### Functions

#### `initialize_chains()`
Initialize all chains once before graph creation.

**Process**:
1. Call `create_summary_chain()`
2. Store in global `summary_chain`

#### `generate_summary(state: SummarizationState)`
Generate summary with 70% focus on recent messages.

**Process**:
1. Combine `chat_history_summarized` (older context) + `chat_history` (recent)
2. Invoke `summary_chain.invoke({'chat_history': all_messages})`
3. Extract `heading` and `summary` from `SummaryOutput`
4. Create `AIMessage(content=summary_text)`
5. Update `state['summary_heading']` and `state['summary_message']`

**Fallback**: If error, set generic heading and summary message

**Input**: `state['chat_history']`, `state['chat_history_summarized']`  
**Output**: Updates `state['summary_message']`, `state['summary_heading']`

#### `store_in_chromadb(state: SummarizationState)`
Store messages in ChromaDB (only if `save_to_db=True`).

**Process**:
1. Initialize `VectorDB()`
2. Call `vector_db.store_message_chunks()` with:
   - `user_id`, `session_id`, `messages` (full chat_history)
   - `agent_name`, `summary_heading`
3. Handles chunking and embedding internally

**Fallback**: If error, log and continue (does not fail)

**Input**: `state['chat_history']`, `state['user_id']`, `state['session_id']`  
**Output**: Stores in ChromaDB

---

## Graph Workflow

**File**: `graph.py`

### `create_summarization_agent()`
Create and compile the summarization agent workflow.

**Workflow Structure**:
```
Entry → generate_summary → [conditional] → store_db → END
                                        ↓
                                       END (if save_to_db=False)
```

**Nodes**:
- `generate_summary` - Generates summary with 70/30 weighting
- `store_db` - Stores messages in ChromaDB

**Conditional Edge**:
- After `generate_summary`:
  - If `state.get("save_to_db", False) == True` → route to `store_db`
  - Else → route to `END`

**Returns**: Compiled StateGraph

---

## Integration Pattern: How Worker Agents Use It

### Example: Interview Prep Agent Handoff

```python
# In interview_prep/nodes.py → node_handoff_summarizer()

from src.agents.summarization.graph import create_summarization_agent

# Create summarization agent
summarizer = create_summarization_agent()

# Prepare input state
summarization_input = {
    "chat_history": state['chat_history'],
    "chat_history_summarized": state['chat_history_summarized'],
    "user_id": state['user_id'],
    "session_id": state['session_id'],
    "agent_name": "interview_prep",
    "save_to_db": True,  # Control DB storage
    "summary_message": AIMessage(content=""),
    "summary_heading": ""
}

# Call summarization agent (handoff)
result = summarizer.invoke(summarization_input)

# Receive summary
summary_message = result.get('summary_message')

# Update state - replace chat_history_summarized with summary
state['chat_history_summarized'] = [summary_message]
state['chat_history'] = []  # Clear full history after summarization
```

---

## Key Design Patterns

### 1. **70/30 Weighting**
- Prompt instructs LLM to focus 70% on recent messages, 30% on older context
- Achieved by combining `chat_history_summarized` + `chat_history` and prompting appropriately
- Maintains conversation continuity while emphasizing recent context

### 2. **Conditional DB Storage**
- `save_to_db` flag controls whether to store in ChromaDB
- Enables flexibility: some summarizations may be temporary
- Graph uses conditional edge based on this flag

### 3. **Handoff Pattern**
- Worker agent creates summarizer instance
- Prepares full input state
- Invokes and receives result
- Updates own state based on result

### 4. **Structured Output**
- Uses Pydantic `SummaryOutput` model
- Ensures consistent format: heading + summary
- LLM guaranteed to return valid structure

---

## Configuration

### Settings (config/settings.yaml)
```yaml
agents:
  summarization:
    model: azure-chat-completions-gpt-5-2-2025-12-11-sandbox
    temperature: 0.3
    max_tokens: 1000
    chunk_size: 500  # Tokens per chunk for DB storage
```

### Prompts (config/prompts.yaml)
```yaml
summarization:
  default_summarization_prompt: |
    Generate a summary and heading for the following conversation.
    
    IMPORTANT: Focus 70% on RECENT messages (last few exchanges) 
    and 30% on older context.
    
    Guidelines:
    - Capture key topics and main points
    - Prioritize recent questions, answers, and context
    - Keep older context brief (just major themes)
    - Write from AI assistant perspective
    - Keep under 300 words
    
    Conversation: {chat_history}
```

---

## Variable Naming Conventions

- `summary_chain` - Global chain instance
- `result_obj` - Pydantic output from chain invocation
- `all_messages` - Combined chat_history_summarized + chat_history
- `summary_message` - Final AIMessage with summary content
- `summary_heading` - Brief heading string

---

## Error Handling

1. **Summary Generation Failure**:
   - Fallback to generic heading and simple message count
   - Logs error but does not fail workflow

2. **ChromaDB Storage Failure**:
   - Logs error but continues
   - Summary still returned to calling agent

---

## Testing

**Test File**: `tests/test_interview_prep_agent.py` → Test 7

**Validates**:
- Agent creation
- Summary generation from sample conversation
- Heading and summary content extraction
- Integration with Interview Prep Agent

**Sample Test**:
```python
summarizer = create_summarization_agent()

summarization_input = {
    "chat_history": sample_conversation,
    "chat_history_summarized": sample_conversation,
    "user_id": "test_user",
    "session_id": "test_session",
    "agent_name": "interview_prep",
    "save_to_db": False,  # Don't save during test
    "summary_message": AIMessage(content=""),
    "summary_heading": ""
}

result = summarizer.invoke(summarization_input)
# Verify result['summary_heading'] and result['summary_message']
```

---

## Summary

**Agent Type**: Infrastructure (service provider)  
**Integration**: Handoff pattern  
**Input**: Full conversation histories + metadata + save_to_db flag  
**Output**: Compressed summary (heading + message)  
**Key Feature**: 70/30 weighting, conditional DB storage  
**Code Pattern**: Chains → Nodes → Graph, global chain initialization
