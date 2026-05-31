"""
Test Demonstrating Exact Swap Pattern: OpenAI <-> Chomsky

Shows that you can swap between ChatOpenAI and ChomskyChat by changing
ONLY the LLM class line. Everything else stays identical.
"""

import logging
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import AIMessage

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


# ============================================================================
# OpenAI Version (Original)
# ============================================================================

class AgentReframeOpenAI:
    """Original version using ChatOpenAI"""

    class CustomOutputClass(BaseModel):
        """Single clarified question candidate"""
        clarified_query: str = Field(description="Rewritten clear question for the coding assistant")
        confidence: str = Field(description="'High', 'Medium', or 'Low' confidence in the clarification")
        rationale: str = Field(description="Brief reason why this clarification makes sense")

    def __init__(self):
        self.prompt = ChatPromptTemplate.from_messages(
            [
                (
                    'system',
                    """You are an AI Clarifier Agent for a coding assistant.

Your tasks:
1. Reframe the user's ambiguous query into **one clear, actionable question**.
2. Output must strictly follow the required JSON schema.

Inputs:
- Ambiguous user question: {question}
- Previous chat history: {chat_history}

Guidelines:
- **Do NOT** invent new goals. Stick strictly to the user's intent.
- Ensure the clarified query is concrete and actionable.
- Confidence must be explicit ('High', 'Medium', or 'Low').
- Include exactly these fields: clarified_query, confidence, rationale.
"""
                ),
                ("placeholder", "{question}"),
                ("placeholder", "{chat_history}"),
            ],
        )

        # NOTE: Uncomment if you have OpenAI API key
        # from langchain_openai import ChatOpenAI
        # self.llm = ChatOpenAI(
        #     temperature=0,
        #     model="gpt-4o-mini"
        # ).with_structured_output(AgentReframeOpenAI.CustomOutputClass)

    def get_llm(self):
        return self.prompt | self.llm


# ============================================================================
# Chomsky Version (ONLY LLM LINE CHANGED)
# ============================================================================

class AgentReframeChomsky:
    """Chomsky version - ONLY the LLM initialization changes"""

    class CustomOutputClass(BaseModel):
        """Single clarified question candidate"""
        clarified_query: str = Field(description="Rewritten clear question for the coding assistant")
        confidence: str = Field(description="'High', 'Medium', or 'Low' confidence in the clarification")
        rationale: str = Field(description="Brief reason why this clarification makes sense")

    def __init__(self):
        # IDENTICAL to OpenAI version
        self.prompt = ChatPromptTemplate.from_messages(
            [
                (
                    'system',
                    """You are an AI Clarifier Agent for a coding assistant.

Your tasks:
1. Reframe the user's ambiguous query into **one clear, actionable question**.
2. Output must strictly follow the required JSON schema.

Inputs:
- Ambiguous user question: {question}
- Previous chat history: {chat_history}

Guidelines:
- **Do NOT** invent new goals. Stick strictly to the user's intent.
- Ensure the clarified query is concrete and actionable.
- Confidence must be explicit ('High', 'Medium', or 'Low').
- Include exactly these fields: clarified_query, confidence, rationale.
"""
                ),
                ("placeholder", "{question}"),
                ("placeholder", "{chat_history}"),
            ],
        )

        # ⭐ ONLY THIS LINE CHANGED: ChatOpenAI -> ChomskyChat ⭐
        from src.llm.chomsky_langchain_wrapper import ChomskyChat
        self.llm = ChomskyChat(
            temperature=0,
            model="azure-chat-completions-gpt-5-2-2025-12-11-sandbox"
        ).with_structured_output(AgentReframeChomsky.CustomOutputClass)

    def get_llm(self):
        # IDENTICAL to OpenAI version
        return self.prompt | self.llm


# ============================================================================
# Test Functions
# ============================================================================

def test_chomsky_swap_pattern():
    """Test that Chomsky version works with exact same usage pattern"""

    logger.info("="*70)
    logger.info("Testing Swap Pattern: ChatOpenAI -> ChomskyChat")
    logger.info("="*70)

    try:
        # Create agent (same as user's code)
        agent = AgentReframeChomsky()
        agent_reframe_chain = agent.get_llm()

        logger.info("\n✅ Chain created successfully!")
        logger.info("Pattern: ChatPromptTemplate | llm.with_structured_output(Schema)")

        # Test state (same as user's code)
        state = {
            'questions': ['Can you help me with that thing?'],
            'chat_history': ["User: I'm working on a Python project", "Assistant: What would you like help with?"],
            'result_reframe': {},
            'answers': []
        }

        logger.info("\n" + "="*70)
        logger.info("Invoking chain (same as user's code)...")
        logger.info("="*70)
        logger.info(f"Question: {state['questions'][-1]}")
        logger.info(f"Chat history: {state['chat_history'][:1]}...")

        # Invoke (EXACT same as user's code)
        result_obj = agent_reframe_chain.invoke({
            'question': [state['questions'][-1]],
            'chat_history': state['chat_history']
        })

        # Access result (EXACT same as user's code)
        result = result_obj.dict() if hasattr(result_obj, 'dict') else result_obj

        logger.info("\n" + "="*70)
        logger.info("Result:")
        logger.info("="*70)
        logger.info(f"Type: {type(result_obj)}")
        logger.info(f"Result dict: {result}")
        logger.info("")
        logger.info(f"Clarified Query: {result['clarified_query']}")
        logger.info(f"Confidence: {result['confidence']}")
        logger.info(f"Rationale: {result['rationale']}")

        # Update state (EXACT same as user's code)
        state['result_reframe'].update(result)
        state['answers'].append(AIMessage(content=result['clarified_query']))
        state['chat_history'].append(AIMessage(content=result['clarified_query']))

        logger.info("\n" + "="*70)
        logger.info("State Updates:")
        logger.info("="*70)
        logger.info(f"result_reframe: {state['result_reframe']}")
        logger.info(f"answers appended: {len(state['answers'])} message(s)")
        logger.info(f"chat_history appended: {len(state['chat_history'])} message(s)")

        # Verify
        assert 'clarified_query' in result, "Missing clarified_query field!"
        assert 'confidence' in result, "Missing confidence field!"
        assert 'rationale' in result, "Missing rationale field!"

        logger.info("\n" + "="*70)
        logger.info("✅ SUCCESS! Swap pattern works perfectly!")
        logger.info("="*70)
        logger.info("ONLY this line changed:")
        logger.info("  ChatOpenAI(...)  →  ChomskyChat(...)")
        logger.info("")
        logger.info("Everything else IDENTICAL:")
        logger.info("  ✓ ChatPromptTemplate.from_messages([...])")
        logger.info("  ✓ self.prompt | self.llm")
        logger.info("  ✓ chain.invoke({'question': [...], 'chat_history': [...]})")
        logger.info("  ✓ result.dict() if hasattr(result, 'dict') else result")
        logger.info("  ✓ state['result_reframe'].update(result)")
        logger.info("="*70)

        return True

    except Exception as e:
        logger.error(f"❌ Test failed: {e}", exc_info=True)
        return False


def show_code_comparison():
    """Show side-by-side comparison of what changes"""

    logger.info("\n\n" + "="*70)
    logger.info("CODE COMPARISON: What Changes Between OpenAI and Chomsky")
    logger.info("="*70)

    logger.info("\n📄 IDENTICAL CODE (95% of your code):")
    logger.info("-" * 70)
    logger.info("""
    self.prompt = ChatPromptTemplate.from_messages([...])    # SAME

    def get_llm(self):
        return self.prompt | self.llm                         # SAME

    # Usage
    agent_reframe_chain = AgentReframe().get_llm()            # SAME
    result_obj = agent_reframe_chain.invoke({...})            # SAME
    result = result_obj.dict() if hasattr(...) else ...       # SAME
    state['result_reframe'].update(result)                    # SAME
    state['answers'].append(AIMessage(content=...))           # SAME
    """)

    logger.info("\n⚡ ONLY THIS LINE CHANGES:")
    logger.info("-" * 70)
    logger.info("OpenAI:")
    logger.info("    from langchain_openai import ChatOpenAI")
    logger.info("    self.llm = ChatOpenAI(model=\"gpt-4o-mini\", temperature=0)")
    logger.info("               .with_structured_output(Schema)")
    logger.info("")
    logger.info("Chomsky:")
    logger.info("    from src.llm.chomsky_langchain_wrapper import ChomskyChat")
    logger.info("    self.llm = ChomskyChat(model=\"azure-chat-completions-...\", temperature=0)")
    logger.info("               .with_structured_output(Schema)")

    logger.info("\n" + "="*70)
    logger.info("That's it! Change 1 import, 1 class name. Everything else identical.")
    logger.info("="*70)


if __name__ == "__main__":
    logger.info("Starting AgentReframe Swap Pattern Test\n")

    # Show comparison
    show_code_comparison()

    # Run test
    result = test_chomsky_swap_pattern()

    logger.info("\n\n" + "="*70)
    logger.info("FINAL RESULT")
    logger.info("="*70)
    if result:
        logger.info("✅ PASS - Chomsky works as drop-in replacement for ChatOpenAI!")
        logger.info("You can now swap between providers by changing 1 line!")
    else:
        logger.error("❌ FAIL - Check errors above")
    logger.info("="*70)
