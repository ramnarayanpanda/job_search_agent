"""
Session State Manager
Handles Streamlit session state initialization and management
"""

import streamlit as st
from datetime import datetime


def initialize_session_state():
    """Initialize all session state variables"""

    # Authentication state
    if 'is_logged_in' not in st.session_state:
        st.session_state.is_logged_in = False

    if 'user_id' not in st.session_state:
        st.session_state.user_id = None

    if 'user_name' not in st.session_state:
        st.session_state.user_name = None

    if 'session_id' not in st.session_state:
        st.session_state.session_id = None

    # Chat state
    if 'chat_history' not in st.session_state:
        st.session_state.chat_history = []

    if 'chat_history_summarized' not in st.session_state:
        st.session_state.chat_history_summarized = []

    # Current agent
    if 'current_agent' not in st.session_state:
        st.session_state.current_agent = None

    # Job search state
    if 'jobs' not in st.session_state:
        st.session_state.jobs = []

    if 'saved_jobs' not in st.session_state:
        st.session_state.saved_jobs = []

    # Resume builder state
    if 'resume_pdf_path' not in st.session_state:
        st.session_state.resume_pdf_path = None

    # Processing state
    if 'is_processing' not in st.session_state:
        st.session_state.is_processing = False


def clear_session():
    """Clear session state (logout)"""
    st.session_state.is_logged_in = False
    st.session_state.user_id = None
    st.session_state.user_name = None
    st.session_state.session_id = None
    st.session_state.chat_history = []
    st.session_state.chat_history_summarized = []
    st.session_state.current_agent = None
    st.session_state.jobs = []
    st.session_state.saved_jobs = []
    st.session_state.resume_pdf_path = None


def start_new_chat():
    """Start a new chat session"""
    st.session_state.chat_history = []
    st.session_state.chat_history_summarized = []
    st.session_state.current_agent = None
    st.session_state.jobs = []
    st.session_state.resume_pdf_path = None

    # Create new session in DB
    from src.db_utils.sqlite_db import SQLiteDB
    db = SQLiteDB()
    st.session_state.session_id = db.create_session(st.session_state.user_id)
