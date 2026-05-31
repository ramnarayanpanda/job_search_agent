# Resume Builder Agent - Implementation Documentation

**Agent Type**: Worker Agent  
**Integration Patterns**: Handoff (for Summarization)  
**Purpose**: Help users build professional resumes with smart LLM-driven data collection

---

## Architecture Overview

### Agent Role
- **Worker Agent**: User-facing agent that handles resume building and resume writing questions
- **Stateful**: Maintains conversation history, resume details, and collection state across multiple turns
- **Multi-Flow**: Routes between simple resume questions, resume building, and exit based on user intent
- **Smart Collection**: LLM intelligently collects resume details, asks questions when needed, guesses transparently when appropriate

### Integration with Infrastructure Agents
- **Summarization Agent**: Integrated via **Handoff** pattern (explicit delegation with full state)

### Key Difference from Interview Prep Agent
- **LLM Does the Smart Work**: Unlike Interview Prep which has simple answer nodes, Resume Builder's `build_resume` node delegates all intelligence to the LLM via detailed prompts
- **Iterative Collection**: LLM returns both `question_to_user` AND `resume_details`, enabling smart loops without hardcoded validation logic
- **Prompt-Driven**: The prompts (especially `build_resume_prompt`) are CRITICAL - they control how the LLM collects, validates, and guesses information

---

## File Structure

```
src/agents/resume_builder/
├── state.py          # ResumeBuilderState TypedDict
├── chains.py         # Chain definitions + LLM helper
├── nodes.py          # Node implementations (router, answer, build, token check, handoff, exit)
└── graph.py          # LangGraph workflow
```

---

## State Definition

**File**: `state.py`

### `ResumeBuilderState` (TypedDict)
State container for resume building workflow.

**CORE Fields** (same as Interview Prep):
- `chat_history: List[BaseMessage]` - Full conversation history for this worker agent
- `chat_history_summarized: List[BaseMessage]` - Shortened conversation for LLM calls (becomes single summary after summarization)
- `user_id: str` - User identifier
- `session_id: str` - Session identifier

**ROUTING Fields**:
- `routing_decision: str` - Routing decision from router node
  - Possible values: `"Answer Simple Question"`, `"Build Resume"`, `"Non-Resume Question"`

**STATUS Fields**:
- `agent_status: str` - Agent status: `"active"`, `"completed"`, `"error"`
- `next_action: str` - Next action after completion: `"continue"`, `"return_to_orchestrator"`

**RESUME-SPECIFIC Fields** (new additions):
- `resume_file_path: Optional[str]` - Path to uploaded resume file (PDF/DOCX)
- `current_resume_details: Optional[str]` - Parsed text from uploaded resume
- `collected_details: Dict[str, str]` - Resume details collected by LLM across multiple turns
- `resume_format: str` - Resume format to use (default: "format1")
- `pdf_path: Optional[str]` - Path to generated resume PDF

---

## Chains & Helpers

**File**: `chains.py`

### Pydantic Models

#### `RouterOutput`
Structured output model for routing decisions.

**Fields**:
- `routing_decision: str` - One of: `"Answer Simple Question"`, `"Build Resume"`, `"Non-Resume Question"`

#### `AnswerOutput`
Structured output model for resume writing questions.

**Fields**:
- `answer: str` - Answer to resume writing question (formatting, best practices, etc.)

#### `BuildResumeOutput` ⭐ **MOST CRITICAL MODEL**
Structured output model for smart resume collection.

**Fields**:
- `question_to_user: str` - Question to ask user for missing details. **Empty string if all details collected.**
- `resume_details: Dict[str, str]` - Dictionary with collected/guessed resume details. Keys: name, title, email, phone, github, linkedin, summary, experience, skills, education, projects, certifications

**Why Two Fields?**
- Enables iterative collection: LLM can ask questions AND update details in same call
- LLM decides when to ask vs when to guess vs when it's ready
- No hardcoded validation logic - LLM handles all intelligence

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
1. Load prompt from `config/prompts.yaml` → `resume_builder.router_prompt`
2. Create ChatPromptTemplate with system prompt + placeholder for chat_history_summarized
3. Get LLM via `get_llm_for_agent("resume_builder")`
4. Apply `.with_structured_output(RouterOutput)` for Pydantic validation
5. Create chain: `prompt | structured_llm`

**Returns**: Chain that outputs `RouterOutput` object

#### `create_answer_chain()`
Create answer chain with structured output.

**Process**:
1. Load prompt from `config/prompts.yaml` → `resume_builder.answer_simple_question_prompt`
2. Create ChatPromptTemplate with system prompt + placeholder for chat_history_summarized
3. Get LLM via `get_llm_for_agent("resume_builder")`
4. Apply `.with_structured_output(AnswerOutput)` for Pydantic validation
5. Create chain: `prompt | structured_llm`

**Returns**: Chain that outputs `AnswerOutput` object

#### `create_build_resume_chain()`
Create build resume chain with structured output - **THE SMART CHAIN**.

**Process**:
1. Load prompt from `config/prompts.yaml` → `resume_builder.build_resume_prompt`
2. Create ChatPromptTemplate with system prompt + placeholder for chat_history_summarized
3. Get LLM via `get_llm_for_agent("resume_builder")`
4. Apply `.with_structured_output(BuildResumeOutput)` for Pydantic validation
5. Create chain: `prompt | structured_llm`

**Returns**: Chain that outputs `BuildResumeOutput` object (question_to_user + resume_details)

**Why This Chain is Special**:
- Prompt has detailed rules about not imagining details, being transparent about guessing
- Prompt receives ALL context: conversation, uploaded resume, required fields, already collected details
- LLM does all the intelligence: asking, validating, guessing, deciding when ready
- No hardcoded logic needed in node - just call chain and handle output

---

## Nodes

**File**: `nodes.py`

### Global Variables
- `router_chain` - Initialized once via `initialize_chains()`
- `answer_chain` - Initialized once via `initialize_chains()`
- `build_resume_chain` - Initialized once via `initialize_chains()`

### Functions

#### `initialize_chains()`
Initialize all chains once before graph creation.

**Process**:
1. Call `create_router_chain()` → store in global `router_chain`
2. Call `create_answer_chain()` → store in global `answer_chain`
3. Call `create_build_resume_chain()` → store in global `build_resume_chain`

#### `node_router(state: ResumeBuilderState) -> str`
Route user question to appropriate handler.

**Process**:
1. Invoke `router_chain.invoke({'chat_history_summarized': state['chat_history_summarized']})`
2. Extract `routing_decision` from `RouterOutput`
3. Update `state['routing_decision']`
4. Map decision to next node:
   - `"Non-Resume Question"` → return `"node_exit"`
   - `"Answer Simple Question"` → return `"node_answer_simple"`
   - `"Build Resume"` → return `"node_build_resume"`
   - Default fallback → return `"node_answer_simple"`

**Input**: `state['chat_history_summarized']`  
**Output**: Updates `state['routing_decision']`, returns next node name

#### `node_answer_simple_question(state: ResumeBuilderState)`
Answer resume writing questions (formatting, best practices, etc.).

**Process**:
1. Invoke `answer_chain.invoke({'chat_history_summarized': state['chat_history_summarized']})`
2. Extract `answer` from `AnswerOutput`
3. Append `AIMessage(content=answer)` to both `chat_history_summarized` and `chat_history`
4. Print answer to console
5. Get user input via `input()`
6. Append `HumanMessage(content=user_input)` to both histories

**Input**: `state['chat_history_summarized']`  
**Output**: Appends answer + user input to both histories

#### `node_build_resume(state: ResumeBuilderState)` ⭐ **THE SMART NODE**
Build resume via intelligent LLM-driven collection.

**This is the core node where all the magic happens. The LLM does all the smart work:**

**Step 1: Parse Uploaded Resume (if exists)**
- Check if `state['resume_file_path']` exists
- If yes:
  - Create `DocumentParser()` instance
  - Call `parser.parse(resume_file_path)` → get parsed text
  - Store in `state['current_resume_details']`
- If no:
  - Set `current_resume_details = None`

**Step 2: Get Required/Optional Fields**
- Create `ResumeCreator("format1")` instance
- Extract `required_fields` from creator config (name, email, phone, etc.)
- Define `optional_fields` (projects, certifications, etc.)

**Step 3: Prepare Context for LLM**
- Load `build_resume_prompt` template from prompts.yaml
- Format prompt with placeholders:
  - `{required_fields}` - Fields that MUST be collected
  - `{optional_fields}` - Fields that are nice to have
  - `{current_resume_details}` - Parsed resume text (or "No resume uploaded")
  - `{collected_details}` - Already collected details from previous iterations
- Create temporary ChatPromptTemplate with formatted prompt + chat_history_summarized placeholder
- Get LLM with structured output: `llm.with_structured_output(BuildResumeOutput)`
- Create temporary chain: `temp_prompt | structured_llm`

**Step 4: Invoke Smart Chain**
- Call `temp_chain.invoke({'chat_history_summarized': state['chat_history_summarized']})`
- Extract `question_to_user` and `resume_details` from `BuildResumeOutput`
- Update `state['collected_details']` with new/updated resume_details (merge)

**Step 5a: If LLM Asks Question (question_to_user is NOT empty)**
- Append `AIMessage(content=question_to_user)` to both histories
- Print question to console
- Get user response via `input()`
- Append `HumanMessage(content=user_response)` to both histories
- Return state → Router will route back to build_resume → Loop continues

**Step 5b: If All Details Collected (question_to_user IS empty)**
- All required details collected - ready to generate PDF!
- Create timestamp for unique filename
- Define output path: `data/artifacts/{user_id}/resumes/resume_{timestamp}.pdf`
- Call `creator.generate_resume(resume_details, output_path)`
- If success:
  - Store `state['pdf_path']`
  - Create success message with PDF path
- If failure:
  - Create error message with failure reason
- Append message to both histories
- Print message to console
- Get user input via `input()`
- Append user input to both histories
- Return state

**Input**: `state['chat_history_summarized']`, `state['resume_file_path']`, `state['collected_details']`  
**Output**: Either loops back for more details OR generates PDF and returns

**Why This Node is Smart**:
- LLM handles all validation logic (no hardcoded checks)
- LLM decides when to ask, when to guess, when ready
- LLM is transparent about guessing (told via prompt)
- Node just orchestrates: parse → call LLM → handle output
- Iterative collection without complex state machines

#### `node_check_tokens(state: ResumeBuilderState) -> str`
Check token count and route to summarization if needed.

**Process**:
1. Count tokens via `count_message_tokens(state['chat_history'])`
2. Get threshold from config: `config.get_agent_config("resume_builder").get("summary_threshold", 5000)`
3. Compare token count to threshold
4. If exceeded:
   - Update `state['routing_decision'] = "node_handoff_summarizer"`
   - Return `"node_handoff_summarizer"`
5. Else:
   - Update `state['routing_decision'] = "node_router"`
   - Return `"node_router"`

**Input**: `state['chat_history']`  
**Output**: Returns next node name based on token threshold

#### `node_handoff_summarizer(state: ResumeBuilderState)`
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
       "agent_name": "resume_builder",
       "save_to_db": True,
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

#### `node_exit(state: ResumeBuilderState)`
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

### `create_resume_builder_agent()`
Create and compile Resume Builder Agent workflow.

**Workflow Structure**:
```
Entry → router → [conditional: answer_simple | build_resume | exit]
                      ↓              ↓
                 check_tokens ← check_tokens
                      ↓
        [conditional: handoff_summarizer | router]
                      ↓
                   router (loop back)
                      
exit → END
```

**Nodes**:
- `router` - Route user question (answer simple | build resume | exit)
- `answer_simple` - Answer resume writing questions
- `build_resume` - Smart LLM-driven resume collection + PDF generation
- `check_tokens` - Check if summarization needed
- `handoff_summarizer` - Hand off to Summarization Agent
- `exit` - Exit to orchestrator

**Conditional Edges**:
1. **After router**:
   - `state['routing_decision']` maps to:
     - `"node_answer_simple"` → go to `answer_simple`
     - `"node_build_resume"` → go to `build_resume`
     - `"node_exit"` → go to `exit`

2. **After check_tokens**:
   - `state['routing_decision']` maps to:
     - `"node_handoff_summarizer"` → go to `handoff_summarizer`
     - `"node_router"` → go to `router`

**Linear Edges**:
- `answer_simple` → `check_tokens`
- `build_resume` → `check_tokens`
- `handoff_summarizer` → `router` (loop back after summarization)
- `exit` → `END`

**Entry Point**: `router`

**Returns**: Compiled StateGraph

---

## Key Design Patterns

### 1. **LLM Does the Smart Work (Most Important)**
- Unlike traditional state machines with hardcoded validation, the LLM handles:
  - Deciding what details are missing
  - Asking clear questions to user
  - Guessing from conversation context when appropriate (with transparency)
  - Validating collected details
  - Determining when all required fields are ready
- This is enabled by:
  - Detailed prompts with explicit rules
  - Structured output with two fields (question_to_user + resume_details)
  - Rich context (conversation + uploaded resume + collected details)

### 2. **Two-Field Output Pattern**
- `BuildResumeOutput` has TWO fields that work together:
  - `question_to_user`: Empty = ready to generate PDF, Not empty = need more details
  - `resume_details`: Always returns current state of all fields
- This enables natural iteration without complex state tracking:
  - LLM updates details on every call
  - LLM decides whether to ask or proceed
  - Node just checks if question is empty

### 3. **Transparent Guessing**
- Prompt explicitly tells LLM:
  - "If guessing from conversation, TELL the user you're guessing"
  - "Give user a chance to correct your guesses"
  - "Don't imagine or make up details"
- This builds trust and gives user control

### 4. **Context Accumulation**
- Each iteration, LLM receives:
  - Full conversation history (chat_history_summarized)
  - Uploaded resume details (if exists)
  - Previously collected details (accumulated across turns)
  - Required/optional field lists
- This enables LLM to make smart decisions without asking redundant questions

### 5. **Resume Parsing Integration**
- If user uploads resume at start of conversation:
  - Parse with DocumentParser before first build_resume call
  - Pass parsed text to LLM as context
  - LLM can extract many details automatically
  - Only asks for missing/unclear details
- Reduces user friction significantly

### 6. **Universal Input: chat_history_summarized**
- Same as Interview Prep pattern
- All LLM chains receive `chat_history_summarized` as input
- Consistent across all agents

### 7. **Dual History Management**
- Same as Interview Prep pattern
- `chat_history`: Full conversation
- `chat_history_summarized`: Shortened for LLM calls
- After summarization: chat_history_summarized becomes single summary, chat_history cleared

### 8. **Token Management with Loop**
- Same as Interview Prep pattern
- After answering/building → check tokens
- If exceeded → handoff to summarizer → loop back to router
- Enables infinite conversation

### 9. **Structured Output Throughout**
- `RouterOutput`, `AnswerOutput`, `BuildResumeOutput` Pydantic models
- Guarantees valid LLM responses
- Type-safe field access

---

## Configuration

### Settings (config/settings.yaml)
```yaml
agents:
  resume_builder:
    model: azure-chat-completions-gpt-5-2-2-2025-12-11-sandbox
    temperature: 0.7
    max_tokens: 4000
    summary_threshold: 5000
```

### Prompts (config/prompts.yaml) - **CRITICAL**

#### `router_prompt`
Routes to: Answer Simple Question | Build Resume | Non-Resume Question

#### `answer_simple_question_prompt`
Answers resume writing questions with best practices and actionable advice.

#### `build_resume_prompt` ⭐ **MOST CRITICAL PROMPT**
This prompt controls the entire smart collection behavior.

**Key Sections**:

1. **CRITICAL RULES** (explicitly tells LLM how to behave):
   - DO NOT IMAGINE OR MAKE UP ANY DETAILS
   - When guessing from conversation: tell user explicitly, give chance to correct
   - Asking for missing details: first time polite, second time explain why needed, third time guess with transparency
   - Required fields vs optional fields (from config)

2. **AVAILABLE CONTEXT** (what LLM receives):
   - A. Conversation History: {chat_history_summarized}
   - B. Current Resume (if uploaded): {current_resume_details}
   - C. Already Collected Details: {collected_details}

3. **OUTPUT FORMAT** (two-field structure):
   - question_to_user: Ask if need more info, tell if guessing, empty if ready
   - resume_details: Fill all fields (empty string for missing)

4. **EXAMPLES** (shows LLM how to behave):
   - Example 1: First time asking for missing details
   - Example 2: Guessing from conversation with transparency
   - Example 3: All details collected (empty question)

**Why This Prompt is Critical**:
- It's the ONLY place where collection logic is defined
- LLM follows these rules for all decisions
- Changing prompt = changing agent behavior (no code changes needed)
- Examples teach LLM the exact output format expected

---

## Resume Creator Integration

**File**: `src/parsers/resume_creator.py`

### How Build Node Uses ResumeCreator

**Step 1: Get Required Fields**
```python
from src.parsers.resume_creator import ResumeCreator
creator = ResumeCreator("format1")
required_fields = creator.required_fields  # From config
```

**Step 2: Format Prompt with Fields**
- Pass `required_fields` to prompt as context
- LLM knows what fields MUST be collected

**Step 3: Generate PDF When Ready**
```python
result = creator.generate_resume(resume_details, output_path)
if result['success']:
    pdf_path = result['pdf_path']
else:
    error = result['error']
```

**ResumeCreator Methods Used**:
- `__init__(format_name)` - Loads config, sets required_fields
- `generate_resume(resume_data, output_path)` - Validates required fields, generates PDF via XeLaTeX

---

## Document Parser Integration

**File**: `src/parsers/document_parser.py`

### How Build Node Uses DocumentParser

**When**: User uploads resume at conversation start

**Process**:
```python
from src.parsers.document_parser import DocumentParser
parser = DocumentParser()
parsed = parser.parse(state['resume_file_path'])
current_resume_details = parsed.get('text', '')
```

**What LLM Receives**:
- Parsed resume text in `{current_resume_details}` placeholder
- LLM can extract name, email, experience, skills, etc. from this text
- Only asks for missing/unclear details

**Benefit**:
- User doesn't have to re-type everything from their existing resume
- LLM intelligently extracts what it can
- User just confirms/corrects

---

## Variable Naming Conventions

- `router_chain`, `answer_chain`, `build_resume_chain` - Global chain instances
- `result_obj` - Pydantic output from chain invocation
- `routing_decision` - Router's decision string
- `answer` - Answer content from answer chain
- `question_to_user` - Question LLM asks user (empty if ready)
- `resume_details` - Dict with collected resume fields
- `current_resume_details` - Parsed text from uploaded resume
- `required_fields` - List of required resume fields from config
- `optional_fields` - List of optional resume fields
- `user_inp` / `user_response` - User input from `input()` call
- `creator` - ResumeCreator instance
- `parser` - DocumentParser instance
- `summarizer` - Summarization agent instance
- `summarization_input` - State dict for summarization handoff
- `summary_message` - Received summary AIMessage

---

## Flow Examples

### Example 1: Simple Resume Question
```
User: "How long should my resume be?"
↓
router → "Answer Simple Question"
↓
answer_simple → LLM answers "1-2 pages for most roles..." → append to histories → get user input
↓
check_tokens → under threshold
↓
router → (next question)
```

### Example 2: Build Resume - First Iteration (No Upload)
```
User: "Help me build a resume"
↓
router → "Build Resume"
↓
build_resume:
  Step 1: No resume uploaded → current_resume_details = None
  Step 2: Get required_fields from config
  Step 3: Prepare context with conversation, required fields
  Step 4: Call build_resume_chain
  LLM Output: {
    "question_to_user": "I'd be happy to help! Let's start with your name and email address.",
    "resume_details": {...all empty...}
  }
  Step 5a: question_to_user NOT empty → ask user → get input → loop back
↓
check_tokens → under threshold
↓
router → routes back to build_resume
```

### Example 3: Build Resume - With Uploaded Resume
```
User: "Build my resume" [resume.pdf uploaded]
↓
router → "Build Resume"
↓
build_resume:
  Step 1: Resume file exists → parse with DocumentParser
    Extracted: "John Doe, john@email.com, Software Engineer at Google..."
  Step 2: Get required_fields
  Step 3: Prepare context with conversation + parsed resume + required fields
  Step 4: Call build_resume_chain
  LLM Output: {
    "question_to_user": "Based on your resume, I'm guessing you're a Senior Software Engineer - is that the title you want? Also, I don't see a phone number, could you provide that?",
    "resume_details": {
      "name": "John Doe",
      "email": "john@email.com",
      "title": "Senior Software Engineer",
      "phone": "",
      ...extracted details from resume...
    }
  }
  Step 5a: question_to_user NOT empty → ask user
↓
User: "Yes, Senior SWE. Phone: 123-456-7890"
↓
router → routes back to build_resume
↓
build_resume:
  Step 4: Call build_resume_chain again with updated conversation
  LLM Output: {
    "question_to_user": "",
    "resume_details": {
      "name": "John Doe",
      "email": "john@email.com",
      "title": "Senior Software Engineer",
      "phone": "123-456-7890",
      ...all fields filled...
    }
  }
  Step 5b: question_to_user IS empty → Generate PDF!
    Call creator.generate_resume(resume_details, output_path)
    Success → Show PDF path → Get user input
↓
check_tokens → under threshold
↓
router → (user can ask more questions or exit)
```

### Example 4: Build Resume - LLM Guessing with Transparency
```
User: "I'm a data scientist with 5 years experience at Meta"
↓
router → "Build Resume"
↓
build_resume:
  Step 4: Call build_resume_chain
  LLM Output: {
    "question_to_user": "Based on our conversation, I'm guessing your title is 'Data Scientist' and you worked at Meta for 5 years. I still need your email and phone number though!",
    "resume_details": {
      "name": "",
      "title": "Data Scientist",
      "experience": "Data Scientist at Meta (5 years)",
      "email": "",
      "phone": "",
      ...
    }
  }
  Step 5a: LLM is transparent about guessing + asks for missing details
```

### Example 5: Token Threshold Exceeded
```
User: (continues asking resume questions and building multiple resumes)
↓
... (multiple answer/build cycles)
↓
check_tokens → OVER threshold (>5000 tokens)
↓
handoff_summarizer → create summarizer → invoke → receive summary
↓
Update: chat_history_summarized = [summary], chat_history = []
↓
router → (continue with fresh context, collected_details preserved)
```

### Example 6: Exit Flow
```
User: "Can you help me find jobs?"
↓
router → "Non-Resume Question"
↓
exit → set status='completed', next_action='return_to_orchestrator'
↓
END → Orchestrator routes to Job Search Agent
```

---

## Error Handling

1. **Router Fallback**:
   - If routing decision doesn't match known values, default to `node_answer_simple`

2. **Resume Parsing**:
   - If parsing fails, set `current_resume_details = None`
   - LLM proceeds without uploaded resume context
   - Logged as error but doesn't stop flow

3. **PDF Generation**:
   - ResumeCreator returns `{"success": bool, "pdf_path": str, "error": str}`
   - If success: show PDF path to user
   - If failure: show error message, user can retry

4. **Chain Invocations**:
   - All chain calls can throw exceptions (handled by LangChain)
   - Structured output ensures valid Pydantic models or error

---

## Testing

**Test File**: `tests/test_resume_builder_agent.py`

**Tests**:
1. **Component Initialization**: Tests LLM creation, all 3 chains initialize successfully
2. **Router Chain**: Tests 3 routing scenarios with actual LLM calls:
   - "How should I format my resume?" → Answer Simple Question ✅
   - "Help me build a resume" → Build Resume ✅
   - "How to prepare for coding interviews?" → Non-Resume Question ✅
3. **Agent Creation**: Tests graph creation and initial state setup

**All 3 Tests Passed** ✅

**Sample Test**:
```python
agent = create_resume_builder_agent()

state = {
    "chat_history": [HumanMessage(content="Help me build a resume")],
    "chat_history_summarized": [HumanMessage(content="Help me build a resume")],
    "user_id": "test_user",
    "session_id": "test_session",
    "routing_decision": "",
    "agent_status": "active",
    "next_action": "continue",
    "resume_file_path": None,
    "current_resume_details": None,
    "collected_details": {},
    "resume_format": "format1",
    "pdf_path": None
}

# agent.invoke(state) would run full workflow
```

---

## Integration Points

### With Summarization Agent
**Location**: `node_handoff_summarizer()` in `nodes.py`

**Pattern**: Handoff
- Create agent instance
- Prepare full input state with `save_to_db=True`, `agent_name="resume_builder"`
- Invoke and receive result
- Update state with summary, clear full history
- Resume details (`collected_details`) are preserved across summarization

### With Resume Creator Utility
**Location**: `node_build_resume()` in `nodes.py`

**Pattern**: Direct utility call
- Import ResumeCreator class
- Get required_fields for prompt context
- Call `generate_resume()` when LLM says ready
- Handle success/failure result

### With Document Parser Utility
**Location**: `node_build_resume()` in `nodes.py`

**Pattern**: Direct utility call
- Import DocumentParser class
- Parse uploaded resume if exists
- Extract text for LLM context
- Handle parsing failures gracefully

---

## Future Enhancements

### 1. Replace `input()` with Message Queue
Currently uses blocking `input()` for user interaction. Could be replaced with:
- Async message handling
- WebSocket for real-time chat
- Message queue for multi-user support

### 2. Multiple Resume Formats
Currently hardcoded to "format1". Could:
- Ask user to choose format
- Add more templates in `data/artifacts/resume_formats/`
- Update config with format-specific required fields

### 3. Resume Preview Before PDF
- Generate markdown preview of resume
- Show to user before PDF generation
- Allow edits before final PDF

### 4. Save Resume Details to Database
- Store `collected_details` in database
- Enable users to update existing resume
- Track version history

### 5. Smart Field Extraction
- Use specialized LLM for resume parsing
- Extract structured fields (not just text)
- Higher accuracy for uploaded resume parsing

### 6. Iterative Refinement
- After PDF generation, allow user to request changes
- LLM can update specific fields
- Regenerate PDF with updates

---

## Key Takeaways

### What Makes This Agent Unique

1. **Prompt-Driven Intelligence**:
   - All validation, guessing, and decision logic in prompts (not code)
   - Easier to modify behavior (just update prompts)
   - LLM handles edge cases naturally

2. **Two-Field Output Pattern**:
   - `question_to_user` + `resume_details` enable natural iteration
   - No complex state machines needed
   - LLM controls flow

3. **Transparency First**:
   - LLM explicitly told to be transparent about guessing
   - Builds user trust
   - Gives user control

4. **Context Accumulation**:
   - Each iteration builds on previous
   - LLM gets smarter as conversation progresses
   - Doesn't ask redundant questions

5. **Resume Parsing Integration**:
   - Significantly reduces user friction
   - LLM extracts what it can from uploaded resume
   - Only asks for missing details

### Comparison with Interview Prep Agent

**Similarities**:
- Same graph structure (router → handler → check_tokens → handoff/router)
- Same state management (dual history, token threshold)
- Same integration patterns (handoff for summarization)
- Same chain creation pattern (structured output)

**Differences**:
- Interview Prep: Simple answer nodes with straightforward LLM calls
- Resume Builder: Complex build node with LLM doing validation/collection
- Interview Prep: Wrapper pattern for Research Agent
- Resume Builder: No wrapper needed, but integrates with utilities (parser, creator)
- Resume Builder: Iterative collection via two-field output
- Resume Builder: Prompts are MORE critical (control all intelligence)

---

## Summary

**Agent Type**: Worker (user-facing)  
**Integration**: Handoff (Summarization), Direct utility calls (Resume Creator, Document Parser)  
**Input**: User questions/requests via `chat_history_summarized`  
**Output**: Resume writing advice, generated resume PDFs, conversation management  
**Key Features**: 2-way routing, smart LLM-driven collection, transparent guessing, resume parsing, PDF generation, dual history, token management  
**Code Pattern**: Chains → Nodes → Graph, global chain initialization, Pydantic structured output, prompt-driven intelligence  
**Critical Component**: `build_resume_prompt` - controls all collection logic and LLM behavior
