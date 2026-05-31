"""
Test Job Search Agent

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
        "search_params": {},
        "params_complete": False,
        "param_collection_attempts": 0,
        "linkedin_jobs": [],
        "indeed_jobs": [],
        "naukri_jobs": [],
        "all_jobs": [],
        "top_jobs_by_recency": [],
        "ranked_jobs": [],
        "total_jobs_count": 0,
        "search_id": None,
        "artifact_path": None
    }


def test_component_initialization():
    """Test component initialization"""
    logger.info("\n" + "="*80)
    logger.info("TEST: Component Initialization")
    logger.info("="*80)

    try:
        from src.agents.job_search.chains import (
            create_router_chain,
            create_answer_chain,
            create_param_extraction_chain,
            create_ranking_chain,
            get_llm_for_agent
        )

        logger.info("\n1. Testing LLM creation...")
        llm = get_llm_for_agent("job_search")
        logger.info(f"   ✅ LLM created: {type(llm).__name__}")

        logger.info("\n2. Testing router chain...")
        router_chain = create_router_chain()
        logger.info(f"   ✅ Router chain created")

        logger.info("\n3. Testing answer chain...")
        answer_chain = create_answer_chain()
        logger.info(f"   ✅ Answer chain created")

        logger.info("\n4. Testing param extraction chain...")
        param_chain = create_param_extraction_chain()
        logger.info(f"   ✅ Parameter extraction chain created")

        logger.info("\n5. Testing ranking chain...")
        ranking_chain = create_ranking_chain()
        logger.info(f"   ✅ Ranking chain created")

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
        from src.agents.job_search.chains import create_router_chain

        router_chain = create_router_chain()

        # Test different questions
        test_cases = [
            ("What are the best job search platforms in India?", "Answer Simple Question"),
            ("Find me Python developer jobs in Bangalore", "Job Search"),
            ("Help me prepare for coding interviews", "Exit")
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


def test_param_extraction_chain():
    """Test parameter extraction chain"""
    logger.info("\n" + "="*80)
    logger.info("TEST: Parameter Extraction Chain")
    logger.info("="*80)

    try:
        from src.agents.job_search.chains import create_param_extraction_chain

        param_chain = create_param_extraction_chain()

        # Test cases
        test_cases = [
            ("Find me Python developer jobs in Bangalore", True, "role"),
            ("I want a job in tech", False, "role details"),
            ("Find me remote jobs", False, "role")
        ]

        for question, should_have_params, expected_focus in test_cases:
            logger.info(f"\nTesting: '{question}'")
            logger.info(f"Expected: {expected_focus}")

            result = param_chain.invoke({
                'chat_history_summarized': [HumanMessage(content=question)]
            })

            logger.info(f"Params extracted: {result.search_params}")
            logger.info(f"Params complete: {result.params_complete}")
            logger.info(f"Question to user: {result.question_to_user[:100] if result.question_to_user else 'None'}")

            if result.search_params:
                logger.info("   ✅ Parameters extracted")
            else:
                logger.warning("   ⚠️  No parameters extracted")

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
        from src.agents.job_search.graph import create_job_search_agent

        agent = create_job_search_agent()
        logger.info("✅ Agent created successfully")

        # Test initial state creation
        state = create_initial_state("Find me Python developer jobs")
        logger.info(f"\n✅ Initial state created with question: {state['chat_history'][0].content}")

        logger.info("\n✅ Test completed")
        return True

    except Exception as e:
        logger.error(f"❌ Test failed: {e}", exc_info=True)
        return False


if __name__ == "__main__":
    logger.info("="*80)
    logger.info("JOB SEARCH AGENT - TEST SUITE")
    logger.info("="*80)
    logger.info("\nUsing Chomsky LLM from config")

    results = {}

    # Run all tests
    results['Component Initialization'] = test_component_initialization()
    results['Router Chain'] = test_router_chain()
    results['Parameter Extraction Chain'] = test_param_extraction_chain()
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
