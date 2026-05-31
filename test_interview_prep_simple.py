"""
Simple Test for Interview Prep Agent

Tests the clean, compact implementation.
"""

import logging
from langchain_core.messages import HumanMessage

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def test_interview_prep():
    """Test Interview Prep Agent with simple conversation"""

    try:
        from src.agents.interview_prep.graph import create_interview_prep_agent
        from src.agents.interview_prep.state import InterviewPrepState

        logger.info("="*70)
        logger.info("Creating Interview Prep Agent")
        logger.info("="*70)

        # Create agent
        agent = create_interview_prep_agent()
        logger.info("✅ Agent created successfully")

        # Create initial state
        initial_state: InterviewPrepState = {
            "chat_history": [
                HumanMessage(content="What is a closure in JavaScript?")
            ],
            "chat_history_summarized": [
                HumanMessage(content="What is a closure in JavaScript?")
            ],
            "user_id": "test_user_123",
            "session_id": "test_session_456",
            "routing_decision": "",
            "agent_status": "active",
            "next_action": "continue"
        }

        logger.info("\n" + "="*70)
        logger.info("Testing: Simple Technical Question")
        logger.info("="*70)
        logger.info(f"Question: {initial_state['chat_history'][0].content}")

        # Invoke agent
        logger.info("\nInvoking agent...")
        result = agent.invoke(initial_state)

        logger.info("\n" + "="*70)
        logger.info("Agent completed!")
        logger.info("="*70)
        logger.info(f"Status: {result.get('agent_status', 'N/A')}")
        logger.info(f"Routing decision: {result.get('routing_decision', 'N/A')}")
        logger.info(f"Messages in chat_history: {len(result['chat_history'])}")

        logger.info("\n✅ Test completed successfully!")

        return True

    except Exception as e:
        logger.error(f"\n❌ Test failed: {e}", exc_info=True)
        return False


if __name__ == "__main__":
    logger.info("Starting Interview Prep Agent Test\n")
    success = test_interview_prep()

    if success:
        logger.info("\n🎉 All tests passed!")
    else:
        logger.error("\n❌ Tests failed - check errors above")
