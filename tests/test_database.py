"""Tests for database utilities."""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from langchain_core.messages import HumanMessage, AIMessage
from src.db_utils.sqlite_db import SQLiteDB
from src.db_utils.vector_db import VectorDB
from src.utils.token_counter import count_tokens, count_message_tokens
from src.utils.chunk_utils import chunk_messages, chunk_text


def test_token_counter():
    """Test token counting utilities."""
    print("\n=== Testing Token Counter ===")

    # Test text token counting
    text = "Hello world, this is a test message."
    tokens = count_tokens(text)
    print(f"✓ Text token count: {tokens}")
    assert tokens > 0

    # Test message token counting
    messages = [
        HumanMessage(content="Hello, how are you?"),
        AIMessage(content="I'm doing well, thank you!")
    ]
    total_tokens = count_message_tokens(messages)
    print(f"✓ Message token count: {total_tokens}")
    assert total_tokens > 0

    print("✓ Token counter tests PASSED\n")


def test_chunk_utils():
    """Test chunking utilities."""
    print("\n=== Testing Chunk Utils ===")

    # Test message chunking
    messages = [
        HumanMessage(content="Hello " * 100),  # ~130 tokens
        AIMessage(content="Hi " * 100),        # ~130 tokens
        HumanMessage(content="How are you? " * 50),  # ~195 tokens
        AIMessage(content="Good " * 100),      # ~130 tokens
    ]

    chunks = chunk_messages(messages, chunk_size=300)
    print(f"✓ Created {len(chunks)} chunks from {len(messages)} messages")
    assert len(chunks) >= 1
    assert all(isinstance(chunk, list) for chunk in chunks)

    # Test document chunking
    text = "\n\n".join([f"This is paragraph {i}. " * 50 for i in range(10)])
    doc_chunks = chunk_text(text, chunk_size=500)
    print(f"✓ Created {len(doc_chunks)} chunks from document")
    assert len(doc_chunks) > 1
    assert all(isinstance(chunk, str) for chunk in doc_chunks)

    print("✓ Chunk utils tests PASSED\n")


def test_sqlite():
    """Test SQLite operations."""
    print("\n=== Testing SQLite ===")

    # Use temporary database
    db = SQLiteDB("data/sqlite/test_db.db")

    # Create user
    user_id = db.create_user()
    print(f"✓ Created user: {user_id}")
    assert user_id is not None

    # Get user
    user = db.get_user(user_id)
    print(f"✓ Retrieved user: {user['user_id']}")
    assert user["user_id"] == user_id

    # Create session
    session_id = db.create_session(user_id)
    print(f"✓ Created session: {session_id}")
    assert session_id is not None

    # Get session
    session = db.get_session(session_id)
    print(f"✓ Retrieved session: {session['session_id']}")
    assert session["session_id"] == session_id
    assert session["user_id"] == user_id
    assert session["message_count"] == 0
    assert session["total_tokens"] == 0

    # Update session activity
    db.update_session_activity(session_id, message_count=5, total_tokens=1000)
    session = db.get_session(session_id)
    print(f"✓ Updated session: messages={session['message_count']}, tokens={session['total_tokens']}")
    assert session["message_count"] == 5
    assert session["total_tokens"] == 1000

    # Get user sessions
    sessions = db.get_user_sessions(user_id)
    print(f"✓ Retrieved {len(sessions)} sessions for user")
    assert len(sessions) >= 1

    db.close()
    print("✓ SQLite tests PASSED\n")


def test_chromadb():
    """Test ChromaDB operations."""
    print("\n=== Testing ChromaDB ===")

    # Use temporary database
    vector_db = VectorDB("data/chromadb/test_db")

    # Create test messages
    messages = [
        HumanMessage(content="I'm looking for Python jobs in San Francisco"),
        AIMessage(content="I can help you find Python jobs in SF!"),
        HumanMessage(content="I need at least $150k salary"),
        AIMessage(content="Got it, filtering for $150k+ positions")
    ]

    # Store message chunks
    summary_id = vector_db.store_message_chunks(
        user_id="test-user-123",
        session_id="test-session-456",
        messages=messages,
        agent_name="job_finder",
        summary_heading="Python jobs San Francisco salary discussion"
    )
    print(f"✓ Stored message chunks with summary_id: {summary_id}")
    assert summary_id != ""

    # Retrieve with filters (messages only)
    results = vector_db.retrieve(
        query="What salary did the user mention?",
        metadata_filters={"source_type": "message", "user_id": "test-user-123"},
        top_k=2
    )
    print(f"✓ Retrieved {len(results)} results with message filter")
    assert len(results) > 0

    # Verify content is list of messages (unpickled)
    content = results[0]["content"]
    print(f"✓ Content type: {type(content)}")
    assert isinstance(content, list)
    assert all(isinstance(msg, (HumanMessage, AIMessage)) for msg in content)

    # Store document chunks
    doc_content = "Resume for Software Engineer\n\nSkills: Python, JavaScript, React\n\nExperience: 5 years at tech companies"
    doc_summary_id = vector_db.store_document_chunks(
        user_id="test-user-123",
        session_id="test-session-456",
        doc_path="/path/to/resume.txt",
        doc_type="user_shared",
        agent_name="resume_builder",
        summary_heading="User resume with Python skills",
        content=doc_content
    )
    print(f"✓ Stored document chunks with summary_id: {doc_summary_id}")
    assert doc_summary_id != ""

    # Retrieve with filters (documents only)
    doc_results = vector_db.retrieve(
        query="Python experience",
        metadata_filters={"source_type": "document", "user_id": "test-user-123"},
        top_k=2
    )
    print(f"✓ Retrieved {len(doc_results)} results with document filter")
    assert len(doc_results) > 0

    # Verify content is plain text
    doc_text = doc_results[0]["content"]
    print(f"✓ Document content type: {type(doc_text)}")
    assert isinstance(doc_text, str)

    # Retrieve without filters (searches everything)
    all_results = vector_db.retrieve(
        query="Python",
        top_k=5
    )
    print(f"✓ Retrieved {len(all_results)} results without filters")
    assert len(all_results) > 0

    print("✓ ChromaDB tests PASSED\n")


if __name__ == "__main__":
    print("=" * 60)
    print("Database Tests")
    print("=" * 60)

    try:
        test_token_counter()
        test_chunk_utils()
        test_sqlite()
        test_chromadb()

        print("=" * 60)
        print("✓ All tests PASSED!")
        print("=" * 60)

    except Exception as e:
        print(f"\n✗ Test FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
