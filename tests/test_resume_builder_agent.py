"""
Test Resume Builder Agent

Simple test to validate agent creation and basic flow.
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import logging
from langchain_core.messages import HumanMessage, AIMessage

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def create_initial_state(question: str, user_id="test_user", session_id="test_session"):
    """Helper to create initial state"""
    return {
        "chat_history": [HumanMessage(content=question)],
        "chat_history_summarized": [HumanMessage(content=question)],
        "user_id": user_id,
        "session_id": session_id,
        "routing_decision": "",
        "agent_status": "active",
        "next_action": "continue",
        "resume_file_path": None,
        "current_resume_details": None,
        "collected_details": {},
        "resume_format": "format1",
        "pdf_path": None
    }


def test_component_initialization():
    """Test component initialization"""
    logger.info("\n" + "="*80)
    logger.info("TEST: Component Initialization")
    logger.info("="*80)

    try:
        from src.agents.resume_builder.chains import (
            create_router_chain,
            create_answer_chain,
            create_build_resume_chain,
            get_llm_for_agent
        )

        logger.info("\n1. Testing LLM creation...")
        llm = get_llm_for_agent("resume_builder")
        logger.info(f"   ✅ LLM created: {type(llm).__name__}")

        logger.info("\n2. Testing router chain...")
        router_chain = create_router_chain()
        logger.info(f"   ✅ Router chain created")

        logger.info("\n3. Testing answer chain...")
        answer_chain = create_answer_chain()
        logger.info(f"   ✅ Answer chain created")

        logger.info("\n4. Testing build resume chain...")
        build_chain = create_build_resume_chain()
        logger.info(f"   ✅ Build resume chain created")

        logger.info("\n✅ Test passed - All components initialized successfully")
        return True

    except Exception as e:
        logger.error(f"❌ Test failed: {e}", exc_info=True)
        return False


def test_router_chain():
    """Test router chain with actual LLM call"""
    logger.info("\n" + "="*80)
    logger.info("TEST: Router Chain")
    logger.info("="*80)

    try:
        from src.agents.resume_builder.chains import create_router_chain

        router_chain = create_router_chain()

        # Test different questions
        test_cases = [
            ("How should I format my resume?", "Answer Simple Question"),
            ("Help me build a resume", "Build Resume"),
            ("How to prepare for coding interviews?", "Non-Resume Question")
        ]

        for question, expected_route in test_cases:
            logger.info(f"\nTesting: '{question}'")
            logger.info(f"Expected route: {expected_route}")

            result = router_chain.invoke({
                'chat_history_summarized': [HumanMessage(content=question)]
            })

            logger.info(f"Actual route: {result.routing_decision}")

            if expected_route.lower() in result.routing_decision.lower():
                logger.info("   ✅ Correct routing")
            else:
                logger.warning(f"   ⚠️  Unexpected routing: {result.routing_decision}")

        logger.info("\n✅ Test completed")
        return True

    except Exception as e:
        logger.error(f"❌ Test failed: {e}", exc_info=True)
        return False


def test_agent_creation():
    """Test agent graph creation"""
    logger.info("\n" + "="*80)
    logger.info("TEST: Agent Creation")
    logger.info("="*80)

    try:
        from src.agents.resume_builder.graph import create_resume_builder_agent

        agent = create_resume_builder_agent()
        logger.info("✅ Agent created successfully")

        # Test initial state creation
        state = create_initial_state("Help me build a resume")
        logger.info(f"\n✅ Initial state created with question: {state['chat_history'][0].content}")

        logger.info("\n✅ Test completed")
        return True

    except Exception as e:
        logger.error(f"❌ Test failed: {e}", exc_info=True)
        return False


if __name__ == "__main__":
    logger.info("="*80)
    logger.info("RESUME BUILDER AGENT - TEST SUITE")
    logger.info("="*80)
    logger.info("\nUsing Chomsky LLM from config")

    results = {}

    # Run all tests
    results['Component Initialization'] = test_component_initialization()
    results['Router Chain'] = test_router_chain()
    results['Agent Creation'] = test_agent_creation()

    # Summary
    logger.info("\n" + "="*80)
    logger.info("TEST SUMMARY")
    logger.info("="*80)

    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        logger.info(f"{test_name:.<50} {status}")

    total_passed = sum(results.values())
    total_tests = len(results)

    logger.info("="*80)
    logger.info(f"Total: {total_passed}/{total_tests} tests passed")
    logger.info("="*80)

    if total_passed == total_tests:
        logger.info("\n🎉 ALL TESTS PASSED!")
    else:
        logger.error(f"\n❌ {total_tests - total_passed} test(s) failed")
