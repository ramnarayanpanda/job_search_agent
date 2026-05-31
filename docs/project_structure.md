# Job Search Assistant - Complete Project Structure

This document provides the complete file and directory structure for the job search assistant project.

---

## Directory Tree

```
/Users/rampanda/Documents/llm-algo-eval/other_repos/job_search_agent/
│
├── .env                              # Environment variables (API keys) - NOT IN GIT
├── .env.example                      # Environment variable template
├── .gitignore                        # Git ignore rules
├── README.md                         # Project documentation
├── requirements.txt                  # Python dependencies
│
├── config/                           # Configuration files
│   ├── settings.yaml                 # Main application settings
│   ├── prompts.yaml                  # LLM prompt templates
│   └── logging.yaml                  # Logging configuration (optional)
│
├── data/                             # Data storage (NOT IN GIT except .gitkeep)
│   ├── sqlite/                       # SQLite database files
│   │   ├── .gitkeep
│   │   └── job_assistant.db          # Main database (created at runtime)
│   ├── user_uploads/                 # User-uploaded documents
│   │   ├── .gitkeep
│   │   └── {userid}/                 # Per-user directories
│   │       └── docs/                 # User documents (resumes, etc.)
│   ├── artifacts/                    # LLM-generated artifacts
│   │   ├── .gitkeep
│   │   └── {userid}/                 # Per-user artifacts
│   └── vector_db/                    # Vector database storage
│       ├── .gitkeep
│       └── chromadb/                 # ChromaDB persistent storage
│
├── docs/                             # Documentation
│   ├── rams_plan.md                  # Original plan
│   ├── rams_plan_updated.md          # Updated comprehensive plan
│   ├── phase_1_llm_setup.md          # Phase 1 implementation guide
│   ├── phase_2_database_setup.md     # Phase 2 implementation guide
│   ├── phase_3_orchestrator_agent.md # Phase 3 implementation guide
│   ├── skeleton_agents_blueprint.md  # Worker agents blueprint
│   └── project_structure.md          # This file
│
├── src/                              # Source code
│   ├── __init__.py
│   │
│   ├── main.py                       # Main entry point (CLI)
│   │
│   ├── llm/                          # LLM provider abstractions
│   │   ├── __init__.py
│   │   ├── base_llm_provider.py      # Abstract base class
│   │   ├── openai_provider.py        # OpenAI integration
│   │   ├── chomsky_provider.py       # Chomsky integration (placeholder)
│   │   └── llm_factory.py            # Provider factory
│   │
│   ├── utils/                        # Utility functions
│   │   ├── __init__.py
│   │   ├── config_loader.py          # Configuration management
│   │   ├── prompt_manager.py         # Prompt template management
│   │   ├── sqlite_db_utils.py        # SQLite database operations
│   │   ├── vector_db_utils.py        # ChromaDB operations
│   │   ├── token_counter.py          # Token counting utilities
│   │   └── chunk_utils.py            # Message/document chunking
│   │
│   ├── parsing/                      # Document parsing
│   │   ├── __init__.py
│   │   ├── resume_parser.py          # Resume parsing (future)
│   │   └── document_parser.py        # General document parsing (future)
│   │
│   ├── orchestrator_agent/           # Main orchestrator agent
│   │   ├── __init__.py
│   │   ├── state.py                  # State schema
│   │   ├── nodes.py                  # Node implementations
│   │   └── graph.py                  # LangGraph workflow
│   │
│   ├── job_finder_agent/             # Job search agent (skeleton)
│   │   ├── __init__.py
│   │   ├── state.py                  # State schema (minimal)
│   │   ├── nodes.py                  # Nodes (skeleton)
│   │   └── graph.py                  # Graph (skeleton)
│   │
│   ├── resume_builder_agent/         # Resume building agent (skeleton)
│   │   ├── __init__.py
│   │   ├── state.py                  # State schema (minimal)
│   │   ├── nodes.py                  # Nodes (skeleton)
│   │   └── graph.py                  # Graph (skeleton)
│   │
│   ├── interview_helper_agent/       # Interview prep agent (skeleton)
│   │   ├── __init__.py
│   │   ├── state.py                  # State schema (minimal)
│   │   ├── nodes.py                  # Nodes (skeleton)
│   │   └── graph.py                  # Graph (skeleton)
│   │
│   └── web_scraping/                 # Web scraping (future)
│       ├── __init__.py
│       ├── linkedin_scraper.py       # LinkedIn scraper (future)
│       ├── naukri_scraper.py         # Naukri scraper (future)
│       └── indeed_scraper.py         # Indeed scraper (future)
│
├── scripts/                          # Utility scripts
│   ├── create_user.py                # User creation script
│   └── test_database_manual.py       # Manual database test
│
├── tests/                            # Test suite
│   ├── __init__.py
│   │
│   ├── test_llm/                     # LLM provider tests
│   │   ├── __init__.py
│   │   ├── test_openai_provider.py
│   │   ├── test_chomsky_provider.py
│   │   └── test_llm_factory.py
│   │
│   ├── test_utils/                   # Utility tests
│   │   ├── __init__.py
│   │   ├── test_sqlite_db_utils.py
│   │   ├── test_vector_db_utils.py
│   │   ├── test_chunk_utils.py
│   │   └── test_token_counter.py
│   │
│   ├── test_orchestrator/            # Orchestrator tests
│   │   ├── __init__.py
│   │   ├── test_login_node.py
│   │   ├── test_question_router.py
│   │   └── test_graph_flow.py
│   │
│   ├── test_job_finder/              # Job finder tests (empty for now)
│   │   └── __init__.py
│   │
│   ├── test_resume_builder/          # Resume builder tests (empty for now)
│   │   └── __init__.py
│   │
│   ├── test_interview_helper/        # Interview helper tests (empty for now)
│   │   └── __init__.py
│   │
│   └── integration/                  # Integration tests
│       ├── __init__.py
│       └── test_full_workflow.py
│
└── notebooks/                        # Jupyter notebooks (optional, for experimentation)
    └── exploration.ipynb
```

---

## Key Files by Phase

### Phase 1: LLM Setup

**Created in Phase 1**:
- `.env` - API keys
- `.env.example` - Template
- `config/settings.yaml` - Configuration
- `requirements.txt` - Dependencies
- `src/utils/config_loader.py` - Config management
- `src/llm/base_llm_provider.py` - Abstract base
- `src/llm/openai_provider.py` - OpenAI integration
- `src/llm/chomsky_provider.py` - Chomsky placeholder
- `src/llm/llm_factory.py` - Provider factory
- `tests/test_llm/test_openai_provider.py` - OpenAI tests
- `tests/test_llm/test_llm_factory.py` - Factory tests

---

### Phase 2: Database Setup

**Created in Phase 2**:
- `data/sqlite/` - SQLite directory
- `data/user_uploads/` - User upload directory
- `data/vector_db/chromadb/` - ChromaDB directory
- `src/utils/token_counter.py` - Token estimation
- `src/utils/chunk_utils.py` - Chunking utilities
- `src/utils/sqlite_db_utils.py` - SQLite operations
- `src/utils/vector_db_utils.py` - ChromaDB operations
- `tests/test_utils/test_sqlite_db_utils.py` - SQLite tests
- `tests/test_utils/test_chunk_utils.py` - Chunking tests
- `scripts/test_database_manual.py` - Manual test

---

### Phase 3: Orchestrator Agent

**Created in Phase 3**:
- `config/prompts.yaml` - Prompt templates
- `src/utils/prompt_manager.py` - Prompt management
- `src/orchestrator_agent/state.py` - Orchestrator state
- `src/orchestrator_agent/nodes.py` - Orchestrator nodes
- `src/orchestrator_agent/graph.py` - Orchestrator graph
- `src/job_finder_agent/` - Skeleton
- `src/resume_builder_agent/` - Skeleton
- `src/interview_helper_agent/` - Skeleton
- `src/main.py` - Main entry point
- `scripts/create_user.py` - User creation
- `tests/test_orchestrator/test_login_node.py` - Login tests
- `tests/test_orchestrator/test_question_router.py` - Router tests
- `tests/test_orchestrator/test_graph_flow.py` - Graph tests

---

## File Purposes - Quick Reference

### Configuration
- `.env` → API keys and secrets
- `config/settings.yaml` → Application configuration
- `config/prompts.yaml` → LLM prompt templates

### Core Infrastructure
- `src/llm/` → LLM provider abstractions
- `src/utils/` → Shared utilities (DB, config, tokens, chunking)

### Agents
- `src/orchestrator_agent/` → Main routing agent
- `src/job_finder_agent/` → Job search (skeleton)
- `src/resume_builder_agent/` → Resume building (skeleton)
- `src/interview_helper_agent/` → Interview prep (skeleton)

### Data Storage
- `data/sqlite/` → User auth and session metadata
- `data/vector_db/chromadb/` → Conversation and document embeddings
- `data/user_uploads/` → User-uploaded files
- `data/artifacts/` → LLM-generated files

### Testing
- `tests/test_llm/` → LLM provider tests
- `tests/test_utils/` → Utility function tests
- `tests/test_orchestrator/` → Orchestrator agent tests
- `tests/integration/` → End-to-end workflow tests

### Scripts
- `scripts/create_user.py` → Create user accounts
- `scripts/test_database_manual.py` → Manual DB testing
- `src/main.py` → CLI entry point

### Documentation
- `docs/rams_plan_updated.md` → Complete implementation plan
- `docs/phase_*.md` → Phase-by-phase guides
- `docs/skeleton_agents_blueprint.md` → Worker agent templates
- `docs/project_structure.md` → This file

---

## Import Paths

### From CLI or Scripts
```python
# Run from project root
from src.utils.config_loader import get_config
from src.llm.llm_factory import LLMFactory
from src.orchestrator_agent.graph import create_orchestrator_graph
```

### Within src/ modules
```python
# From src/orchestrator_agent/nodes.py
from utils.sqlite_db_utils import SQLiteDB
from llm.llm_factory import LLMFactory
from utils.prompt_manager import get_prompt_manager
```

### In tests
```python
# From tests/test_orchestrator/test_login_node.py
from src.orchestrator_agent.nodes import login_node
from src.utils.sqlite_db_utils import SQLiteDB
```

---

## How to Navigate This Project

### To run the application:
```bash
cd /Users/rampanda/Documents/llm-algo-eval/other_repos/job_search_agent
source venv/bin/activate
python src/main.py
```

### To create a user:
```bash
python scripts/create_user.py
```

### To run tests:
```bash
pytest tests/ -v
```

### To test specific phase:
```bash
# Phase 1 (LLM)
pytest tests/test_llm/ -v

# Phase 2 (Database)
pytest tests/test_utils/ -v

# Phase 3 (Orchestrator)
pytest tests/test_orchestrator/ -v
```

### To add a new worker agent:
1. Create directory: `src/new_agent_name/`
2. Add files: `state.py`, `nodes.py`, `graph.py`
3. Import in orchestrator: `src/orchestrator_agent/nodes.py`
4. Add routing logic in: `src/orchestrator_agent/graph.py`

### To add a new prompt:
1. Edit `config/prompts.yaml`
2. Add new prompt entry with template, model, temperature
3. Use in code: `get_prompt_manager().get_prompt("prompt_name", **vars)`

### To add a new LLM provider:
1. Create `src/llm/new_provider.py` extending `BaseLLMProvider`
2. Add to factory: `src/llm/llm_factory.py`
3. Add config: `config/settings.yaml` under `llm.new_provider`

---

## Git Ignore Rules

The following are NOT tracked in git:
- `.env` - Contains API keys
- `data/sqlite/*.db` - Database files
- `data/user_uploads/*` - User files
- `data/artifacts/*` - Generated files
- `data/vector_db/chromadb/*` - Vector DB data
- `__pycache__/` - Python cache
- `*.pyc` - Compiled Python
- `venv/` - Virtual environment
- `.pytest_cache/` - Pytest cache

Only `.gitkeep` files in data directories are tracked to preserve folder structure.

---

## Summary

This project is organized into clear layers:

1. **Configuration** (`config/`) - Settings and prompts
2. **Core Infrastructure** (`src/llm/`, `src/utils/`) - Shared functionality
3. **Agents** (`src/*_agent/`) - Orchestrator and workers
4. **Data** (`data/`) - Databases and files
5. **Tests** (`tests/`) - Comprehensive test suite
6. **Documentation** (`docs/`) - Implementation guides

Each phase builds on the previous one, with clear separation of concerns and modular design.
