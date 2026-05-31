"""
Chat Component
Main chat interface
"""

import streamlit as st
from utils.agent_interface import process_user_message
from utils.session_manager import clear_session, start_new_chat
from components.sidebar import show_sidebar
from components.job_card import render_job_cards


def show_chat_page():
    """Show main chat page"""

    # Sidebar
    show_sidebar()

    # Header
    show_header()

    # Chat history
    show_chat_history()

    # Input area
    show_input_area()


def show_header():
    """Show page header"""
    col1, col2, col3 = st.columns([3, 2, 1])

    with col1:
        st.title("🎯 Job Search Assistant")

    with col2:
        st.write(f"👤 {st.session_state.user_name}")

    with col3:
        if st.button("Logout", use_container_width=True):
            clear_session()
            st.rerun()

    st.markdown("---")


def show_chat_history():
    """Display chat history"""

    # Welcome message for new users
    if len(st.session_state.chat_history) == 0:
        if st.session_state.chat_history_summarized:
            # Returning user with loaded history
            greeting = f"Welcome back, {st.session_state.user_name}! I have your previous conversation loaded. How can I help you today?"
        else:
            # Brand new user
            greeting = f"Welcome {st.session_state.user_name}! I am your interview and job search assistant. How are you doing today? Please feel free to ask any questions related to interview preparation, resume building, or job search."

        # Display welcome message
        with st.chat_message("assistant", avatar="🤖"):
            st.markdown(greeting)

    # Display chat messages
    for msg in st.session_state.chat_history:
        if msg['role'] == 'user':
            with st.chat_message("user"):
                st.markdown(msg['content'])
        else:
            with st.chat_message("assistant", avatar="🤖"):
                # Agent indicator
                if msg.get('agent'):
                    agent_name = msg['agent'].replace('_', ' ').title()
                    agent_class = f"agent-{msg['agent'].split('_')[0]}"
                    st.markdown(
                        f'<div class="agent-tag {agent_class}">📍 {agent_name}</div>',
                        unsafe_allow_html=True
                    )

                # Message content
                st.markdown(msg['content'])

                # Specialized rendering
                if msg.get('jobs'):
                    render_job_cards(msg['jobs'])

                if msg.get('sources'):
                    render_sources(msg['sources'])

                if msg.get('resume_pdf'):
                    render_resume_download(msg['resume_pdf'])


def show_input_area():
    """Show input area at bottom"""

    # Chat input
    user_input = st.chat_input("Type your message here...")

    if user_input:
        # Add user message to chat
        st.session_state.chat_history.append({
            'role': 'user',
            'content': user_input
        })

        # Process message
        with st.spinner("🤔 Thinking..."):
            response = process_user_message(user_input)

        # Add AI response to chat
        st.session_state.chat_history.append({
            'role': 'assistant',
            'content': response['content'],
            'agent': response.get('agent'),
            'jobs': response.get('jobs'),
            'sources': response.get('sources'),
            'resume_pdf': response.get('resume_pdf')
        })

        # Rerun to display new messages
        st.rerun()


def render_sources(sources):
    """Render research sources"""
    if not sources:
        return

    with st.expander("📚 Sources"):
        for i, source in enumerate(sources, 1):
            st.markdown(f"{i}. [{source.get('title', 'Source')}]({source.get('url', '#')})")


def render_resume_download(pdf_path):
    """Render resume download button"""
    if not pdf_path:
        return

    try:
        with open(pdf_path, "rb") as f:
            st.download_button(
                label="⬇️ Download Resume",
                data=f,
                file_name="resume.pdf",
                mime="application/pdf",
                use_container_width=True
            )
    except Exception as e:
        st.error(f"Could not load resume: {e}")
