#!/bin/bash

# Run Streamlit App
# Usage: ./run_streamlit.sh

echo "Starting Job Search Assistant Streamlit App..."
echo "=============================================="

# Use the Python environment
PYTHON_ENV="/Users/rampanda/Documents/llm-algo-eval/other_repos/job_search_agent/job_search_agent_env_py312/bin/python"
STREAMLIT_CMD="/Users/rampanda/Documents/llm-algo-eval/other_repos/job_search_agent/job_search_agent_env_py312/bin/streamlit"

# Run streamlit
$STREAMLIT_CMD run streamlit_app/app.py

echo ""
echo "App closed."
