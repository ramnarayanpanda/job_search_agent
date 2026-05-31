# Interview Prep Agent - Implementation Plan

## Overview
Update Interview Prep Agent to match the clean pattern from copy files:
- Simple chain-based nodes
- Structured output with Pydantic models
- Direct routing logic
- Wrapper for Research Agent subgraph

---

## Files to Modify

### 1. `src/agents/interview_prep/nodes.py`

**Remove:**
- All old LLMFactory imports
- Complex try-catch blocks (keep simple)
- Separate router/answer nodes with embedded prompts

**Add:**

```python
# Pydantic Models for Structured Output
class RouterOutput(BaseModel):
    routing_decision: str  # "Answer Simple Question" | "Research Deep Dive" | "Non-Interview Question"

class AnswerOutput(BaseModel):
    answer: str

# Chains (created once, reused)
router_chain = None  # ChatPromptTemplate | llm.with_structured_output(RouterOutput)
answer_simple_chain = None  # ChatPromptTemplate | llm.with_structured_output(AnswerOutput)
research_wrapper = None  # ResearchAgentWrapper instance

def initialize_chains():
    # Create chains with proper LLM (Chomsky or OpenAI based on config)
    # Set router_chain, answer_simple_chain, research_wrapper

# Node Functions (simple, clean)
def node_router(state):
    # Input: state['chat_history_summarized']
    # Output: Updates state['routing_decision']
    # Returns: next node name ("node_answer_simple" | "node_research" | "node_exit")

def node_answer_simple_question(state):
    # Input: state['chat_history_summarized']
    # Output: Appends answer to chat_history and chat_history_summarized
    # Gets user input, appends to both histories
    # Calls node_check_tokens_and_summarize()
    # Returns: state

def node_research_subgraph(state):
    # Input: state['chat_history_summarized']
    # Output: Calls research_wrapper.invoke(), formats answer with sources
    # Appends to both histories, gets user input
    # Calls node_check_tokens_and_summarize()
    # Returns: state

def node_check_tokens_and_summarize(state):
    # Input: state['chat_history']
    # Output: Counts tokens, if > threshold calls summarization
    # Updates state['chat_history_summarized'] with summary
    # Returns: state

def node_exit(state):
    # Input: state
    # Output: Prints "Returning to orchestrator", returns state
    # Returns: state
```

---

### 2. `src/agents/interview_prep/graph.py`

**Update:**

```python
def create_interview_prep_agent():
    # Initialize chains ONCE before creating graph
    initialize_chains()
    
    workflow = StateGraph(InterviewPrepState)
    
    # Add nodes (no subgraph node, research is in node_research_subgraph)
    workflow.add_node("router", node_router)
    workflow.add_node("answer_simple", node_answer_simple_question)
    workflow.add_node("research", node_research_subgraph)
    workflow.add_node("exit", node_exit)
    
    # Entry point
    workflow.set_entry_point("router")
    
    # Router has conditional routing (returns next node name directly)
    # No add_conditional_edges needed if node returns node name
    
    # Edges
    workflow.add_edge("answer_simple", "router")  # Loop back after answer
    workflow.add_edge("research", "router")  # Loop back after research
    workflow.add_edge("exit", END)
    
    return workflow.compile()
```

---

### 3. New: `src/agents/interview_prep/chains.py` (Optional - or keep in nodes.py)

**Purpose:** Define chains and wrapper class

```python
class ResearchAgentWrapper:
    def __init__(self):
        # Import and create research agent graph
    
    def invoke(self, chat_history_summarized):
        # Input: List[BaseMessage] - conversation history
        # Extract latest message as research query
        # Call research_agent.invoke(research_input)
        # Output: {"answer": str, "sources": List[str]}

def create_router_chain():
    # Loads prompt from config/prompts.yaml: interview_prep_copy.router_prompt
    # Creates: ChatPromptTemplate | llm.with_structured_output(RouterOutput)
    # Returns: chain

def create_answer_chain():
    # Loads prompt from config/prompts.yaml: interview_prep_copy.answer_simple_question_prompt
    # Creates: ChatPromptTemplate | llm.with_structured_output(AnswerOutput)
    # Returns: chain

def get_llm_for_agent(agent_name):
    # Input: agent_name (str)
    # Reads config, checks provider (chomsky vs openai)
    # Returns: ChomskyChat or ChatOpenAI instance
    # Output: llm instance ready to use
```

---

### 4. `config/prompts.yaml` - Already Has `interview_prep_copy` Section

**Use:** `interview_prep_copy.router_prompt`, `interview_prep_copy.answer_simple_question_prompt`

**Note:** Keep prompts simple with `{chat_history_summarized}` placeholder only

---

### 5. `src/agents/interview_prep/state.py` - Minimal Changes

**Update if needed:**
```python
class InterviewPrepState(TypedDict):
    chat_history: List[BaseMessage]  # Full conversation
    chat_history_summarized: List[BaseMessage]  # Shortened for LLM (or str after summarization)
    user_id: str
    session_id: str
    routing_decision: str  # Added: stores routing decision
    # Remove: token_count, research_query, research_results, etc. (not needed with this pattern)
```

---

## Key Differences from Phase 7 Plan

| Aspect | Phase 7 Plan | Your Clean Pattern |
|--------|--------------|-------------------|
| Routing | Conditional edges | Node returns next node name |
| LLM Creation | LLMFactory | Direct ChomskyChat/ChatOpenAI |
| Chains | Direct llm.invoke() | ChatPromptTemplate \| llm.with_structured_output() |
| User Input | Separate feedback node | Inside answer nodes |
| Research | Subgraph as node | Wrapper called in node |
| Summarization | Separate handoff flow | Simple function call |

---

## Implementation Order

1. ✅ Create Pydantic models (RouterOutput, AnswerOutput)
2. ✅ Create `get_llm_for_agent()` helper
3. ✅ Create `create_router_chain()`, `create_answer_chain()`
4. ✅ Create `ResearchAgentWrapper` class
5. ✅ Create `initialize_chains()` function
6. ✅ Update node functions to match copy file style
7. ✅ Update graph.py routing logic
8. ✅ Test with simple conversation

---

## Questions Before Implementation

1. **Summarization**: Should I create a separate Summarization Agent wrapper too, or just a simple summarize function that calls the LLM directly?

2. **Token Threshold**: Where to call token check? After every answer or separate node?

3. **State Structure**: Keep `chat_history_summarized` as `List[BaseMessage]` or change to `str` after first summarization?

4. **Research Agent**: Does it already exist? What's its input/output state structure?

Let me know answers to these, then I'll implement!
