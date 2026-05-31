# Streamlit App Design Plan - Job Search Assistant

**Goal**: Build an interactive web UI using Streamlit for the Job Search Assistant multi-agent system

**Target Users**: Job seekers who want interview prep, resume building, and job search in one platform

**Core Experience**: Chat-based interface with specialized features for each worker agent

---

## Design Philosophy

### 1. **Chat-First Interface**
- Primary interaction is conversational (like ChatGPT)
- Messages display in chat bubbles (user on right, AI on left)
- Seamless conversation flow across all agents

### 2. **Agent-Aware UI**
- Visual indicators when switching between agents
- Specialized UI components for each agent type:
  - **Interview Prep**: Code blocks, source links
  - **Resume Builder**: Resume preview, download button
  - **Job Search**: Job cards, filters, save buttons

### 3. **Persistent Sessions**
- Auto-login using Streamlit session state
- Load previous conversations from VectorDB
- Session history sidebar

### 4. **Progressive Disclosure**
- Start simple (just chat)
- Advanced features appear when needed (filters, resume upload, job save)

---

## Page Structure

### **Single Page App** (Recommended)

```
┌─────────────────────────────────────────────────────────┐
│  [Header]  Job Search Assistant 🎯                      │
│  Logged in as: John Doe              [Logout] [Settings]│
├─────────────┬───────────────────────────────────────────┤
│             │                                           │
│  [Sidebar]  │         [Main Chat Area]                  │
│             │                                           │
│  Sessions   │  ┌─────────────────────────────────────┐ │
│  =========   │  │ AI: Welcome back John! How can I   │ │
│             │  │     help you today?                 │ │
│  • Today    │  └─────────────────────────────────────┘ │
│  • Yesterdy │                                           │
│  • Last wek │  ┌─────────────────────────────────────┐ │
│             │  │                  You: Help me prep  │ │
│  [+ New]    │  │                  for Python intervi │ │
│             │  └─────────────────────────────────────┘ │
│             │                                           │
│             │  [Agent Context Panel]                    │
│             │  📝 Interview Prep Mode                   │
│             │                                           │
│             │  ┌─────────────────────────────────────┐ │
│             │  │ [User Input Box]                    │ │
│             │  └─────────────────────────────────────┘ │
│             │  [Send] [Upload Resume/Docs] [Voice🎤]   │
└─────────────┴───────────────────────────────────────────┘
```

---

## Component Breakdown

### 1. **Header Component**
**Purpose**: App branding, user info, global actions

**Elements**:
- App title + icon
- User name display
- Logout button
- Settings (theme, model selection)

**Streamlit Code**:
```python
col1, col2, col3 = st.columns([3, 1, 1])
with col1:
    st.title("🎯 Job Search Assistant")
with col2:
    st.write(f"👤 {st.session_state.user_name}")
with col3:
    if st.button("Logout"):
        logout()
```

---

### 2. **Sidebar Component**
**Purpose**: Session management, conversation history

**Elements**:
- **Session List**: Show previous sessions grouped by date
  - Today
  - Yesterday
  - Last 7 days
  - Older
- **New Session Button**: Clear current chat, start fresh
- **Session Search**: Search previous conversations

**Streamlit Code**:
```python
with st.sidebar:
    st.header("💬 Conversations")
    
    if st.button("+ New Session"):
        start_new_session()
    
    # Group sessions by date
    sessions = load_user_sessions(st.session_state.user_id)
    
    st.subheader("Today")
    for session in sessions['today']:
        if st.button(session['title'], key=session['id']):
            load_session(session['id'])
    
    # Similarly for Yesterday, Last 7 days, etc.
```

---

### 3. **Main Chat Area**
**Purpose**: Display conversation, agent responses, specialized content

**Elements**:
- **Chat Container**: Scrollable message list
- **Message Bubbles**: User (right-aligned), AI (left-aligned)
- **Agent Indicator**: Small tag showing which agent is responding
- **Specialized Components** (rendered inline):
  - Code blocks with syntax highlighting (Interview Prep)
  - Source links (Research)
  - Job cards (Job Search)
  - Resume preview (Resume Builder)

**Streamlit Code**:
```python
# Chat container
chat_container = st.container()

with chat_container:
    for msg in st.session_state.chat_history:
        if msg['role'] == 'user':
            st.chat_message("user").write(msg['content'])
        else:
            # AI message with agent indicator
            with st.chat_message("assistant", avatar="🤖"):
                # Agent tag
                if msg.get('agent'):
                    st.caption(f"📍 {msg['agent']}")
                
                # Content
                st.markdown(msg['content'])
                
                # Specialized rendering
                if msg.get('jobs'):
                    render_job_cards(msg['jobs'])
                elif msg.get('sources'):
                    render_sources(msg['sources'])
                elif msg.get('resume_pdf'):
                    render_resume_download(msg['resume_pdf'])
```

---

### 4. **Agent Context Panel** (Optional, appears when relevant)
**Purpose**: Show current agent mode, provide quick actions

**Examples**:

**Interview Prep Mode**:
```
┌────────────────────────────────────┐
│ 📝 Interview Prep Mode             │
│ Topic: Python & System Design      │
│ [Save Notes] [Switch to Jobs]      │
└────────────────────────────────────┘
```

**Job Search Mode**:
```
┌────────────────────────────────────┐
│ 🔍 Job Search Mode                 │
│ Found: 45 jobs                     │
│ [Filters ▼] [Save Search] [Export] │
└────────────────────────────────────┘
```

**Resume Builder Mode**:
```
┌────────────────────────────────────┐
│ 📄 Resume Builder Mode             │
│ Format: Professional               │
│ [Upload Resume] [Download PDF]     │
└────────────────────────────────────┘
```

---

### 5. **Input Area**
**Purpose**: User message input, file uploads, send

**Elements**:
- Text input (supports multi-line)
- File upload button (resume, job description)
- Send button
- Voice input (optional)

**Streamlit Code**:
```python
# Input area at bottom
input_container = st.container()

with input_container:
    col1, col2, col3 = st.columns([8, 1, 1])
    
    with col1:
        user_input = st.chat_input("Type your message...")
    
    with col2:
        uploaded_file = st.file_uploader("📎", type=['pdf', 'docx'], label_visibility='hidden')
    
    with col3:
        # Voice input placeholder
        pass

if user_input:
    process_user_message(user_input, uploaded_file)
```

---

## Agent-Specific Features

### **Interview Prep Agent**

**Specialized UI**:
1. **Code Blocks**: Syntax-highlighted code examples
2. **Source Cards**: Research sources with clickable links
3. **Topic Tags**: Show discussed topics (closures, recursion, etc.)

**Example**:
```python
def render_interview_response(response, sources=None):
    # Main answer
    st.markdown(response)
    
    # Code blocks (auto-detected from markdown)
    # Already handled by st.markdown
    
    # Sources
    if sources:
        with st.expander("📚 Sources"):
            for source in sources:
                st.markdown(f"- [{source['title']}]({source['url']})")
```

---

### **Resume Builder Agent**

**Specialized UI**:
1. **Resume Upload**: Drag-drop area for existing resume
2. **Form Fields**: Quick edit for resume sections
3. **Live Preview**: Show resume as it's being built
4. **Download Button**: Generate and download PDF

**Example**:
```python
def render_resume_builder_ui():
    # Upload existing resume
    uploaded_resume = st.file_uploader("Upload existing resume (optional)", type=['pdf', 'docx'])
    
    # Resume preview in expander
    with st.expander("📄 Resume Preview", expanded=True):
        if st.session_state.get('resume_pdf_path'):
            # Show PDF preview
            display_pdf(st.session_state.resume_pdf_path)
            
            # Download button
            with open(st.session_state.resume_pdf_path, "rb") as f:
                st.download_button(
                    label="⬇️ Download Resume",
                    data=f,
                    file_name="resume.pdf",
                    mime="application/pdf"
                )
```

---

### **Job Search Agent**

**Specialized UI**:
1. **Job Cards**: Visual cards for each job
2. **Filters**: Sidebar filters (location, salary, remote, etc.)
3. **Save Jobs**: Bookmark jobs for later
4. **Apply Tracking**: Mark jobs as applied

**Example**:
```python
def render_job_cards(jobs):
    for job in jobs:
        with st.container():
            # Job card
            col1, col2 = st.columns([4, 1])
            
            with col1:
                st.subheader(job['title'])
                st.caption(f"{job['company']} • {job['location']}")
                st.write(job['description'][:200] + "...")
                
                # Tags
                tags = [job.get('remote', ''), job.get('job_type', '')]
                st.write(" ".join([f"`{tag}`" for tag in tags if tag]))
            
            with col2:
                # Actions
                if st.button("💾 Save", key=f"save_{job['id']}"):
                    save_job(job)
                
                if st.button("👁️ View", key=f"view_{job['id']}"):
                    st.session_state.selected_job = job
                
                st.link_button("Apply", job['url'])
            
            st.divider()
```

**Job Filters Sidebar**:
```python
with st.sidebar.expander("🔍 Filters", expanded=False):
    # Location
    location = st.text_input("Location")
    
    # Remote
    remote = st.selectbox("Remote", ["All", "Remote", "Hybrid", "On-site"])
    
    # Salary
    salary_min = st.number_input("Min Salary", value=0)
    
    # Experience
    experience = st.slider("Years of Experience", 0, 20, (0, 5))
    
    if st.button("Apply Filters"):
        filter_jobs(location, remote, salary_min, experience)
```

---

## Session State Management

**Key State Variables**:

```python
# Initialize session state
if 'initialized' not in st.session_state:
    st.session_state.initialized = True
    st.session_state.user_id = None
    st.session_state.user_name = None
    st.session_state.session_id = None
    st.session_state.is_logged_in = False
    
    # Chat state
    st.session_state.chat_history = []
    st.session_state.chat_history_summarized = []
    
    # Current agent
    st.session_state.current_agent = None
    
    # Agent-specific state
    st.session_state.jobs = []
    st.session_state.resume_pdf_path = None
    st.session_state.saved_jobs = []
    
    # Orchestrator agent instance
    st.session_state.orchestrator = None
```

---

## Authentication Flow

### **Login Page** (if not logged in)

```python
def show_login_page():
    st.title("🎯 Job Search Assistant")
    st.subheader("Login to continue")
    
    tab1, tab2 = st.tabs(["Login", "Sign Up"])
    
    with tab1:
        email = st.text_input("Email", key="login_email")
        password = st.text_input("Password", type="password", key="login_password")
        
        if st.button("Login"):
            user = authenticate_user(email, password)
            if user:
                st.session_state.user_id = user['id']
                st.session_state.user_name = user['name']
                st.session_state.is_logged_in = True
                st.rerun()
            else:
                st.error("Invalid credentials")
    
    with tab2:
        name = st.text_input("Name", key="signup_name")
        email = st.text_input("Email", key="signup_email")
        password = st.text_input("Password", type="password", key="signup_password")
        
        if st.button("Sign Up"):
            user = create_user(name, email, password)
            if user:
                st.session_state.user_id = user['id']
                st.session_state.user_name = user['name']
                st.session_state.is_logged_in = True
                st.rerun()
            else:
                st.error("Email already exists")
```

---

## Backend Integration

### **Orchestrator Integration**

**Key Difference from CLI**:
- CLI uses `input()` blocking calls
- Streamlit is event-driven (button clicks, text submit)

**Solution**: Async/callback pattern

```python
def process_user_message(user_input, uploaded_file=None):
    """Process user message through orchestrator"""
    
    # Add user message to chat
    st.session_state.chat_history.append({
        'role': 'user',
        'content': user_input
    })
    
    # Prepare orchestrator state
    state = {
        'chat_history': convert_to_langchain_messages(st.session_state.chat_history),
        'chat_history_summarized': st.session_state.chat_history_summarized,
        'user_id': st.session_state.user_id,
        'user_name': st.session_state.user_name,
        'session_id': st.session_state.session_id,
        'current_user_input': user_input,
        'is_new_user': False,
        'routing_decision': '',
        'agent_status': 'active',
        'next_action': 'continue'
    }
    
    # Call orchestrator (but skip login node - already logged in)
    # We need to call router node directly
    from src.agents.orchestrator.nodes import node_router
    
    # Classify and route
    send_commands = node_router(state)
    
    # Execute worker (if routed)
    if send_commands:
        for send_cmd in send_commands:
            worker_name = send_cmd.node  # e.g., "interview_prep_worker"
            worker_state = send_cmd.arg  # state passed to worker
            
            # Execute worker subgraph
            worker_result = execute_worker(worker_name, worker_state)
            
            # Extract response
            ai_response = extract_last_ai_message(worker_result['chat_history'])
            
            # Add to chat
            st.session_state.chat_history.append({
                'role': 'assistant',
                'content': ai_response,
                'agent': worker_name.replace('_worker', '')
            })
            
            # Update state
            st.session_state.chat_history_summarized = worker_result['chat_history_summarized']
    
    # Rerun to show new message
    st.rerun()
```

**Alternative Simpler Approach**:
Instead of reusing orchestrator nodes directly, create a **streamlit-specific router** that:
1. Uses the same router chain
2. Routes to worker agents
3. Updates Streamlit session state

```python
def streamlit_router(user_input):
    """Streamlit-specific routing logic"""
    from src.agents.orchestrator.chains import router_chain
    
    # Classify
    result = router_chain.invoke({
        'chat_history_summarized': st.session_state.chat_history_summarized
    })
    
    routing_decision = result.routing_decision
    
    # Route to worker
    if routing_decision == 'interview_prep':
        return call_interview_prep_worker(user_input)
    elif routing_decision == 'resume_builder':
        return call_resume_builder_worker(user_input)
    elif routing_decision == 'job_search':
        return call_job_search_worker(user_input)
    else:
        return {
            'content': "I can only help with interview prep, resume building, and job search.",
            'agent': 'orchestrator'
        }
```

---

## File Structure

```
streamlit_app/
├── app.py                      # Main Streamlit app
├── pages/                      # Multi-page structure (optional)
│   ├── 1_chat.py
│   ├── 2_saved_jobs.py
│   └── 3_settings.py
├── components/                 # Reusable UI components
│   ├── auth.py                # Login/signup forms
│   ├── chat.py                # Chat interface
│   ├── job_card.py            # Job card component
│   ├── resume_preview.py      # Resume preview
│   └── sidebar.py             # Sidebar component
├── utils/                      # Helper functions
│   ├── session_manager.py     # Session state management
│   ├── agent_interface.py     # Interface to agent system
│   └── formatters.py          # Message formatters
└── assets/                     # Static assets
    ├── styles.css             # Custom CSS
    └── logo.png
```

---

## Implementation Steps

### Phase 1: Basic Chat (2 days)
1. ✅ Login/Signup page
2. ✅ Basic chat interface
3. ✅ Integration with orchestrator router
4. ✅ Simple message display

### Phase 2: Agent-Specific Features (3 days)
1. ✅ Interview Prep: Code blocks, sources
2. ✅ Resume Builder: Upload, preview, download
3. ✅ Job Search: Job cards, filters

### Phase 3: Session Management (2 days)
1. ✅ Session history sidebar
2. ✅ Load previous conversations
3. ✅ Session search

### Phase 4: Polish (2 days)
1. ✅ Custom CSS styling
2. ✅ Loading states, spinners
3. ✅ Error handling
4. ✅ Responsive design

---

## Key Technical Decisions

### 1. **Single vs Multi-Page**
**Recommendation**: Single page
- **Why**: Better for chat flow, no navigation interruption
- **Trade-off**: Can use tabs/expanders for secondary features (saved jobs, settings)

### 2. **Session State vs Database**
**Recommendation**: Hybrid
- **Session State**: Current conversation, UI state
- **Database**: Persist conversations, saved jobs, user data

### 3. **Orchestrator Reuse**
**Recommendation**: Create Streamlit-specific wrapper
- **Why**: Orchestrator uses `input()` which doesn't work in Streamlit
- **How**: Reuse chains and workers, create event-driven wrapper

### 4. **Real-time vs Request-Response**
**Recommendation**: Request-response with streaming (optional)
- **Why**: Simpler to implement
- **Future**: Add streaming for longer responses

---

## UX Considerations

### 1. **Loading States**
```python
with st.spinner("🤔 Thinking..."):
    response = call_agent(user_input)
```

### 2. **Error Handling**
```python
try:
    response = call_agent(user_input)
except Exception as e:
    st.error(f"Sorry, something went wrong: {e}")
    st.session_state.chat_history.append({
        'role': 'assistant',
        'content': 'I encountered an error. Please try again.'
    })
```

### 3. **Conversation Context**
- Always show last 10-20 messages
- "Load more" button for older messages
- Search within conversation

### 4. **Mobile Responsiveness**
- Streamlit is mobile-friendly by default
- Test on mobile, adjust column widths if needed

---

## Performance Considerations

### 1. **Caching**
```python
@st.cache_resource
def load_orchestrator():
    """Load orchestrator once, reuse across sessions"""
    from src.agents.orchestrator.graph import create_orchestrator_agent
    return create_orchestrator_agent()

@st.cache_data
def load_user_sessions(user_id):
    """Cache user sessions"""
    db = SQLiteDB()
    return db.get_user_sessions(user_id)
```

### 2. **Pagination**
- Don't load all messages at once
- Paginate job results (10-20 per page)

### 3. **Async Processing** (Future)
- Currently synchronous (user waits for response)
- Future: Queue long-running tasks (job search across 3 platforms)

---

## Security Considerations

1. **Password Hashing**: Already implemented (SHA256)
2. **Session Timeout**: Add auto-logout after inactivity
3. **Input Validation**: Sanitize user input before DB queries
4. **File Upload**: Validate file types, size limits

---

## Deployment

### **Option 1: Streamlit Cloud** (Easiest)
- Free tier available
- Auto-deploy from GitHub
- Secrets management built-in

### **Option 2: Docker + Cloud VM**
- More control
- Can use eBay internal infrastructure

### **Option 3: Local Deployment**
- Development/testing
- Run: `streamlit run app.py`

---

## Summary

**Core Architecture**:
- Single-page chat interface
- Agent-aware UI with specialized components
- Streamlit session state for current conversation
- VectorDB/SQLiteDB for persistence
- Reuse existing agent chains with Streamlit wrapper

**Key Features**:
- 🔐 Login/Signup
- 💬 Chat interface with history
- 📝 Interview Prep (code blocks, sources)
- 📄 Resume Builder (upload, preview, download)
- 🔍 Job Search (cards, filters, save)
- 💾 Session persistence

**Implementation Priority**:
1. Auth + Basic Chat (P0)
2. Interview Prep UI (P1)
3. Job Search UI (P1)
4. Resume Builder UI (P2)
5. Session History (P2)
6. Polish (P3)

**Estimated Timeline**: 7-10 days for full implementation
