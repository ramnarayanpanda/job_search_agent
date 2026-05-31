"""
Orchestrator Agent Nodes

Compact node implementations for orchestrator workflow.
"""

import logging
from langchain_core.messages import HumanMessage, AIMessage

from src.agents.orchestrator.state import OrchestratorState
from src.db_utils.sqlite_db import SQLiteDB
from src.db_utils.vector_db import VectorDB
from src.utils.token_counter import count_message_tokens

logger = logging.getLogger(__name__)

# Worker agent graphs (initialized once)
_interview_prep_graph = None
_resume_builder_graph = None
_job_search_graph = None


def initialize_worker_graphs():
    """Initialize worker agent graphs once"""
    global _interview_prep_graph, _resume_builder_graph, _job_search_graph

    if _interview_prep_graph is None:
        from src.agents.interview_prep.graph import create_interview_prep_agent
        _interview_prep_graph = create_interview_prep_agent()
        logger.info("Interview Prep graph initialized")

    if _resume_builder_graph is None:
        from src.agents.resume_builder.graph import create_resume_builder_agent
        _resume_builder_graph = create_resume_builder_agent()
        logger.info("Resume Builder graph initialized")

    if _job_search_graph is None:
        from src.agents.job_search.graph import create_job_search_agent
        _job_search_graph = create_job_search_agent()
        logger.info("Job Search graph initialized")


# ============================================================================
# Global Chains
# ============================================================================

router_chain = None


def initialize_chains():
    """Initialize all chains globally"""
    global router_chain

    from src.agents.orchestrator.chains import create_router_chain

    router_chain = create_router_chain()

    logger.info("Orchestrator chains initialized successfully")


def node_login_and_setup(state: OrchestratorState) -> OrchestratorState:
    """
    Handle login/signup, load chat history, greet user.
    Max 3 retry attempts. If failed → exit immediately.
    """
    db = SQLiteDB()
    max_attempts = 3
    attempt = 0

    while attempt < max_attempts:
        try:
            # Ask login or signup
            choice = input("\nLogin or Signup? (L/S): ").strip().upper()

            if choice == 'S':
                # Signup flow
                name = input("Name: ").strip()
                email = input("Email: ").strip()
                password = input("Password: ").strip()

                # Check if email exists
                if db.email_exists(email):
                    print("❌ Email already registered. Please login instead.")
                    attempt += 1
                    continue

                # Create user
                user_id = db.create_user_with_credentials(email, password, name)
                state['user_id'] = user_id
                state['user_name'] = name
                state['is_new_user'] = True

                logger.info(f"New user created: {email}")
                break

            elif choice == 'L':
                # Login flow
                email = input("Email: ").strip()
                password = input("Password: ").strip()

                # Authenticate
                result = db.authenticate_user(email, password)
                if not result:
                    print("❌ Invalid email or password. Please try again.")
                    attempt += 1
                    continue

                user_id, name = result
                state['user_id'] = user_id
                state['user_name'] = name
                state['is_new_user'] = False

                logger.info(f"User logged in: {email}")
                break

            else:
                print("❌ Invalid choice. Please enter L or S.")
                attempt += 1
                continue

        except Exception as e:
            logger.error(f"Login error: {e}")
            print(f"❌ Error: {e}")
            attempt += 1

    if attempt >= max_attempts:
        print("\n❌ Maximum retry attempts exceeded. Exiting...")
        exit(0)

    # Create session
    session_id = db.create_session(state['user_id'])
    state['session_id'] = session_id

    # Load chat_history_summarized from VectorDB
    vector_db = VectorDB()
    try:
        results = vector_db.retrieve(
            query="",
            metadata_filters={
                "user_id": state['user_id'],
                "agent_name": "orchestrator",
                "source_type": "message"
            },
            top_k=1
        )

        if results and results[0].get('content'):
            # VectorDB returns unpickled messages
            state['chat_history_summarized'] = [AIMessage(content=results[0]['content'])]
            logger.info("Previous conversation loaded from VectorDB")
        else:
            state['chat_history_summarized'] = []
            logger.info("No previous conversation found")

    except Exception as e:
        logger.error(f"Error loading chat history: {e}")
        state['chat_history_summarized'] = []

    # Initialize chat_history
    state['chat_history'] = []

    # Greet user
    if state['is_new_user']:
        greeting = f"Welcome {state['user_name']}, I am your interview and job search assistant. How are you doing today, please feel free to ask any questions related to this."
    else:
        greeting = f"Welcome back {state['user_name']}! How can I help you today?"

    state['chat_history_summarized'].append(AIMessage(content=greeting))
    state['chat_history'].append(AIMessage(content=greeting))

    print("\n" + "="*70)
    print(greeting)
    print("="*70)

    return state


def node_router(state: OrchestratorState) -> OrchestratorState:
    """
    Get user input, classify, call appropriate worker directly.
    Handles 'not_related' and 'exit' internally, loops back for more input.
    """
    # Check if last message is already HumanMessage (from returning worker agent)
    from langchain_core.messages import HumanMessage, AIMessage

    if state['chat_history'] and isinstance(state['chat_history'][-1], HumanMessage):
        # Already have user input from worker agent - use it directly
        user_input = state['chat_history'][-1].content.strip()
        state['current_user_input'] = user_input
        logger.info(f"Using existing user message from worker: {user_input[:50]}...")
    else:
        # No user input yet - prompt for it
        user_input = input("\nYou: ").strip()

        if not user_input:
            # Empty input, ask again
            return state

        state['current_user_input'] = user_input
        state['chat_history_summarized'].append(HumanMessage(content=user_input))
        state['chat_history'].append(HumanMessage(content=user_input))

    # Check for exit keywords
    exit_keywords = ["exit", "quit", "bye", "done", "goodbye"]
    if any(kw in user_input.lower() for kw in exit_keywords):
        state['routing_decision'] = 'exit'
        return state

    # Classify using router chain
    try:
        result_obj = router_chain.invoke({'chat_history_summarized': state['chat_history_summarized']})
        classification = result_obj.routing_decision.strip().lower()

        if classification not in ["interview_prep", "resume_builder", "job_search", "not_related"]:
            classification = "not_related"

        state['routing_decision'] = classification

    except Exception as e:
        logger.error(f"Classification error: {e}")
        state['routing_decision'] = "not_related"

    # Handle not_related directly
    if state['routing_decision'] == 'not_related':
        not_related_msg = "I'm sorry, I can only help with interview preparation, resume building, and job search. Could you rephrase your question? Or if I misunderstood, please clarify."
        state['chat_history_summarized'].append(AIMessage(content=not_related_msg))
        state['chat_history'].append(AIMessage(content=not_related_msg))

        print("\n" + "="*70)
        print(not_related_msg)
        print("="*70)

        # Continue to next iteration
        return state

    # Call appropriate worker graph directly
    logger.info(f"Routing to: {state['routing_decision']}")

    # Prepare worker state
    worker_state = {
        'chat_history': state['chat_history'].copy(),
        'chat_history_summarized': state['chat_history_summarized'].copy(),
        'user_id': state['user_id'],
        'session_id': state['session_id'],
        'routing_decision': '',
        'agent_status': 'active',
        'next_action': 'continue'
    }

    try:
        # Call appropriate worker
        if state['routing_decision'] == 'interview_prep':
            result = _interview_prep_graph.invoke(worker_state)
        elif state['routing_decision'] == 'resume_builder':
            # Add resume-specific fields
            worker_state['resume_file_path'] = None
            worker_state['current_resume_details'] = None
            worker_state['collected_details'] = {}
            worker_state['resume_format'] = 'format1'
            worker_state['pdf_path'] = None
            worker_state['follow_up_asked'] = False
            result = _resume_builder_graph.invoke(worker_state)
        elif state['routing_decision'] == 'job_search':
            # Add job search specific fields
            worker_state['search_params'] = {}
            worker_state['param_collection_attempts'] = 0
            worker_state['linkedin_jobs'] = []
            worker_state['indeed_jobs'] = []
            worker_state['naukri_jobs'] = []
            worker_state['all_jobs'] = []
            worker_state['top_jobs_by_recency'] = []
            worker_state['ranked_jobs'] = []
            result = _job_search_graph.invoke(worker_state)
        else:
            result = worker_state

        # Update orchestrator state with worker results
        state['chat_history'] = result.get('chat_history', state['chat_history'])
        state['chat_history_summarized'] = result.get('chat_history_summarized', state['chat_history_summarized'])

    except Exception as e:
        logger.error(f"Worker error: {e}", exc_info=True)
        error_msg = f"Sorry, I encountered an error: {str(e)}"
        state['chat_history'].append(AIMessage(content=error_msg))
        state['chat_history_summarized'].append(AIMessage(content=error_msg))
        print("\n" + "="*70)
        print(error_msg)
        print("="*70)

    return state


def node_exit(state: OrchestratorState) -> OrchestratorState:
    """
    Call summarization, save session, goodbye.
    """
    logger.info("Exiting - calling summarization agent")

    # Call summarization agent to save everything
    from src.agents.summarization.graph import create_summarization_agent

    summarizer = create_summarization_agent()

    summarization_input = {
        "chat_history": state['chat_history'],
        "chat_history_summarized": state['chat_history_summarized'],
        "user_id": state['user_id'],
        "session_id": state['session_id'],
        "agent_name": "orchestrator",
        "save_to_db": True,
        "summary_message": AIMessage(content=""),
        "summary_heading": ""
    }

    try:
        summarizer.invoke(summarization_input)
        logger.info("Conversation saved to VectorDB")
    except Exception as e:
        logger.error(f"Summarization error: {e}")

    # Update session in SQLite
    db = SQLiteDB()
    try:
        db.update_session_activity(
            session_id=state['session_id'],
            message_count=len(state['chat_history']),
            total_tokens=count_message_tokens(state['chat_history'])
        )
        logger.info("Session updated in SQLiteDB")
    except Exception as e:
        logger.error(f"Session update error: {e}")

    print("\n" + "="*70)
    print("Session saved. Goodbye! 👋")
    print("="*70)

    return state
