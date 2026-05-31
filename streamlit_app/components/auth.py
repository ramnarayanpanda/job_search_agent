"""
Authentication Component
Login and Signup pages
"""

import streamlit as st
from src.db_utils.sqlite_db import SQLiteDB
from src.db_utils.vector_db import VectorDB
from langchain_core.messages import AIMessage


def show_auth_page():
    """Show login/signup page"""

    # Center the form
    col1, col2, col3 = st.columns([1, 2, 1])

    with col2:
        st.title("🎯 Job Search Assistant")
        st.markdown("---")

        # Tabs for Login/Signup
        tab1, tab2 = st.tabs(["Login", "Sign Up"])

        with tab1:
            show_login_form()

        with tab2:
            show_signup_form()


def show_login_form():
    """Show login form"""
    st.subheader("Welcome Back!")

    with st.form("login_form"):
        email = st.text_input("Email", placeholder="your.email@example.com")
        password = st.text_input("Password", type="password", placeholder="Enter your password")

        submit = st.form_submit_button("Login", use_container_width=True)

        if submit:
            if not email or not password:
                st.error("Please enter both email and password")
                return

            # Authenticate
            db = SQLiteDB()
            result = db.authenticate_user(email, password)

            if result:
                user_id, name = result

                # Set session state
                st.session_state.user_id = user_id
                st.session_state.user_name = name
                st.session_state.is_logged_in = True

                # Create session
                st.session_state.session_id = db.create_session(user_id)

                # Load previous conversation
                load_previous_conversation(user_id)

                st.success(f"Welcome back, {name}!")
                st.rerun()
            else:
                st.error("Invalid email or password")


def show_signup_form():
    """Show signup form"""
    st.subheader("Create Account")

    with st.form("signup_form"):
        name = st.text_input("Full Name", placeholder="John Doe")
        email = st.text_input("Email", placeholder="your.email@example.com")
        password = st.text_input("Password", type="password", placeholder="Create a password")

        submit = st.form_submit_button("Sign Up", use_container_width=True)

        if submit:
            if not name or not email or not password:
                st.error("Please fill in all fields")
                return

            db = SQLiteDB()

            # Check if email exists
            if db.email_exists(email):
                st.error("Email already registered. Please login instead.")
                return

            # Create user
            try:
                user_id = db.create_user_with_credentials(email, password, name)

                # Set session state
                st.session_state.user_id = user_id
                st.session_state.user_name = name
                st.session_state.is_logged_in = True

                # Create session
                st.session_state.session_id = db.create_session(user_id)

                # Empty chat history for new user
                st.session_state.chat_history = []
                st.session_state.chat_history_summarized = []

                st.success(f"Welcome, {name}!")
                st.rerun()
            except Exception as e:
                st.error(f"Error creating account: {e}")


def load_previous_conversation(user_id: str):
    """Load previous conversation from VectorDB"""
    try:
        vector_db = VectorDB()
        results = vector_db.retrieve(
            query="",
            metadata_filters={
                "user_id": user_id,
                "agent_name": "orchestrator",
                "source_type": "message"
            },
            top_k=1
        )

        if results and results[0].get('content'):
            # Load as chat_history_summarized
            st.session_state.chat_history_summarized = [
                AIMessage(content=results[0]['content'])
            ]
        else:
            st.session_state.chat_history_summarized = []

    except Exception as e:
        st.warning(f"Could not load previous conversation: {e}")
        st.session_state.chat_history_summarized = []
