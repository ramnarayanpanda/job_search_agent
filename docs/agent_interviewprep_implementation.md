# Interview Prep Agent - Implementation Documentation

**Agent Type**: Worker Agent  
**Integration Patterns**: Wrapper (for Research), Handoff (for Summarization)  
**Purpose**: Help users prepare for technical interviews with Q&A and research capabilities

---

## Architecture Overview

### Agent Role
- **Worker Agent**: User-facing agent that handles interview preparation conversations
- **Stateful**: Maintains conversation history and context across multiple turns
- **Multi-Flow**: Routes between simple answers, research, and exit based on question type

### Integration with Infrastructure Agents
- **Research Agent**: Integrated via **Wrapper** pattern (stateless, function-like call)
- **Summarization Agent**: Integrated via **Handoff** pattern (explicit delegation with full state)

### Why Different Integration Patterns?
- **Wrapper for Research**: Keeps code simple, research is just "get answer + sources"
- **Handoff for Summarization**: Learning different pattern, summarization needs full context + DB control

---

## File Structure

```
src/agents/interview_prep/
├── state.py          # InterviewPrepState TypedDict
├── chains.py         # Chain definitions + LLM helper + Research wrapper
├── nodes.py          # Node implementations (router, answer, research, token check, handoff, exit)
└── graph.py          # LangGraph workflow
```

---

## State Definition

**File**: `state.py`

### `InterviewPrepState` (TypedDict)
State container for interview prep workflow.

**CORE Fields**:
- `chat_history: List[BaseMessage]` - Full conversation history for this worker agent
- `chat_history_summarized: List[BaseMessage]` - Shortened conversation for LLM calls (becomes single summary after summarization)
- `user_id: str` - User identifier
- `session_id: str` - Session identifier

**ROUTING Fields**:
- `routing_decision: str` - Routing decision from router node
  - Possible values: `"Answer Simple Question"`, `"Research Deep Dive"`, `"Non-Interview Question"`

**STATUS Fields**:
- `agent_status: str` - Agent status: `"active"`, `"completed"`, `"error"`
- `next_action: str` - Next action after completion: `"continue"`, `"return_to_orchestrator"`

---

## Chains & Helpers

**File**: `chains.py`

### Pydantic Models

#### `RouterOutput`
Structured output model for routing decisions.

**Fields**:
- `routing_decision: str` - One of: `"Answer Simple Question"`, `"Research Deep Dive"`, `"Non-Interview Question"`

#### `AnswerOutput`
Structured output model for simple answers.

**Fields**:
- `answer: str` - Technical answer to the question

### Functions

#### `get_llm_for_agent(agent_name: str)`
Get LLM instance (ChomskyChat or ChatOpenAI) based on config.

**Process**:
1. Load config via `get_config()`
2. Check provider: "chomsky" or "openai"
3. Extract agent-specific settings (model, temperature, max_tokens)
4. Return appropriate LLM instance

#### `create_router_chain()`
Create router chain with structured output.

**Process**:
1. Load prompt from `config/prompts.yaml` → `interview_prep.router_prompt`
2. Create ChatPromptTemplate with system prompt + placeholder for chat_history_summarized
3. Get LLM via `get_llm_for_agent("interview_prep")`
4. Apply `.with_structured_output(RouterOutput)` for Pydantic validation
5. Create chain: `prompt | structured_llm`

**Returns**: Chain that outputs `RouterOutput` object

#### `create_answer_chain()`
Create answer chain with structured output.

**Process**:
1. Load prompt from `config/prompts.yaml` → `interview_prep.answer_simple_question_prompt`
2. Create ChatPromptTemplate with system prompt + placeholder for chat_history_summarized
3. Get LLM via `get_llm_for_agent("interview_prep")`
4. Apply `.with_structured_output(AnswerOutput)` for Pydantic validation
5. Create chain: `prompt | structured_llm`

**Returns**: Chain that outputs `AnswerOutput` object

### Research Agent Wrapper

#### `ResearchAgentWrapper`
Makes Research Agent callable like a chain.

**Initialization**:
```python
def __init__(self):
    from src.agents.researcher.graph import create_research_agent
    self.research_agent = create_research_agent()
```

**Method**: `invoke(chat_history_summarized: List[BaseMessage]) -> Dict[str, Any]`

**Process**:
1. Prepare research input state with universal input `chat_history_summarized`
2. Initialize other fields: `sub_topics=[]`, `search_results=[]`, etc.
3. Call `self.research_agent.invoke(research_input)`
4. Extract `synthesized_summary` and `sources` from result
5. Return `{"answer": str, "sources": List[str]}`

**Returns**: Dict with answer and sources

---

## Nodes

**File**: `nodes.py`

### Global Variables
- `router_chain` - Initialized once via `initialize_chains()`
- `answer_simple_chain` - Initialized once via `initialize_chains()`
- `research_wrapper` - Initialized once via `initialize_chains()`

### Functions

#### `initialize_chains()`
Initialize all chains once before graph creation.

**Process**:
1. Call `create_router_chain()` → store in global `router_chain`
2. Call `create_answer_chain()` → store in global `answer_simple_chain`
3. Create `ResearchAgentWrapper()` → store in global `research_wrapper`

#### `node_router(state: InterviewPrepState) -> str`
Route user question to appropriate handler.

**Process**:
1. Invoke `router_chain.invoke({'chat_history_summarized': state['chat_history_summarized']})`
2. Extract `routing_decision` from `RouterOutput`
3. Update `state['routing_decision']`
4. Map decision to next node:
   - `"Non-Interview Question"` → return `"node_exit"`
   - `"Answer Simple Question"` → return `"node_answer_simple"`
   - `"Research Deep Dive"` → return `"node_research"`
   - Default fallback → return `"node_answer_simple"`

**Input**: `state['chat_history_summarized']`  
**Output**: Updates `state['routing_decision']`, returns next node name

#### `node_answer_simple_question(state: InterviewPrepState)`
Answer simple technical question.

**Process**:
1. Invoke `answer_simple_chain.invoke({'chat_history_summarized': state['chat_history_summarized']})`
2. Extract `answer` from `AnswerOutput`
3. Append `AIMessage(content=answer)` to both `chat_history_summarized` and `chat_history`
4. Print answer to console
5. Get user input via `input()`
6. Append `HumanMessage(content=user_input)` to both histories

**Input**: `state['chat_history_summarized']`  
**Output**: Appends answer + user input to both histories

#### `node_research_subgraph(state: InterviewPrepState)`
Call Research Agent for deep dive.

**Process**:
1. Invoke `research_wrapper.invoke(state['chat_history_summarized'])`
2. Extract `answer` and `sources` from result dict
3. Format answer with sources:
   ```
   answer += "\n\n**Sources:**\n"
   for i, src in enumerate(sources[:5], 1):
       answer += f"{i}. {src}\n"
   ```
4. Append `AIMessage(content=answer)` to both histories
5. Print answer to console
6. Get user input via `input()`
7. Append `HumanMessage(content=user_input)` to both histories

**Input**: `state['chat_history_summarized']`  
**Output**: Appends research answer + user input to both histories

#### `node_check_tokens(state: InterviewPrepState) -> str`
Check token count and route to summarization if needed.

**Process**:
1. Count tokens via `count_message_tokens(state['chat_history'])`
2. Get threshold from config: `config.get_agent_config("interview_prep").get("token_threshold", 5000)`
3. Compare token count to threshold
4. If exceeded:
   - Return `"node_handoff_summarizer"`
5. Else:
   - Return `"node_router"`

**Input**: `state['chat_history']`  
**Output**: Returns next node name based on token threshold

#### `node_handoff_summarizer(state: InterviewPrepState)`
Handoff to Summarization Agent.

**Process**:
1. Create summarization agent via `create_summarization_agent()`
2. Prepare summarization input state:
   ```python
   {
       "chat_history": state['chat_history'],
       "chat_history_summarized": state['chat_history_summarized'],
       "user_id": state['user_id'],
       "session_id": state['session_id'],
       "agent_name": "interview_prep",
       "save_to_db": True,  # Save to DB during summarization
       "summary_message": AIMessage(content=""),
       "summary_heading": ""
   }
   ```
3. Call `summarizer.invoke(summarization_input)` (handoff)
4. Receive `summary_message` from result
5. Update state:
   - `chat_history_summarized = [summary_message]` (replace with single summary)
   - `chat_history = []` (clear full history after summarization)
6. Print notification to console

**Input**: `state['chat_history']`, `state['chat_history_summarized']`  
**Output**: Updates `chat_history_summarized` (single summary), clears `chat_history`

#### `node_exit(state: InterviewPrepState)`
Exit to orchestrator.

**Process**:
1. Print exit message to console
2. Update `state['agent_status'] = 'completed'`
3. Update `state['next_action'] = 'return_to_orchestrator'`

**Input**: `state`  
**Output**: Updates status fields

---

## Graph Workflow

**File**: `graph.py`

### `create_interview_prep_agent()`
Create and compile Interview Prep Agent workflow.

**Workflow Structure**:
```
Entry → router → [conditional: answer_simple | research | exit]
                      ↓              ↓
                 check_tokens ← check_tokens
                      ↓
        [conditional: handoff_summarizer | router]
                      ↓
                   router (loop back)
                      
exit → END
```

**Nodes**:
- `router` - Route user question
- `answer_simple` - Answer simple technical question
- `research` - Call Research Agent for deep dive
- `check_tokens` - Check if summarization needed
- `handoff_summarizer` - Hand off to Summarization Agent
- `exit` - Exit to orchestrator

**Conditional Edges**:
1. **After router**:
   - `state['routing_decision']` maps to:
     - `"node_answer_simple"` → go to `answer_simple`
     - `"node_research"` → go to `research`
     - `"node_exit"` → go to `exit`

2. **After check_tokens**:
   - `state['routing_decision']` maps to:
     - `"node_handoff_summarizer"` → go to `handoff_summarizer`
     - `"node_router"` → go to `router`

**Linear Edges**:
- `answer_simple` → `check_tokens`
- `research` → `check_tokens`
- `handoff_summarizer` → `router` (loop back after summarization)
- `exit` → `END`

**Entry Point**: `router`

**Returns**: Compiled StateGraph

---

## Key Design Patterns

### 1. **Universal Input: chat_history_summarized**
- All LLM chains receive `chat_history_summarized` as input
- Consistent across all agents
- Shortened version for efficient LLM calls

### 2. **Dual History Management**
- `chat_history`: Full conversation (for token counting, summarization input)
- `chat_history_summarized`: Shortened (for LLM calls, becomes single summary after summarization)
- Both updated together during normal flow
- After summarization: `chat_history_summarized = [summary]`, `chat_history = []`

### 3. **Wrapper Pattern for Research**
- `ResearchAgentWrapper` makes subgraph look like simple function
- Hides state initialization and result extraction
- Clean interface: input → `{"answer": str, "sources": List}`

### 4. **Handoff Pattern for Summarization**
- Explicit delegation with full state preparation
- Different from wrapper - teaches another integration method
- Worker agent controls `save_to_db` flag

### 5. **Structured Output Throughout**
- `RouterOutput`, `AnswerOutput` Pydantic models
- Guarantees valid LLM responses
- Type-safe field access

### 6. **Token Management with Loop**
- After answering/research → check tokens
- If exceeded → handoff to summarizer → receive summary → loop back to router
- Enables infinite conversation without context overflow

### 7. **User Input in Nodes**
- `input()` calls embedded in answer/research nodes
- Simple interactive flow
- Future: Can be replaced with async message handling

---

## Configuration

### Settings (config/settings.yaml)
```yaml
agents:
  interview_prep:
    model: azure-chat-completions-gpt-5-2-2025-12-11-sandbox
    temperature: 0.7
    max_tokens: 2000
    token_threshold: 5000
    retrieve_context: true
    research_enabled: true
```

### Prompts (config/prompts.yaml)
```yaml
interview_prep:
  router_prompt: |
    You are an expert in classifying user questions to the below categories. 
    Always focus on the recent message of the user and then the context of the conversation.
    
    You strictly need to return either of these 3 values:
    - "Answer Simple Question": direct technical question answerable with existing knowledge
    - "Research Deep Dive": recent advancements, research topics, in-depth explanations
    - "Non-Interview Question": resume, job search, unrelated to technical interview prep
    
    Conversation history: {chat_history_summarized}
  
  answer_simple_question_prompt: |
    Answer the following technical interview question clearly and concisely.
    Provide examples or analogies if they help explain the concept better.
    Focus on the core concept being asked about.
    Consider the conversation history to understand the user's question and intent better.
    
    Conversation history: {chat_history_summarized}
```

---

## Variable Naming Conventions

- `router_chain`, `answer_simple_chain`, `research_wrapper` - Global chain/wrapper instances
- `result_obj` - Pydantic output from chain invocation
- `routing_decision` - Router's decision string
- `answer` - Answer content from chain or research
- `sources` - List of URLs from research
- `user_inp` - User input from `input()` call
- `summarizer` - Summarization agent instance
- `summarization_input` - State dict for summarization handoff
- `summary_message` - Received summary AIMessage

---

## Flow Examples

### Example 1: Simple Question Flow
```
User: "What is a closure?"
↓
router → "Answer Simple Question"
↓
answer_simple → LLM answers → append to histories → get user input
↓
check_tokens → under threshold
↓
router → (next question)
```

### Example 2: Research Question Flow
```
User: "What's new in deep learning 2026?"
↓
router → "Research Deep Dive"
↓
research → wrapper.invoke() → Research Agent (breakdown → search → synthesize) → answer + sources
↓
check_tokens → under threshold
↓
router → (next question)
```

### Example 3: Token Threshold Exceeded
```
User: (continues asking questions)
↓
... (multiple answer/research cycles)
↓
check_tokens → OVER threshold (>5000 tokens)
↓
handoff_summarizer → create summarizer → prepare input → invoke → receive summary
↓
Update: chat_history_summarized = [summary], chat_history = []
↓
router → (continue with fresh context)
```

### Example 4: Exit Flow
```
User: "Can you help with my resume?"
↓
router → "Non-Interview Question"
↓
exit → set status='completed', next_action='return_to_orchestrator'
↓
END
```

---

## Error Handling

1. **Router Fallback**:
   - If routing decision doesn't match known values, default to `node_answer_simple`

2. **Research Wrapper**:
   - Catches exceptions during research agent call
   - Returns `{"answer": "Research failed: error", "sources": []}`

3. **Chain Invocations**:
   - All chain calls can throw exceptions (handled by LangChain)
   - Structured output ensures valid Pydantic models or error

---

## Testing

**Test File**: `tests/test_interview_prep_agent.py`

**Tests**:
1. **Test 1-3**: Flow validation (simple, research, exit)
2. **Test 4**: Component initialization (LLM, chains, wrapper)
3. **Test 5**: Router chain with actual LLM calls (3 routing scenarios)
4. **Test 6**: Answer chain with actual LLM call (JavaScript closure)
5. **Test 7**: Summarization agent handoff

**All 7 Tests Passed** ✅

**Sample Test**:
```python
agent = create_interview_prep_agent()

state = {
    "chat_history": [HumanMessage(content="What is a closure?")],
    "chat_history_summarized": [HumanMessage(content="What is a closure?")],
    "user_id": "test_user",
    "session_id": "test_session",
    "routing_decision": "",
    "agent_status": "active",
    "next_action": "continue"
}

# agent.invoke(state) would run full workflow
```

---

## Integration Points

### With Research Agent
**Location**: `node_research_subgraph()` in `nodes.py`

**Pattern**: Wrapper
- Call: `research_wrapper.invoke(state['chat_history_summarized'])`
- Receive: `{"answer": str, "sources": List[str]}`
- Format and append to histories

### With Summarization Agent
**Location**: `node_handoff_summarizer()` in `nodes.py`

**Pattern**: Handoff
- Create agent instance
- Prepare full input state with `save_to_db=True`
- Invoke and receive result
- Update state with summary, clear full history

---

## Future Enhancements

### 1. Replace `input()` with Message Queue
Currently uses blocking `input()` for user interaction. Could be replaced with:
- Async message handling
- WebSocket for real-time chat
- Message queue for multi-user support

### 2. Context Retrieval
Config has `retrieve_context: true` but not implemented yet.
- Could query ChromaDB for relevant past conversations
- Inject into `chat_history_summarized` before LLM calls

### 3. Conditional Research
Config has `research_enabled: true` but always enabled.
- Could make research optional based on user preferences

---

## Summary

**Agent Type**: Worker (user-facing)  
**Integration**: Wrapper (Research), Handoff (Summarization)  
**Input**: User questions via `chat_history_summarized`  
**Output**: Technical answers, research results, conversation management  
**Key Features**: 3-way routing, dual history, token management, loop-back after summarization  
**Code Pattern**: Chains → Nodes → Graph, global chain initialization, Pydantic structured output
