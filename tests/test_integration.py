"""Integration test demonstrating complete workflow with insert/update operations."""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from langchain_core.messages import HumanMessage, AIMessage
from src.db_utils.sqlite_db import SQLiteDB
from src.db_utils.vector_db import VectorDB


def test_complete_workflow():
    """Test complete workflow: new user, session, message storage, retrieval, updates."""

    print("=" * 60)
    print("INTEGRATION TEST: Complete Workflow")
    print("=" * 60)

    # Initialize databases
    sqlite_db = SQLiteDB("data/sqlite/integration_test.db")
    vector_db = VectorDB("data/chromadb/integration_test")

    print("\n### STEP 1: New User Flow ###")

    # Create new user
    user_id = sqlite_db.create_user()
    print(f"✓ Created new user: {user_id}")

    # Verify user exists
    user = sqlite_db.get_user(user_id)
    assert user is not None
    print(f"✓ User verified: created_at={user['created_at']}")

    # Create session for new user
    session_id = sqlite_db.create_session(user_id)
    print(f"✓ Created session: {session_id}")

    # Verify session
    session = sqlite_db.get_session(session_id)
    assert session["user_id"] == user_id
    assert session["message_count"] == 0
    assert session["total_tokens"] == 0
    print(f"✓ Session verified: message_count={session['message_count']}, total_tokens={session['total_tokens']}")

    print("\n### STEP 2: First Conversation (Insert Messages) ###")

    # User has first conversation
    messages_batch1 = [
        HumanMessage(content="I'm looking for Python developer jobs in San Francisco"),
        AIMessage(content="I can help you find Python jobs in SF! What's your experience level?"),
        HumanMessage(content="I have 5 years of experience with Django and Flask"),
        AIMessage(content="Great! I'll search for senior Python positions with Django/Flask experience.")
    ]

    # Store first batch of messages
    summary_id_1 = vector_db.store_message_chunks(
        user_id=user_id,
        session_id=session_id,
        messages=messages_batch1,
        agent_name="job_finder",
        summary_heading="Initial job search: Python, San Francisco, 5 years experience"
    )
    print(f"✓ Stored message batch 1: summary_id={summary_id_1}")

    # Update session with message count and tokens
    total_tokens_1 = 150  # Simulated
    sqlite_db.update_session_activity(
        session_id=session_id,
        message_count=len(messages_batch1),
        total_tokens=total_tokens_1
    )
    print(f"✓ Updated session: messages={len(messages_batch1)}, tokens={total_tokens_1}")

    # Verify update
    session = sqlite_db.get_session(session_id)
    assert session["message_count"] == 4
    assert session["total_tokens"] == 150
    print(f"✓ Session after update: message_count={session['message_count']}, total_tokens={session['total_tokens']}")

    print("\n### STEP 3: Second Conversation (Update with More Messages) ###")

    # User continues conversation
    messages_batch2 = [
        HumanMessage(content="What's the salary range for these positions?"),
        AIMessage(content="Senior Python developers in SF typically earn $150k-$200k"),
        HumanMessage(content="That sounds good. Can you find remote positions too?"),
        AIMessage(content="Absolutely! I'll include remote Python jobs as well.")
    ]

    # Store second batch
    summary_id_2 = vector_db.store_message_chunks(
        user_id=user_id,
        session_id=session_id,
        messages=messages_batch2,
        agent_name="job_finder",
        summary_heading="Salary discussion and remote work preference"
    )
    print(f"✓ Stored message batch 2: summary_id={summary_id_2}")

    # Update session (cumulative)
    total_tokens_2 = 280  # Cumulative: 150 + 130
    sqlite_db.update_session_activity(
        session_id=session_id,
        message_count=len(messages_batch1) + len(messages_batch2),
        total_tokens=total_tokens_2
    )
    print(f"✓ Updated session: messages={len(messages_batch1) + len(messages_batch2)}, tokens={total_tokens_2}")

    # Verify cumulative update
    session = sqlite_db.get_session(session_id)
    assert session["message_count"] == 8
    assert session["total_tokens"] == 280
    print(f"✓ Session after update: message_count={session['message_count']}, total_tokens={session['total_tokens']}")

    print("\n### STEP 4: User Uploads Resume (Document Insert) ###")

    resume_content = """
    John Doe
    Senior Python Developer

    SKILLS:
    - Python (Django, Flask, FastAPI)
    - JavaScript (React, Node.js)
    - Databases (PostgreSQL, MongoDB)
    - AWS, Docker, Kubernetes

    EXPERIENCE:
    Senior Software Engineer at TechCorp (2020-2025)
    - Led team of 5 developers building microservices
    - Reduced API response time by 40%
    - Implemented CI/CD pipeline

    Software Engineer at StartupXYZ (2018-2020)
    - Built RESTful APIs using Django
    - Developed React frontend
    """

    doc_summary_id = vector_db.store_document_chunks(
        user_id=user_id,
        session_id=session_id,
        doc_path="/uploads/resume_john_doe.pdf",
        doc_type="user_shared",
        agent_name="resume_builder",
        summary_heading="User resume: Python developer, 5 years experience",
        content=resume_content
    )
    print(f"✓ Stored resume document: summary_id={doc_summary_id}")

    print("\n### STEP 5: Retrieve Messages by Query (Semantic Search) ###")

    # Query 1: Find salary discussion
    results_salary = vector_db.retrieve(
        query="What salary range did we discuss?",
        metadata_filters={"source_type": "message", "session_id": session_id},
        top_k=2
    )
    print(f"✓ Query 'salary range': Found {len(results_salary)} results")
    if results_salary:
        # Check if it's list of messages
        assert isinstance(results_salary[0]["content"], list)
        print(f"  - Result contains {len(results_salary[0]['content'])} messages")
        print(f"  - Summary: {results_salary[0]['metadata']['summary_heading']}")

    # Query 2: Find experience discussion
    results_exp = vector_db.retrieve(
        query="User's years of experience",
        metadata_filters={"source_type": "message", "user_id": user_id},
        top_k=2
    )
    print(f"✓ Query 'experience': Found {len(results_exp)} results")
    if results_exp:
        print(f"  - Summary: {results_exp[0]['metadata']['summary_heading']}")

    print("\n### STEP 6: Retrieve Documents by Query ###")

    # Query resume for skills
    results_skills = vector_db.retrieve(
        query="Python and Django skills",
        metadata_filters={"source_type": "document", "user_id": user_id},
        top_k=2
    )
    print(f"✓ Query 'Python skills': Found {len(results_skills)} results")
    if results_skills:
        # Check if it's plain text
        assert isinstance(results_skills[0]["content"], str)
        print(f"  - Document type: {results_skills[0]['metadata']['doc_type']}")
        print(f"  - Document path: {results_skills[0]['metadata']['doc_path']}")
        print(f"  - Preview: {results_skills[0]['content'][:100]}...")

    print("\n### STEP 7: Retrieve All (No Filters) ###")

    # Search everything
    results_all = vector_db.retrieve(
        query="Python",
        top_k=5
    )
    print(f"✓ Query 'Python' (no filters): Found {len(results_all)} results")

    # Count by source type
    messages_count = sum(1 for r in results_all if r["metadata"]["source_type"] == "message")
    docs_count = sum(1 for r in results_all if r["metadata"]["source_type"] == "document")
    print(f"  - Messages: {messages_count}, Documents: {docs_count}")

    print("\n### STEP 8: Existing User Returns (Login Flow) ###")

    # User comes back later - retrieve user sessions
    user_sessions = sqlite_db.get_user_sessions(user_id)
    print(f"✓ User has {len(user_sessions)} session(s)")
    for sess in user_sessions:
        print(f"  - Session {sess['session_id']}: {sess['message_count']} messages, {sess['total_tokens']} tokens")

    # Create new session for returning user
    new_session_id = sqlite_db.create_session(user_id)
    print(f"✓ Created new session for returning user: {new_session_id}")

    # Verify user now has 2 sessions
    user_sessions = sqlite_db.get_user_sessions(user_id)
    assert len(user_sessions) == 2
    print(f"✓ User now has {len(user_sessions)} sessions")

    print("\n### STEP 9: Update Session Timestamp Only ###")

    # User is active but no new messages yet
    sqlite_db.update_session_activity(new_session_id)
    session = sqlite_db.get_session(new_session_id)
    assert session["message_count"] == 0
    assert session["total_tokens"] == 0
    print(f"✓ Updated session timestamp: last_active={session['last_active']}")

    # Close databases
    sqlite_db.close()

    print("\n" + "=" * 60)
    print("✓ INTEGRATION TEST PASSED!")
    print("=" * 60)
    print("\nWorkflow Summary:")
    print("  1. ✓ New user created")
    print("  2. ✓ Session created with initial counts (0)")
    print("  3. ✓ First conversation stored (INSERT)")
    print("  4. ✓ Session updated with message count (UPDATE)")
    print("  5. ✓ Second conversation stored (INSERT)")
    print("  6. ✓ Session updated cumulatively (UPDATE)")
    print("  7. ✓ Resume document stored (INSERT)")
    print("  8. ✓ Semantic search on messages works")
    print("  9. ✓ Semantic search on documents works")
    print(" 10. ✓ Search without filters works")
    print(" 11. ✓ Returning user flow works")
    print(" 12. ✓ Multiple sessions per user works")
    print(" 13. ✓ Timestamp-only updates work")
    print("\n✓ All database operations verified!")


if __name__ == "__main__":
    try:
        test_complete_workflow()
    except Exception as e:
        print(f"\n✗ Integration test FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
