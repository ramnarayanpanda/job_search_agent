# Phase 2: Database Setup - Implementation Guide

**Goal**: Set up dual-database system (SQLite + ChromaDB) for user metadata and vector storage

**Duration**: 1-2 days

**Status**: Ready for Implementation

---

## Overview

This phase creates database infrastructure with:
- **SQLite**: User and session metadata (snake_case columns)
- **ChromaDB**: Unified vector storage for messages AND documents (single collection)
- **Config-driven**: Chunk sizes and thresholds from settings.yaml
- **Pickle serialization**: Preserve LangChain message objects
- **Flexible retrieval**: Single retrieve() function with optional metadata filtering

---

## Architecture Decisions

### 1. Unified ChromaDB Schema

**Decision**: Single collection for both messages and documents

**Why**: ChromaDB filters metadata BEFORE embedding search, so filtering by `source_type` only searches relevant embeddings (efficient).

**Schema**:
```python
{
    "user_id": str,              # User identifier
    "session_id": str,           # Session identifier
    "summary_id": str,           # Groups related chunks
    "source_type": str,          # "message" or "document"
    "chunk_number": int,         # 0-indexed chunk number
    "chunk_total": int,          # Total chunks for this summary_id
    "created_at": str,           # ISO timestamp
    "token_count": int,          # Tokens in this chunk
    "agent_name": str,           # Agent that created it
    "summary_heading": str,      # Brief description
    "content": str,              # Pickled messages OR plain text
    "doc_path": str,             # File path (empty for messages)
    "doc_type": str,             # "user_shared"/"llm_generated" (empty for messages)
}
```

**Key**: `source_type` field enables efficient filtering. ChromaDB filters FIRST, then searches only relevant embeddings.

---

### 2. Message Serialization

**Decision**: Pickle entire message list for each chunk

**Why**: Preserves LangChain message structure (HumanMessage, AIMessage, SystemMessage) without conversion.

**Flow**:
```python
# Storage
pickled_content = pickle.dumps(message_list)  # List[BaseMessage]
store_in_chromadb(content=pickled_content)

# Retrieval
message_list = pickle.loads(stored_content)  # Returns List[BaseMessage]
```

**Embedding**: ChromaDB generates embeddings from pickled string automatically.

---

### 3. Config-Driven Parameters

**Decision**: Read chunk sizes and thresholds from config, not hardcode

**Why**: Avoids ConfigLoader bloat. DB classes load config in `__init__` and access dict directly.

**Usage**:
```python
class VectorDB:
    def __init__(self):
        config = get_config()
        self.msg_chunk_size = config.config["conversation"]["chunk_size_tokens"]  # 500
        self.doc_chunk_size = config.config["chunking"]["document_chunk_size"]   # 800
        self.summary_threshold = config.config["conversation"]["summary_threshold_tokens"]  # 5000
```

**Config locations**:
- `conversation.chunk_size_tokens`: 500 (message chunks)
- `chunking.document_chunk_size`: 800 (document chunks)
- `conversation.summary_threshold_tokens`: 5000 (trigger summarization)
- `database.sqlite.path`: SQLite file path
- `database.vector_db.persist_directory`: ChromaDB folder

---

### 4. Flexible Retrieval

**Decision**: Single `retrieve()` function instead of separate message/document retrievers

**Why**: Caller controls filtering via metadata_filters parameter. More flexible.

**Usage**:
```python
# Retrieve only messages for a session
results = retrieve(
    query="What jobs did we discuss?",
    metadata_filters={"source_type": "message", "session_id": "xyz"}
)

# Retrieve only documents
results = retrieve(
    query="Resume content",
    metadata_filters={"source_type": "document", "user_id": "abc"}
)

# Retrieve everything (no filter)
results = retrieve(query="Find anything about Python")
```

**Return format**: List of dicts with metadata. Caller checks `source_type` to know if content is pickled or plain text.

---

## Files to Create

### 1. `src/db_utils/sqlite_db.py`

**Purpose**: SQLite operations for user/session metadata

**Tables**:

```python
# users
CREATE TABLE users (
    user_id TEXT PRIMARY KEY,
    created_at TIMESTAMP,
    last_active TIMESTAMP
)

# sessions
CREATE TABLE sessions (
    session_id TEXT PRIMARY KEY,
    user_id TEXT,
    created_at TIMESTAMP,
    last_active TIMESTAMP,
    message_count INTEGER,
    total_tokens INTEGER,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
)
```

**Key Functions**:
- `init_db()`: Create tables if not exist
- `create_user() -> str`: Generate UUID, return user_id
- `create_session(user_id) -> str`: Generate UUID, return session_id
- `update_session_activity(session_id, message_count, total_tokens)`: Update counters
- `get_user_sessions(user_id) -> List[dict]`: Return all sessions for user
- `get_session_info(session_id) -> dict`: Return session metadata

**Logic**:
- Use `uuid.uuid4()` for ID generation
- Use `datetime.utcnow().isoformat()` for timestamps
- All columns use snake_case

---

### 2. `src/db_utils/vector_db.py`

**Purpose**: ChromaDB operations for unified message/document storage

**Collection**: Single collection `job_search_agent_data`

**Key Functions**:

#### `__init__()`
- Load config via `get_config()`
- Read chunk sizes from config dict directly (no getter functions)
- Initialize ChromaDB client and collection

#### `store_message_chunks(user_id, session_id, messages, agent_name, summary_heading)`
**Logic**:
1. Call `chunk_messages(messages, self.msg_chunk_size)` to split into chunks
2. For each chunk:
   - Pickle the message list: `pickle.dumps(chunk_messages)`
   - Create metadata dict with `source_type="message"`
   - Generate unique ID: `{user_id}_{session_id}_{summary_id}_chunk{n}`
3. Batch add to ChromaDB
4. ChromaDB auto-generates embeddings from pickled string

#### `store_document_chunks(user_id, session_id, doc_path, doc_type, agent_name, summary_heading)`
**Logic**:
1. Read document content
2. Call `chunk_text(content, self.doc_chunk_size)` to split
3. For each chunk:
   - Store plain text (no pickling)
   - Create metadata dict with `source_type="document"`, `doc_path`, `doc_type`
   - Generate unique ID: `{user_id}_{session_id}_{summary_id}_chunk{n}`
4. Batch add to ChromaDB
5. ChromaDB auto-generates embeddings from plain text

#### `retrieve(query, metadata_filters=None, top_k=5) -> List[dict]`
**Logic**:
1. If `metadata_filters` provided:
   - ChromaDB applies filters BEFORE embedding search (efficient)
   - Example: `{"source_type": "message", "user_id": "xyz"}`
2. If no filters:
   - Search across ALL data in collection
3. Perform semantic search on filtered subset
4. Return list of dicts:
   ```python
   {
       "content": str,  # Pickled or plain text
       "metadata": dict,  # Includes source_type, user_id, etc.
       "distance": float  # Similarity score
   }
   ```
5. Caller checks `metadata["source_type"]` to decide if unpickling needed

---

### 3. `src/utils/token_counter.py`

**Purpose**: Count tokens using tiktoken

**Key Functions**:
- `count_tokens(text: str) -> int`: Use tiktoken with cl100k_base encoding
- `count_message_tokens(messages: List[BaseMessage]) -> int`: Extract content, sum tokens

**Logic**:
```python
import tiktoken
encoding = tiktoken.get_encoding("cl100k_base")
tokens = encoding.encode(text)
return len(tokens)
```

**Used for**: Deciding when to trigger summarization (compare against `config["conversation"]["summary_threshold_tokens"]`)

---

### 4. `src/utils/chunk_utils.py`

**Purpose**: Split messages and documents into chunks

**Key Functions**:

#### `chunk_messages(messages: List[BaseMessage], chunk_size: int) -> List[List[BaseMessage]]`
**Logic**:
1. Iterate through messages
2. Count tokens for each message
3. Group messages until chunk_size reached
4. Don't split individual messages (keep message boundaries)
5. Return list of message lists

**Example**:
```python
messages = [msg1, msg2, msg3, msg4, msg5]  # Each ~150 tokens
chunks = chunk_messages(messages, chunk_size=500)
# Returns: [[msg1, msg2, msg3], [msg4, msg5]]
```

#### `chunk_text(text: str, chunk_size: int) -> List[str]`
**Logic**:
1. Split by paragraphs (double newline)
2. Group paragraphs until chunk_size reached
3. If paragraph too large, split by sentences
4. Try to maintain semantic boundaries
5. Return list of text strings

**Example**:
```python
text = "Para1...\n\nPara2...\n\nPara3..."
chunks = chunk_text(text, chunk_size=800)
# Returns: ["Para1...\n\nPara2...", "Para3..."]
```

**Note**: Chunk size passed from config (no hardcoded 500/800)

---

### 5. `setup.py`

**Purpose**: Package setup with post-install hook

**Post-install hook**:
```python
def create_data_folders():
    """Create data folders on pip install."""
    base_dir = Path.home() / ".job_search_agent" / "data"
    (base_dir / "sqlite").mkdir(parents=True, exist_ok=True)
    (base_dir / "chromadb").mkdir(parents=True, exist_ok=True)
```

**Runs on**: `pip install -e .`

**Creates**:
- `~/.job_search_agent/data/sqlite/`
- `~/.job_search_agent/data/chromadb/`

---

### 6. `tests/test_database.py`

**Single test file** covering:

**SQLite tests**:
- Create user, verify UUID generated
- Create session, verify foreign key works
- Update session activity, verify counters increment
- Query user sessions, verify sorting

**ChromaDB tests**:
- Store message chunks, verify pickling works
- Store document chunks, verify plain text storage
- Retrieve with filters, verify ChromaDB filters before search
- Retrieve without filters, verify searches all data
- Verify unpickling returns correct message types

**Utilities tests**:
- Token counting with tiktoken
- Message chunking respects boundaries
- Document chunking respects chunk_size

---

## Implementation Flow

### Message Storage Flow:
```
1. Agent accumulates messages in LangGraph state
2. After each turn, count_message_tokens(messages)
3. If total_tokens > summary_threshold (5000):
   a. Generate summary_heading (brief description)
   b. summary_id = uuid.uuid4()
   c. chunks = chunk_messages(messages, msg_chunk_size)
   d. For each chunk:
      - pickled = pickle.dumps(chunk)
      - store in ChromaDB with source_type="message"
   e. update_session_activity(session_id, message_count, total_tokens)
   f. Clear old messages from state, keep summary reference
```

### Document Storage Flow:
```
1. User uploads document or agent generates one
2. Read document content (plain text)
3. chunks = chunk_text(content, doc_chunk_size)
4. For each chunk:
   - Store plain text in ChromaDB
   - Metadata: source_type="document", doc_path, doc_type
5. update_session_activity(session_id)
```

### Retrieval Flow:
```
1. User asks question
2. Build metadata_filters based on context:
   - {"source_type": "message", "session_id": "xyz"}  # Recent conversation
   - {"source_type": "document", "user_id": "abc"}    # User's documents
   - None                                             # Search everything
3. results = retrieve(query, metadata_filters, top_k=5)
4. For each result:
   - Check result["metadata"]["source_type"]
   - If "message": unpickle content -> List[BaseMessage]
   - If "document": use content as plain text
5. Use in LLM context
```

---

## Key Implementation Notes

### 1. snake_case Convention
All database columns use snake_case:
- `user_id` not `userId`
- `session_id` not `sessionId`
- `created_at` not `createdAt`
- `summary_heading` not `summaryHeading`

### 2. Config Access Pattern
DB classes load config in `__init__`:
```python
def __init__(self):
    config = get_config()
    self.db_path = config.config["database"]["sqlite"]["path"]
    self.chunk_size = config.config["conversation"]["chunk_size_tokens"]
```

**Don't** add getter functions to ConfigLoader. Access dict directly.

### 3. Pickle Format
```python
# Store
content = pickle.dumps(messages)  # bytes

# Retrieve
messages = pickle.loads(content)  # List[BaseMessage]
```

### 4. ChromaDB Filtering Efficiency
ChromaDB applies metadata filters BEFORE embedding search:
```
1. Filter: source_type="message" -> Subset of 100 embeddings
2. Search: Only search those 100 embeddings
3. Much faster than searching 10,000 embeddings then filtering
```

### 5. UUID Generation
```python
import uuid
user_id = str(uuid.uuid4())
```

### 6. Timestamp Format
```python
from datetime import datetime
created_at = datetime.utcnow().isoformat()
```

### 7. All Agents Use Chomsky
settings.yaml already updated - all agents use `azure-chat-completions-gpt-5-2-2025-12-11-sandbox`

---

## Verification Steps

### 1. Folder Creation Test
```bash
pip install -e .
ls ~/.job_search_agent/data/  # Should show sqlite/ and chromadb/
```

### 2. SQLite Test
```python
from src.db_utils.sqlite_db import *
init_db()
user_id = create_user()
session_id = create_session(user_id)
print(f"User: {user_id}, Session: {session_id}")
```

### 3. ChromaDB Test
```python
python tests/test_database.py
```

### 4. Integration Test
```python
# Create user and session
# Store 10 messages (simulate 5000 tokens)
# Verify chunking and pickling
# Query with filters
# Verify unpickled messages match original
# Store a document
# Query documents
# Verify retrieval works
```

---

## Folder Structure After Phase 2

```
job_search_agent/
├── src/
│   ├── db_utils/           # NEW - Database code
│   │   ├── __init__.py
│   │   ├── sqlite_db.py
│   │   └── vector_db.py
│   ├── llm/                # Existing from Phase 1
│   │   ├── base_llm_provider.py
│   │   ├── chomsky_provider.py
│   │   ├── openai_provider.py
│   │   └── llm_factory.py
│   └── utils/              # General utilities
│       ├── __init__.py
│       ├── config_loader.py    # Existing
│       ├── token_counter.py    # NEW
│       └── chunk_utils.py      # NEW
├── tests/
│   ├── __init__.py
│   ├── test_chomsky_manual.py  # From Phase 1
│   └── test_database.py         # NEW
├── config/
│   ├── settings.yaml       # Already updated
│   └── prompts.yaml        # Blank for Phase 3
├── setup.py                # NEW - Post-install hook
└── requirements.txt        # Already has chromadb, tiktoken
```

---

## Dependencies

Already satisfied from requirements.txt:
- chromadb==0.4.24
- tiktoken==0.7.0
- pydantic==2.9.0

No new packages needed.

---

## Next Phase Preview

After Phase 2:
- User and session tracking (SQLite)
- Unified vector storage (ChromaDB)
- Message history with pickle serialization
- Document storage and retrieval
- Token counting and chunking utilities
- Auto-folder creation via setup.py

Phase 3 will build orchestrator agent using this infrastructure:
- Load conversation history via retrieve()
- Route questions to specialized workers
- Store conversation after 5000 tokens
- Maintain context across sessions

---

**Phase 2 Ready for Implementation!**

All design decisions finalized:
- Unified ChromaDB schema with source_type filtering
- Pickle serialization for messages
- Config-driven chunk sizes
- Flexible retrieve() function
- snake_case everywhere
- Post-install hook for folder creation
