# Phase 8: Resume Builder Agent - Implementation Plan

**Goal**: Build resume builder agent with parsing, generation, and LaTeX output capabilities

**Duration**: 4-5 days

**Status**: 📋 Ready for Implementation

**Type**: Worker Agent (Domain-Specific)

**Dependencies**: Phase 3 (Document Parser), Phase 5 (Research Agent), Phase 6 (Summarization Agent)

---

## Context

The Resume Builder Agent helps users create and update professional resumes by:
- Parsing existing resumes (PDF/DOCX) to extract content
- Collecting missing information through guided conversation
- Generating resume content based on user's background and target role
- Outputting professional LaTeX/Overleaf format resumes
- Storing generated resumes as artifacts for later retrieval

---

## What's Correct in Original Flow ✅

1. 3-way classification (simple answer, update, build new) ✓
2. Resume parsing for existing resumes ✓
3. Config-driven resume formats ✓
4. User feedback loop ✓

---

## Issues Fixed in This Plan ⚠️

### Issue 1: **MISSING SUMMARIZATION!**
**Fix**: Added token count check after each major step (resume conversations get very long)

### Issue 2: No validation node
**Fix**: Added **"validate_required_fields"** node separate from generation

### Issue 3: Resume generation mixed with validation
**Fix**: Separated into distinct nodes: collect_details → validate → generate → save

### Issue 4: No artifact storage
**Fix**: Added **"save_resume"** node with proper file structure

### Issue 5: No error handling for parsing failures
**Fix**: Added try/catch with fallback to manual input

### Issue 6: Unclear completion signal
**Fix**: Added explicit `agent_status` and `artifact_path` in state

### Issue 7: Context retrieval approach
**Fix**: Use utility function with LLM-generated search queries, not separate nodes

### Issue 8: No exit path detection
**Fix**: Added exit intent detection

---

## State Definition

### ResumBuilderState (TypedDict)

```python
from typing import TypedDict, List, Optional, Dict
from langchain_core.messages import BaseMessage

class ResumeBuilderState(TypedDict):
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
    
    # RESUME DATA
    parsed_resume_content: Optional[str]
    """Content extracted from existing resume (if provided)."""
    
    resume_format: str
    """Chosen resume format (e.g., 'modern_tech', 'academic')."""
    
    collected_details: Dict[str, str]
    """User details collected during conversation.
    Keys: name, email, phone, skills, projects, experience, etc.
    """
    
    missing_required_fields: List[str]
    """Required fields still missing for chosen format."""
    
    resume_sections: Dict[str, str]
    """Generated content for each resume section.
    Keys match format requirements.
    """
    
    # ROUTING
    routing_decision: str
    """Next action: 'simple_answer' | 'update_resume' | 'build_new' | 'non_resume' | 'exit'"""
    
    # ARTIFACTS
    artifact_path: Optional[str]
    """Path to generated resume file."""
    
    resume_id: Optional[str]
    """UUID for this resume version."""
    
    # STATUS
    agent_status: str
    """Agent status: 'active' | 'completed' | 'error'"""
    
    next_action: str
    """Next action: 'continue' | 'return_to_orchestrator'"""
```

---

## Corrected & Improved Flow

```
Entry Point (from orchestrator with chat_history + chat_history_summarized)
    ↓
[router] → Classify: simple_answer | update_resume | build_new | non_resume | exit
    ↓
    ├──> simple_answer → [answer_resume_question] → [check_tokens]
    ├──> update_resume → [parse_existing_resume] → [collect_new_details] → [check_tokens]
    ├──> build_new → [select_format] → [collect_all_details] → [check_tokens]
    ├──> non_resume → [route_to_orchestrator] → END
    └──> exit → [route_to_orchestrator] → END
         ↓
[validate_required_fields] → Check against chosen format
    ↓
    ├──> missing_required → [ask_for_required] → [user_feedback] → [router]
    └──> all_present → [generate_resume_sections]
         ↓
[generate_latex_resume] → Create .tex file
    ↓
[save_resume_artifact] → Save to data/artifacts/{user_id}/resumes/
    ↓
[check_tokens] → (>5k? → summarization handoff)
    ↓
[user_feedback] → Show resume path, ask if changes needed
    ↓
[router] → (changes? → loop) | (done? → orchestrator)

NOTE: When returning to orchestrator, worker sends full chat_history back.
Orchestrator appends worker's chat_history to its chat_history_summarized.
Resume artifact path flows naturally via chat messages.
```

---

## Node Specifications

### Node 1: router

**Input**: `state["chat_history"]`, `state["chat_history_summarized"]`

**Logic**:
1. Classify user intent
2. Categories: `simple_answer` | `update_resume` | `build_new` | `non_resume` | `exit`

**Classification Criteria**:
- **simple_answer**: Questions about resume building (e.g., "How to write a good summary?", "What should I include?")
- **update_resume**: User has existing resume and wants to update it
- **build_new**: User wants to create resume from scratch
- **non_resume**: Interview prep, job search, unrelated topics
- **exit**: User wants to end/switch topic

**Implementation**:
```python
def router(state: ResumeBuilderState) -> ResumeBuilderState:
    from src.llm.llm_factory import LLMFactory
    from src.utils.config_loader import get_config
    
    config = get_config()
    llm = LLMFactory.create_provider("resume_builder", config)
    
    latest_message = state["chat_history"][-1].content
    
    prompt = f"""Classify the following user message into ONE category:

Categories:
- "simple_answer": Questions about resume writing (e.g., "How to write summary?", "What to include?")
- "update_resume": User wants to update/modify existing resume
- "build_new": User wants to build new resume from scratch
- "non_resume": Interview prep, job search, or unrelated topics
- "exit": User wants to end/switch topic (e.g., "I'm done", "exit")

User message: {latest_message}

Respond with ONLY the category name."""
    
    response = llm.invoke([HumanMessage(content=prompt)])
    classification = response.content.strip().lower()
    
    valid_routes = ["simple_answer", "update_resume", "build_new", "non_resume", "exit"]
    if classification not in valid_routes:
        classification = "simple_answer"
    
    state["routing_decision"] = classification
    return state
```

---

### Node 2: answer_resume_question

**Input**: `state["chat_history"]`, `state["chat_history_summarized"]`

**Logic**:
```python
def answer_resume_question(state: ResumeBuilderState) -> ResumeBuilderState:
    from src.llm.llm_factory import LLMFactory
    from src.utils.config_loader import get_config
    from src.utils.context_retrieval_util import retrieve_relevant_context
    
    config = get_config()
    llm = LLMFactory.create_provider("resume_builder", config)
    
    # Retrieve context if needed (utility function handles detection)
    latest_message = state["chat_history"][-1].content
    retrieved_context = retrieve_relevant_context(
        user_message=latest_message,
        user_id=state["user_id"],
        agent_name="resume_builder",
        llm=llm
    )
    
    prompt_messages = [
        SystemMessage(content="""You are an expert resume consultant. 
Help users with resume building questions, best practices, and formatting advice.""")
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
    
    prompt_messages.extend(state["chat_history"])
    
    response = llm.invoke(prompt_messages)
    state["chat_history"].append(response)
    
    return state
```

---

### Node 3: parse_existing_resume

**Input**: Resume file (from user or referenced)

**Logic**:
1. Use Phase 3 document parser to extract text
2. Extract structured data (name, email, skills, projects, etc.)
3. Store in `state["parsed_resume_content"]` and `state["collected_details"]`

**Implementation**:
```python
def parse_existing_resume(state: ResumeBuilderState) -> ResumeBuilderState:
    from src.parsers.pdfplumber_parser.document_parser import DocumentParser
    
    # Get resume file path from conversation or user upload
    # For now, assume it's been uploaded and path is available
    resume_path = state.get("resume_file_path")
    
    if not resume_path:
        # Ask user to upload
        state["chat_history"].append(AIMessage(
            content="Please upload your existing resume (PDF or DOCX format)."
        ))
        state["routing_decision"] = "wait_for_upload"
        return state
    
    try:
        parser = DocumentParser()
        parsed_content = parser.parse_document(resume_path)
        
        state["parsed_resume_content"] = parsed_content["text"]
        
        # Extract structured details using LLM
        extracted_details = extract_resume_details_with_llm(parsed_content["text"])
        state["collected_details"] = extracted_details
        
        state["chat_history"].append(AIMessage(
            content=f"I've parsed your resume. Found: {', '.join(extracted_details.keys())}"
        ))
        
    except Exception as e:
        logger.error(f"Resume parsing failed: {e}")
        state["chat_history"].append(AIMessage(
            content="Failed to parse resume. Let's collect details manually instead."
        ))
        state["routing_decision"] = "build_new"
    
    return state

def extract_resume_details_with_llm(resume_text: str) -> dict:
    """Use LLM to extract structured details from resume text."""
    from src.llm.llm_factory import LLMFactory
    from src.utils.config_loader import get_config
    
    config = get_config()
    llm = LLMFactory.create_provider("resume_builder", config)
    
    prompt = f"""Extract the following details from this resume text.
Return as JSON with these keys (use empty string if not found):
- name
- email
- phone
- linkedin
- github
- skills (comma-separated)
- experience (brief summary)
- projects (brief summary)
- education

Resume text:
{resume_text}

JSON:"""
    
    response = llm.invoke([HumanMessage(content=prompt)])
    
    # Parse JSON from response
    import json
    try:
        details = json.loads(response.content)
    except:
        details = {}
    
    return details
```

---

### Node 4: collect_new_details / collect_all_details

**Input**: `state["collected_details"]`, `state["resume_format"]`

**Logic**:
1. Check what details are already collected
2. Determine what's still needed based on format
3. Ask user for missing information

**Implementation**:
```python
def collect_all_details(state: ResumeBuilderState) -> ResumeBuilderState:
    from src.llm.llm_factory import LLMFactory
    from src.utils.config_loader import get_config
    
    config = get_config()
    llm = LLMFactory.create_provider("resume_builder", config)
    
    # Get format requirements
    format_config = load_resume_format_config(state.get("resume_format", "modern_tech"))
    required_fields = format_config["required_fields"]
    optional_fields = format_config.get("optional_fields", [])
    
    # Check what's already collected
    collected = state.get("collected_details", {})
    missing = [f for f in required_fields if f not in collected or not collected[f]]
    
    if missing:
        # Ask for missing details
        prompt = f"""I need some additional information to build your resume:

Required:
{', '.join(missing)}

Please provide these details."""
        
        state["chat_history"].append(AIMessage(content=prompt))
        state["missing_required_fields"] = missing
        state["routing_decision"] = "wait_for_details"
    else:
        # All required fields present
        state["missing_required_fields"] = []
        state["routing_decision"] = "ready_to_generate"
    
    return state
```

---

### Node 5: select_format

**Input**: User preference or default

**Logic**:
```python
def select_format(state: ResumeBuilderState) -> ResumeBuilderState:
    # Ask user to choose format if not already chosen
    if not state.get("resume_format"):
        formats = ["modern_tech", "academic", "professional", "creative"]
        
        state["chat_history"].append(AIMessage(
            content=f"Which resume format would you like?\n" + 
                   "\n".join(f"{i+1}. {f}" for i, f in enumerate(formats))
        ))
        state["routing_decision"] = "wait_for_format"
    
    return state
```

---

### Node 6: validate_required_fields

**Input**: `state["collected_details"]`, `state["resume_format"]`

**Logic**:
```python
def validate_required_fields(state: ResumeBuilderState) -> ResumeBuilderState:
    format_config = load_resume_format_config(state["resume_format"])
    required = format_config["required_fields"]
    
    collected = state.get("collected_details", {})
    missing = [f for f in required if f not in collected or not collected[f]]
    
    state["missing_required_fields"] = missing
    
    if missing:
        state["routing_decision"] = "missing_fields"
    else:
        state["routing_decision"] = "validated"
    
    return state
```

---

### Node 7: generate_resume_sections

**Input**: `state["collected_details"]`, `state["resume_format"]`

**Logic**:
1. For each section in format, use LLM to generate professional content
2. Store in `state["resume_sections"]`

**Implementation**:
```python
def generate_resume_sections(state: ResumeBuilderState) -> ResumeBuilderState:
    from src.llm.llm_factory import LLMFactory
    from src.utils.config_loader import get_config
    
    config = get_config()
    llm = LLMFactory.create_provider("resume_builder", config)
    
    details = state["collected_details"]
    format_config = load_resume_format_config(state["resume_format"])
    
    sections = {}
    
    # Generate each section
    for section in format_config.get("sections", ["summary", "experience", "skills", "projects"]):
        if section in details and details[section]:
            prompt = f"""Generate a professional {section} section for a resume.

User details:
{json.dumps(details, indent=2)}

Write compelling, ATS-friendly content for the {section} section."""
            
            response = llm.invoke([HumanMessage(content=prompt)])
            sections[section] = response.content
    
    state["resume_sections"] = sections
    
    return state
```

---

### Node 8: generate_latex_resume

**Input**: `state["resume_sections"]`, `state["resume_format"]`

**Logic**:
1. Load LaTeX template for chosen format
2. Fill in sections
3. Generate .tex file

**Implementation**:
```python
def generate_latex_resume(state: ResumeBuilderState) -> ResumeBuilderState:
    import uuid
    from pathlib import Path
    
    # Generate resume ID
    resume_id = str(uuid.uuid4())
    state["resume_id"] = resume_id
    
    # Load template
    template_path = f"templates/{state['resume_format']}.tex"
    with open(template_path, 'r') as f:
        template = f.read()
    
    # Fill in sections
    sections = state["resume_sections"]
    details = state["collected_details"]
    
    # Replace placeholders
    latex_content = template
    for key, value in {**details, **sections}.items():
        latex_content = latex_content.replace(f"{{{{{key}}}}}", value)
    
    # Create temp file path
    user_dir = Path(f"data/artifacts/{state['user_id']}/resumes")
    user_dir.mkdir(parents=True, exist_ok=True)
    
    resume_path = user_dir / f"resume_{resume_id}.tex"
    
    with open(resume_path, 'w') as f:
        f.write(latex_content)
    
    state["artifact_path"] = str(resume_path)
    
    return state
```

---

### Node 9: save_resume_artifact

**Input**: `state["artifact_path"]`, `state["resume_id"]`

**Logic**:
1. Save metadata to SQLite (resume_id, user_id, created_at, format_type, file_path)
2. Optionally compile LaTeX to PDF
3. Return path to user

**Implementation**:
```python
def save_resume_artifact(state: ResumeBuilderState) -> ResumeBuilderState:
    from src.db_utils.sqlite_db import save_resume_metadata
    
    # Save metadata
    save_resume_metadata(
        resume_id=state["resume_id"],
        user_id=state["user_id"],
        session_id=state["session_id"],
        format_type=state["resume_format"],
        file_path=state["artifact_path"]
    )
    
    state["chat_history"].append(AIMessage(
        content=f"✅ Resume generated successfully!\n\nSaved to: {state['artifact_path']}\n\nYou can download and compile this LaTeX file using Overleaf or a local LaTeX compiler."
    ))
    
    return state
```

---

### Node 10: check_tokens

**Implementation**:
```python
def check_tokens(state: ResumeBuilderState) -> ResumeBuilderState:
    from src.utils.token_counter import count_message_tokens
    
    token_count = count_message_tokens(state["chat_history"])
    state["token_count"] = token_count
    
    if token_count > 5000:
        state["routing_decision"] = "summarize"
    else:
        state["routing_decision"] = "user_feedback"
    
    return state
```

---

### Node 11: route_to_orchestrator

**Implementation**:
```python
def route_to_orchestrator(state: ResumeBuilderState) -> ResumeBuilderState:
    state["agent_status"] = "completed"
    state["next_action"] = "return_to_orchestrator"
    
    # Resume path flows naturally via chat_history messages
    # No explicit handoff_context needed
    
    logger.info("Routing back to orchestrator")
    
    # NOTE: Orchestrator will receive state["chat_history"] and append to its chat_history_summarized
    # Resume artifact path is in the chat messages
    
    return state
```

---

## Configuration

### config/settings.yaml

```yaml
agents:
  resume_builder:
    model: azure-chat-completions-gpt-5-2-2025-12-11-sandbox
    temperature: 0.7
    max_tokens: 4000
    summary_threshold: 5000
```

### config/resume_formats.yaml

```yaml
resume_formats:
  modern_tech:
    required_fields:
      - name
      - email
      - skills
      - projects
    optional_fields:
      - phone
      - linkedin
      - github
      - certifications
      - education
      - experience
    sections:
      - summary
      - experience
      - projects
      - skills
      - education
    template_path: "templates/modern_tech.tex"
  
  academic:
    required_fields:
      - name
      - email
      - education
      - publications
    optional_fields:
      - research_interests
      - awards
      - teaching
    sections:
      - education
      - publications
      - research
      - teaching
    template_path: "templates/academic.tex"
```

---

## Testing Checklist

- [ ] Context retrieval via utility function (LLM-generated queries)
- [ ] Simple resume questions answered with context if needed
- [ ] Parse existing resume (PDF/DOCX)
- [ ] Collect details through conversation
- [ ] Validate required fields
- [ ] Generate resume sections
- [ ] Create LaTeX file
- [ ] Save artifact with metadata
- [ ] Summarization at 5k tokens
- [ ] Non-resume questions route to orchestrator
- [ ] Exit intent detection
- [ ] Error handling (parsing failures, missing files)
- [ ] Worker returns chat_history to orchestrator
- [ ] Artifact path flows naturally via chat messages

---

## What's New in This Plan

1. ✅ **State Structure**: chat_history + chat_history_summarized (from orchestrator)
2. ✅ **Context Retrieval**: Utility function with LLM-generated search queries (not separate nodes)
3. ✅ **Natural Flow**: Resume artifact path flows via chat messages, no explicit handoff_context
4. ✅ **Summarization**: Added token checks
5. ✅ **Validation Node**: Separate from generation
6. ✅ **Artifact Storage**: Proper file structure + SQLite metadata
7. ✅ **Error Handling**: Parser failures, missing fields
8. ✅ **Completion Signals**: agent_status, next_action
9. ✅ **Exit Paths**: Exit intent detection
10. ✅ **Format Selection**: Config-driven resume formats

---

**Status**: Ready for Implementation ✅  
**Dependencies**: Phase 3 (Parser), Phase 5 (Research Agent), Phase 6 (Summarization Agent)
