"""
Job Search Assistant - Main Entry Point

Orchestrator-based multi-agent system for interview prep, resume building, and job search.
"""

import logging
import warnings

# Suppress ALL warnings globally
warnings.filterwarnings('ignore')
import urllib3
urllib3.disable_warnings()

from src.agents.orchestrator.graph import create_orchestrator_agent
from langchain_core.messages import AIMessage

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def main():
    """Main entry point"""
    logger.info("="*80)
    logger.info("JOB SEARCH ASSISTANT - Starting")
    logger.info("="*80)

    # Create orchestrator agent
    orchestrator = create_orchestrator_agent()

    # Initial state
    initial_state = {
        "chat_history": [],
        "chat_history_summarized": [],
        "user_id": "",
        "user_name": "",
        "session_id": "",
        "is_new_user": False,
        "routing_decision": "",
        "current_user_input": "",
        "agent_status": "active",
        "next_action": "continue"
    }

    try:
        # Run orchestrator
        orchestrator.invoke(initial_state)

    except KeyboardInterrupt:
        logger.info("\nInterrupted by user")
        print("\n\nSession interrupted. Goodbye!")

    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
        print(f"\n\nError occurred: {e}")

    finally:
        logger.info("="*80)
        logger.info("JOB SEARCH ASSISTANT - Ended")
        logger.info("="*80)


if __name__ == "__main__":
    main()
