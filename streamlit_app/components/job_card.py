"""
Job Card Component
Display job listings in card format
"""

import streamlit as st


def render_job_cards(jobs, limit=10):
    """
    Render job cards

    Args:
        jobs: List of job dictionaries
        limit: Number of jobs to display (default: 10)
    """
    if not jobs:
        st.info("No jobs to display")
        return

    # Show only first N jobs
    display_jobs = jobs[:limit] if len(jobs) > limit else jobs

    st.markdown(f"### 🔍 Found {len(jobs)} Jobs" + (f" (Showing top {limit})" if len(jobs) > limit else ""))

    for i, job in enumerate(display_jobs, 1):
        render_single_job_card(job, i)

    # Show more button if there are more jobs
    if len(jobs) > limit:
        if st.button(f"Show {len(jobs) - limit} more jobs"):
            st.session_state.show_all_jobs = True


def render_single_job_card(job, index):
    """Render a single job card"""

    with st.container():
        # Card border
        st.markdown(
            f"""
            <div style="
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                padding: 16px;
                margin-bottom: 16px;
                background-color: #fafafa;
            ">
            """,
            unsafe_allow_html=True
        )

        col1, col2 = st.columns([4, 1])

        with col1:
            # Job title
            st.markdown(f"**{index}. {job.get('title', 'Unknown Title')}**")

            # Company and location
            company = job.get('company', 'Unknown Company')
            location = job.get('location', 'Unknown Location')
            st.caption(f"🏢 {company} • 📍 {location}")

            # Description preview
            description = job.get('description', 'No description available')
            preview = description[:200] + "..." if len(description) > 200 else description
            st.write(preview)

            # Tags
            tags = []
            if job.get('remote'):
                tags.append(job['remote'])
            if job.get('job_type'):
                tags.append(job['job_type'])
            if job.get('experience'):
                tags.append(f"{job['experience']} exp")
            if job.get('salary'):
                tags.append(job['salary'])

            if tags:
                tag_html = " ".join([f'<span style="background-color: #e3f2fd; color: #1976d2; padding: 4px 8px; border-radius: 4px; font-size: 0.8em; margin-right: 4px;">{tag}</span>' for tag in tags])
                st.markdown(tag_html, unsafe_allow_html=True)

        with col2:
            # Platform badge
            platform = job.get('platform', 'Unknown')
            platform_emoji = {
                'linkedin': '🔗',
                'indeed': '🅸',
                'naukri': '🇮🇳'
            }.get(platform.lower(), '🌐')

            st.caption(f"{platform_emoji} {platform.title()}")

            # Actions
            col_save, col_apply = st.columns(2)

            with col_save:
                if st.button("💾", key=f"save_{index}_{job.get('id', i)}", help="Save job"):
                    save_job(job)
                    st.success("Saved!")

            with col_apply:
                url = job.get('url', '#')
                if url and url != '#':
                    st.link_button("Apply", url, use_container_width=True)

        st.markdown("</div>", unsafe_allow_html=True)


def save_job(job):
    """Save job to session state"""
    if 'saved_jobs' not in st.session_state:
        st.session_state.saved_jobs = []

    # Check if already saved
    job_id = job.get('id', job.get('title'))
    if not any(j.get('id') == job_id or j.get('title') == job.get('title') for j in st.session_state.saved_jobs):
        st.session_state.saved_jobs.append(job)
