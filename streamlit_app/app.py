"""
Job Search Assistant - Streamlit App
Main entry point
"""

import streamlit as st
import sys
import warnings
from pathlib import Path

# Suppress SSL warnings
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.filterwarnings('ignore', message='Unverified HTTPS request')

# Add parent directory to path for imports
parent_dir = Path(__file__).parent.parent
sys.path.insert(0, str(parent_dir))

from components.auth import show_auth_page
from components.chat import show_chat_page
from utils.session_manager import initialize_session_state

# Page config
st.set_page_config(
    page_title="Job Search Assistant",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    /* Chat message styling */
    .stChatMessage {
        padding: 1rem;
        border-radius: 0.5rem;
        margin-bottom: 0.5rem;
    }

    /* Agent tag styling */
    .agent-tag {
        display: inline-block;
        padding: 0.2rem 0.5rem;
        border-radius: 0.3rem;
        font-size: 0.8rem;
        font-weight: 600;
        margin-bottom: 0.5rem;
    }

    .agent-interview {
        background-color: #e3f2fd;
        color: #1976d2;
    }

    .agent-resume {
        background-color: #f3e5f5;
        color: #7b1fa2;
    }

    .agent-job {
        background-color: #e8f5e9;
        color: #388e3c;
    }

    /* Hide streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
</style>
""", unsafe_allow_html=True)

# Initialize session state
initialize_session_state()

# Main app logic
def main():
    """Main app entry point"""

    # Check authentication
    if not st.session_state.is_logged_in:
        show_auth_page()
    else:
        show_chat_page()

if __name__ == "__main__":
    main()
