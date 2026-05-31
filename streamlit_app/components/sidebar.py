"""
Sidebar Component
Session history and navigation
"""

import streamlit as st
from utils.session_manager import start_new_chat


def show_sidebar():
    """Show sidebar with session history"""

    with st.sidebar:
        st.header("💬 Conversations")

        # New session button
        if st.button("+ New Chat", use_container_width=True):
            start_new_chat()
            st.rerun()

        st.markdown("---")

        # Current session info
        if st.session_state.current_agent:
            agent_name = st.session_state.current_agent.replace('_', ' ').title()
            st.info(f"**Current Mode:** {agent_name}")

        # Message count
        msg_count = len(st.session_state.chat_history)
        if msg_count > 0:
            st.caption(f"Messages in this session: {msg_count}")

        st.markdown("---")

        # Quick actions based on current agent
        st.subheader("Quick Actions")

        if st.session_state.current_agent == 'job_search':
            show_job_search_actions()
        elif st.session_state.current_agent == 'resume_builder':
            show_resume_actions()
        elif st.session_state.current_agent == 'interview_prep':
            show_interview_actions()


def show_job_search_actions():
    """Show job search specific actions"""
    if st.session_state.jobs:
        st.caption(f"**Jobs Found:** {len(st.session_state.jobs)}")

        if st.button("📊 View All Jobs", use_container_width=True):
            # Trigger display of all jobs
            st.session_state.show_all_jobs = True

    if st.session_state.saved_jobs:
        st.caption(f"**Saved Jobs:** {len(st.session_state.saved_jobs)}")

        if st.button("💾 View Saved Jobs", use_container_width=True):
            st.session_state.show_saved_jobs = True


def show_resume_actions():
    """Show resume builder specific actions"""
    if st.session_state.resume_pdf_path:
        st.success("✅ Resume Generated")

        try:
            with open(st.session_state.resume_pdf_path, "rb") as f:
                st.download_button(
                    label="⬇️ Download Resume",
                    data=f,
                    file_name="resume.pdf",
                    mime="application/pdf",
                    use_container_width=True
                )
        except Exception as e:
            st.error(f"Could not load resume: {e}")

    # File uploader for existing resume
    uploaded_file = st.file_uploader(
        "Upload Existing Resume",
        type=['pdf', 'docx'],
        help="Upload your current resume to update it"
    )

    if uploaded_file:
        st.success(f"Uploaded: {uploaded_file.name}")
        # TODO: Process uploaded resume


def show_interview_actions():
    """Show interview prep specific actions"""
    st.caption("💡 **Tips:**")
    st.caption("• Ask technical questions")
    st.caption("• Request code examples")
    st.caption("• Deep dive into topics")
