# Phase 7: Interview Prep Agent - REVISED Implementation Plan

**Goal**: Build interview preparation agent with research capabilities and proper context management

**Duration**: 3-4 days

**Status**: 📋 Ready for Implementation (REVISED)

**Type**: Worker Agent (Domain-Specific)

**Dependencies**: Phase 5 (Research Agent), Phase 6 (Summarization Agent)

---

## Context

The Interview Prep Agent helps users prepare for technical interviews by:
- Answering technical questions with detailed explanations
- Conducting deep research on advanced/recent topics via Research Agent
- Managing conversation context (retrieval from past sessions + summarization when >5k tokens)
- Routing non-interview questions back to orchestrator

---

## What's Correct in Original Flow ✅

1. Router classification (simple/research/other) ✓
2. Research subgraph for deep topics ✓
3. Token count check after answer/research ✓
4. User feedback loop ✓
5. Summarization placement is correct ✓

---

## Issues Fixed in This Revision ⚠️

### Issue 1: "Any other question" path was unclear
**Fix**: Added explicit **"route_to_orchestrator"** path for non-interview questions

### Issue 2: Context retrieval approach
**Fix**: Use **utility function** with LLM-generated search queries, not separate nodes

### Issue 3: No explicit exit condition
**Fix**: Added detection for "I'm done", "exit", "switch topic" → routes to orchestrator

### Issue 4: No error handling
**Fix**: Added error handling in all nodes with graceful fallback

---

## State Definition

### InterviewPrepState (TypedDict)

```python
from typing import TypedDict, List, Optional
from langchain_core.messages import BaseMessage

class InterviewPrepState(TypedDict):
    # CORE
    chat_history: List[BaseMessage]
    """Full conversation history for this worker agent."""
    
    chat_history_summarized: Optional[str]
    """Summarized context received from orchestrator."""
    
    user_id: str
    """User identifier."""
    
    session_id: str
    """Session identifier."""
    
    # TOKEN MANAGEMENT
    token_count: int
    """Current conversation token count."""
    
    # RESEARCH INTEGRATION (Phase 5)
    research_query: Optional[str]
    """Research request extracted from user message."""
    
    research_results: Optional[str]
    """Synthesized research summary from Research Agent."""
    
    research_sources: Optional[List[str]]
    """Research sources/URLs."""
    
    # ROUTING
    routing_decision: str
    """Next action: 'simple_tech' | 'research' | 'non_interview' | 'exit'"""
    
    # STATUS
    agent_status: str
    """Agent status: 'active' | 'completed' | 'error'"""
    
    next_action: str
    """Next action after completion: 'continue' | 'return_to_orchestrator'"""
```

---

## Corrected & Improved Flow

```
Entry Point (from orchestrator with chat_history + chat_history_summarized)
    ↓
[router] → Classify: simple_tech | research | non_interview | exit
    ↓
    ├──> simple_tech → [answer_simple_question] (uses context_retrieval_util if needed)
    ├──> research → [prepare_research] → [research_subgraph] → [present_research_results]
    ├──> non_interview → [route_to_orchestrator] → END
    └──> exit → [route_to_orchestrator] → END
         ↓
[check_tokens] → Count tokens
    ↓
(>5k?) ──YES──> [handoff_to_summarizer] → Summarization Agent → [receive_summary]
    ↓
   NO
    ↓
[user_feedback] → Show answer, ask for input
    ↓
[router] (loop back)

NOTE: When returning to orchestrator, worker sends full chat_history back.
Orchestrator appends worker's chat_history to its chat_history_summarized.

---

## Node Specifications

### Context Retrieval Utility (Not a Node)

**Note**: Context retrieval is handled via utility function, NOT separate nodes.

**Implementation**:
```python
# src/utils/context_retrieval_util.py

def retrieve_relevant_context(
    user_message: str,
    user_id: str,
    agent_name: str,
    llm
) -> Optional[List[str]]:
    """
    Use LLM to generate semantic search query, then retrieve from ChromaDB.
    
    Args:
        user_message: Latest user message
        user_id: User ID for filtering
        agent_name: Agent name for filtering
        llm: LLM instance for query generation
        
    Returns:
        List of retrieved context chunks, or None if not needed
    """
    from src.db_utils.vector_db import VectorDB
    
    # Step 1: Ask LLM if context retrieval is needed
    check_prompt = f"""Does this user message reference past conversations or require historical context?
    
User message: {user_message}

Respond with ONLY 'yes' or 'no'."""
    
    response = llm.invoke([HumanMessage(content=check_prompt)])
    needs_context = response.content.strip().lower() == "yes"
    
    if not needs_context:
        return None
    
    # Step 2: Generate semantic search query
    query_prompt = f"""Generate a semantic search query to find relevant past context for this user message.

User message: {user_message}

Generate a concise search query (1-2 sentences) that captures what context is needed."""
    
    response = llm.invoke([HumanMessage(content=query_prompt)])
    search_query = response.content.strip()
    
    # Step 3: Retrieve from ChromaDB
    vector_db = VectorDB()
    results = vector_db.retrieve(
        query=search_query,
        metadata_filters={
            "user_id": user_id,
            "agent_name": agent_name,
            "source_type": "message"
        },
        top_k=3
    )
    
    context_chunks = [r["content"] for r in results]
    logger.info(f"Retrieved {len(context_chunks)} context chunks using query: {search_query}")
    
    return context_chunks if context_chunks else None
```

---

### Node 1: router

**Input**: `state["chat_history"]`, `state["chat_history_summarized"]`

**Logic**:
1. Classify user question into categories
2. Categories: `simple_tech` | `research` | `non_interview` | `exit`
3. Use LLM with classification prompt
4. Set `state["routing_decision"]`

**Classification Criteria**:
- **simple_tech**: Direct technical questions LLM can answer (closures, OOP, algorithms)
- **research**: Deep dive, recent advancements, PhD-level topics, "what's new in X"
- **non_interview**: Resume help, job search, unrelated topics
- **exit**: "done", "exit", "switch topic", "go back"

**Implementation**:
```python
def router(state: InterviewPrepState) -> InterviewPrepState:
    from src.llm.llm_factory import LLMFactory
    from src.utils.config_loader import get_config
    
    config = get_config()
    llm = LLMFactory.create_provider("interview_prep", config)
    
    latest_message = state["chat_history"][-1].content
    
    prompt = f"""Classify the following user message into ONE category:

Categories:
- "simple_tech": Direct technical questions (e.g., "Explain closures", "What is OOP?")
- "research": Deep dive / recent advancements / PhD-level / "what's new in X"
  Examples: "Latest trends in AI", "Deep dive into React Server Components", "What's new in Python 3.12?"
- "non_interview": Resume building, job search, or unrelated topics
- "exit": User wants to end/switch topic (e.g., "I'm done", "exit", "switch", "go back")

User message: {latest_message}

Respond with ONLY the category name."""
    
    response = llm.invoke([HumanMessage(content=prompt)])
    classification = response.content.strip().lower()
    
    # Map to valid routing decisions
    valid_routes = ["simple_tech", "research", "non_interview", "exit"]
    if classification not in valid_routes:
        classification = "simple_tech"  # Default fallback
    
    state["routing_decision"] = classification
    logger.info(f"Router classified: {classification}")
    
    return state
```

---

### Node 2: answer_simple_question

**Input**: `state["chat_history"]`, `state["chat_history_summarized"]`

**Logic**:
1. Check if context retrieval needed using utility function
2. Build prompt with system message, context (if any), and conversation
3. LLM generates technical answer
4. Append AIMessage to `state["chat_history"]`

**Implementation**:
```python
def answer_simple_question(state: InterviewPrepState) -> InterviewPrepState:
    from src.llm.llm_factory import LLMFactory
    from src.utils.config_loader import get_config
    from src.utils.context_retrieval_util import retrieve_relevant_context
    
    config = get_config()
    llm = LLMFactory.create_provider("interview_prep", config)
    
    # Retrieve context if needed (utility function handles detection)
    latest_message = state["chat_history"][-1].content
    retrieved_context = retrieve_relevant_context(
        user_message=latest_message,
        user_id=state["user_id"],
        agent_name="interview_prep",
        llm=llm
    )
    
    # Build prompt
    prompt_messages = [
        SystemMessage(content="You are an expert technical interview coach.")
    ]
    
    # Add summarized context from orchestrator if available
    if state.get("chat_history_summarized"):
        prompt_messages.append(SystemMessage(
            content=f"[Previous context summary]: {state['chat_history_summarized']}"
        ))
    
    # Add retrieved context if available
    if retrieved_context:
        context_text = "\n\n[Retrieved Past Context]:\n" + "\n".join(retrieved_context)
        prompt_messages.append(HumanMessage(content=context_text))
    
    # Add current conversation
    prompt_messages.extend(state["chat_history"])
    
    # Generate answer
    response = llm.invoke(prompt_messages)
    
    # Append to conversation
    state["chat_history"].append(response)
    
    logger.info("Generated answer for simple technical question")
    return state
```

---

### Node 3: prepare_research

**Input**: `state["chat_history"][-1]`

**Logic**:
1. Extract research query from user message
2. Set `state["research_query"]`

**Implementation**:
```python
def prepare_research(state: InterviewPrepState) -> InterviewPrepState:
    latest_message = state["chat_history"][-1].content
    state["research_query"] = latest_message
    
    logger.info(f"Prepared research query: {latest_message[:50]}...")
    return state
```

---

### Node 4: research_subgraph

**Type**: Subgraph node (Phase 5 Research Agent)

**Input**: `state["research_query"]`

**Output**: 
- `state["research_results"]` = synthesized_summary
- `state["research_sources"]` = sources

**Integration**:
```python
# In graph.py
from src.agents.researcher.graph import create_research_agent

research_subgraph = create_research_agent()
workflow.add_node("researcher", research_subgraph)
```

---

### Node 5: present_research_results

**Input**: `state["research_results"]`, `state["research_sources"]`

**Logic**:
1. Format research results for user
2. Include sources if available
3. Add formatted response as AIMessage

**Implementation**:
```python
def present_research_results(state: InterviewPrepState) -> InterviewPrepState:
    research_summary = state.get("research_results", "No results available")
    sources = state.get("research_sources", [])
    
    # Format response
    response_text = f"{research_summary}\n\n"
    if sources:
        response_text += "**Sources**:\n"
        for i, source in enumerate(sources[:5], 1):  # Limit to 5 sources
            response_text += f"{i}. {source}\n"
    
    # Add to conversation
    state["chat_history"].append(AIMessage(content=response_text))
    
    logger.info("Presented research results to user")
    return state
```

---

### Node 6: check_tokens

**Input**: `state["chat_history"]`

**Logic**:
1. Count total tokens in conversation
2. If >5000, set routing to summarization
3. Otherwise, continue to user feedback

**Implementation**:
```python
def check_tokens(state: InterviewPrepState) -> InterviewPrepState:
    from src.utils.token_counter import count_message_tokens
    
    token_count = count_message_tokens(state["chat_history"])
    state["token_count"] = token_count
    
    if token_count > 5000:
        state["routing_decision"] = "summarize"
    else:
        state["routing_decision"] = "user_feedback"
    
    logger.info(f"Token count: {token_count}")
    return state
```

---

### Node 7: handoff_to_summarizer

**Input**: `state["chat_history"]`, `state["user_id"]`, `state["session_id"]`

**Logic**:
1. Prepare handoff to Summarization Agent (Phase 6)
2. Summarization agent will handle ChromaDB storage

**Implementation**:
```python
def handoff_to_summarizer(state: InterviewPrepState) -> InterviewPrepState:
    # Summarization agent receives full chat_history
    # No explicit handoff_context needed - data flows naturally
    
    logger.info("Preparing handoff to summarization agent")
    return state
```

---

### Node 8: receive_summary

**Input**: Summary result from Summarization Agent

**Logic**:
1. Receive summary from Summarization Agent
2. Replace `state["chat_history"]` with `[summary_message]`
3. Update `state["token_count"]`

**Implementation**:
```python
def receive_summary(state: InterviewPrepState, summary_result: dict) -> InterviewPrepState:
    # Summary agent returns summarized message
    summary_message = summary_result["summary_message"]
    
    state["chat_history"] = [summary_message]
    state["token_count"] = summary_result["summary_token_count"]
    
    logger.info(f"Received summary, new token count: {state['token_count']}")
    return state
```

---

### Node 9: route_to_orchestrator

**Input**: `state["routing_decision"]`

**Logic**:
1. Prepare state for return to orchestrator
2. Set agent_status and next_action
3. Worker returns full chat_history to orchestrator

**Implementation**:
```python
def route_to_orchestrator(state: InterviewPrepState) -> InterviewPrepState:
    state["agent_status"] = "completed"
    state["next_action"] = "return_to_orchestrator"
    
    # Add context message explaining routing
    if state["routing_decision"] == "non_interview":
        state["chat_history"].append(AIMessage(
            content="This question is outside interview prep. Routing to main assistant."
        ))
    
    logger.info("Routing back to orchestrator")
    
    # NOTE: Orchestrator will receive state["chat_history"] and append to its chat_history_summarized
    # No explicit handoff_context needed - natural flow
    
    return state
```

---

### Node 10: user_feedback

**Input**: Current state

**Logic**:
1. Present answer/results to user
2. Wait for user input
3. User input becomes next message in conversation

**Note**: This is typically handled by the chat interface, not a separate node in LangGraph. The graph waits for next user input naturally.

---

## Graph Implementation

```python
from langgraph.graph import StateGraph, END
from src.agents.researcher.graph import create_research_agent

def create_interview_prep_agent():
    workflow = StateGraph(InterviewPrepState)
    
    # Initialize Research Agent subgraph (Phase 5)
    research_subgraph = create_research_agent()
    
    # Add nodes
    workflow.add_node("router", router)
    workflow.add_node("answer_simple", answer_simple_question)
    workflow.add_node("prepare_research", prepare_research)
    workflow.add_node("researcher", research_subgraph)
    workflow.add_node("present_research", present_research_results)
    workflow.add_node("check_tokens", check_tokens)
    workflow.add_node("handoff_summarizer", handoff_to_summarizer)
    workflow.add_node("receive_summary", receive_summary)
    workflow.add_node("route_out", route_to_orchestrator)
    
    # Entry point
    workflow.set_entry_point("router")
    
    # Router conditional
    workflow.add_conditional_edges(
        "router",
        lambda state: state["routing_decision"],
        {
            "simple_tech": "answer_simple",
            "research": "prepare_research",
            "non_interview": "route_out",
            "exit": "route_out"
        }
    )
    
    # Simple answer flow
    workflow.add_edge("answer_simple", "check_tokens")
    
    # Research flow
    workflow.add_edge("prepare_research", "researcher")
    workflow.add_edge("researcher", "present_research")
    workflow.add_edge("present_research", "check_tokens")
    
    # Token check conditional
    workflow.add_conditional_edges(
        "check_tokens",
        lambda state: state["routing_decision"],
        {
            "summarize": "handoff_summarizer",
            "user_feedback": "router"  # Wait for next user input, loop back
        }
    )
    
    # Summarization flow (external handoff, then resume)
    workflow.add_edge("receive_summary", "router")
    
    # Exit
    workflow.add_edge("route_out", END)
    
    return workflow.compile()
```

---

## Error Handling

**Wrap all nodes**:
```python
def safe_node(node_func):
    def wrapper(state):
        try:
            return node_func(state)
        except Exception as e:
            logger.error(f"Error in {node_func.__name__}: {e}")
            state["agent_status"] = "error"
            state["error_message"] = str(e)
            state["next_action"] = "return_to_orchestrator"
            return state
    return wrapper

# Apply to all nodes
answer_simple_question = safe_node(answer_simple_question)
# ... etc
```

---

## Configuration

### config/settings.yaml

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

### config/prompts.yaml

```yaml
interview_prep:
  system_prompt: |
    You are an expert technical interview coach. Help users prepare by:
    - Answering technical questions clearly and accurately
    - Providing examples and analogies when helpful
    - Explaining concepts at appropriate depth
    - Supporting follow-up questions and clarifications
  
  classification_prompt: |
    [Already defined in router node above]
```

---

## Testing Checklist

- [ ] Context retrieval via utility function (LLM-generated queries)
- [ ] Simple technical Q&A with context if needed
- [ ] Research mode triggers correctly
- [ ] Summarization at 5k tokens
- [ ] Non-interview questions route to orchestrator
- [ ] Exit intent detection
- [ ] Error handling in all nodes
- [ ] Integration with Research Agent (Phase 5)
- [ ] Integration with Summarization Agent (Phase 6)
- [ ] Worker returns chat_history to orchestrator
- [ ] Orchestrator receives and appends worker's chat_history

---

## What's New in This Revision

1. ✅ **State Structure**: chat_history + chat_history_summarized (from orchestrator)
2. ✅ **Context Retrieval**: Utility function with LLM-generated search queries (not separate nodes)
3. ✅ **Natural Flow**: Context flows via chat_history, no explicit handoff_context
4. ✅ **Single DB Save**: Only orchestrator saves to database
5. ✅ **Explicit Exit Paths**: Exit intent detection
6. ✅ **Error Handling**: All nodes wrapped
7. ✅ **Completion Signals**: agent_status, next_action
8. ✅ **Improved Router**: 4 clear categories
9. ✅ **Worker Return**: Returns full chat_history to orchestrator

---

**Status**: Ready for Implementation ✅  
**Dependencies**: Phase 5 (Research Agent), Phase 6 (Summarization Agent)
