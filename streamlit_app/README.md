# Job Search Assistant - Streamlit App

Web UI for the Job Search Assistant multi-agent system.

## Features

- 🔐 **Authentication**: Login/Signup with email and password
- 💬 **Chat Interface**: Conversational interaction with AI agents
- 📝 **Interview Prep**: Get technical interview help with code examples and research
- 📄 **Resume Builder**: Build and download professional resumes
- 🔍 **Job Search**: Search jobs across LinkedIn, Indeed, and Naukri
- 💾 **Session Persistence**: Auto-save conversations and resume from previous sessions

## File Structure

```
streamlit_app/
├── app.py                      # Main entry point
├── components/
│   ├── auth.py                # Login/signup forms
│   ├── chat.py                # Main chat interface
│   ├── job_card.py            # Job listing cards
│   └── sidebar.py             # Sidebar with session history
└── utils/
    ├── session_manager.py     # Session state management
    └── agent_interface.py     # Interface to agent system
```

## Running the App

### Option 1: Using the Python Environment

```bash
# From the root directory
/Users/rampanda/Documents/llm-algo-eval/other_repos/job_search_agent/job_search_agent_env_py312/bin/streamlit run streamlit_app/app.py
```

### Option 2: Activate Environment First

```bash
# Activate environment
source job_search_agent_env_py312/bin/activate

# Run app
streamlit run streamlit_app/app.py
```

The app will open in your browser at: `http://localhost:8501`

## Usage

1. **First Time**: Sign up with your name, email, and password
2. **Returning User**: Login with your email and password
3. **Chat**: Type your questions in the chat input
4. **Agent Routing**: The system automatically routes you to the right agent:
   - Interview questions → Interview Prep Agent
   - Resume help → Resume Builder Agent
   - Job search → Job Search Agent
5. **Special Features**:
   - Jobs are displayed as cards with save/apply buttons
   - Resumes can be downloaded as PDF
   - Research sources are shown in expandable sections
6. **New Chat**: Click "+ New Chat" in sidebar to start fresh
7. **Logout**: Click "Logout" in header

## Components

### Authentication (`components/auth.py`)
- Login and signup forms
- Email/password validation
- Auto-load previous conversations on login

### Chat Interface (`components/chat.py`)
- Message display (user/AI)
- Agent indicators (shows which agent is responding)
- Specialized rendering for jobs, sources, resumes

### Sidebar (`components/sidebar.py`)
- New chat button
- Current agent mode indicator
- Quick actions (download resume, view saved jobs, etc.)

### Job Cards (`components/job_card.py`)
- Visual job listing cards
- Save and apply buttons
- Platform badges (LinkedIn, Indeed, Naukri)

### Agent Interface (`utils/agent_interface.py`)
- Streamlit-friendly wrapper around agent system
- Routes messages to appropriate worker agents
- Handles agent responses and metadata

### Session Manager (`utils/session_manager.py`)
- Initialize session state
- Clear session on logout
- Start new chat sessions

## Customization

### Styling
Edit the CSS in `app.py` to customize colors, fonts, etc.

### Agent Behavior
The app uses the same agent system as the CLI version. To modify agent behavior, edit the agent files in `src/agents/`.

## Troubleshooting

**Issue**: "ModuleNotFoundError"
- **Fix**: Make sure you're running from the root directory and the parent path is added to sys.path

**Issue**: "Database not found"
- **Fix**: Run the CLI app once to initialize the database, or check `data/sqlite/` directory exists

**Issue**: Agents not responding
- **Fix**: Check that all agent chains are initialized properly. Look for errors in the terminal.

## Future Enhancements

- [ ] Session history list (show previous conversations)
- [ ] Search within conversations
- [ ] Export chat as PDF
- [ ] Dark mode toggle
- [ ] Voice input
- [ ] File upload for resume builder
- [ ] Job filters in sidebar
- [ ] Application tracking
