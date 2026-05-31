"""
Resume Builder Agent Nodes

Clean, compact node implementations.
"""

import logging
import sys
from datetime import datetime
from langchain_core.messages import HumanMessage, AIMessage

from src.agents.resume_builder.state import ResumeBuilderState
from src.agents.resume_builder.chains import (
    create_router_chain,
    create_answer_chain,
    create_build_resume_chain,
    get_llm_for_agent
)
from src.utils.token_counter import count_message_tokens

logger = logging.getLogger(__name__)


def get_user_input(prompt: str = "\nYour response: ") -> str:
    """
    Get user input with proper stdin flushing to prevent multi-line paste issues.

    Args:
        prompt: Input prompt to display

    Returns:
        User input string (stripped)
    """
    # Flush stdin to clear any buffered input from previous pastes
    if sys.stdin.isatty():
        # Only flush if stdin is a terminal (not a pipe or file)
        import termios
        termios.tcflush(sys.stdin, termios.TCIFLUSH)

    user_input = input(prompt).strip()

    return user_input

# Global chains (initialized once)
router_chain = None
answer_chain = None
build_resume_chain = None


def initialize_chains():
    """Initialize all chains once before graph creation"""
    global router_chain, answer_chain, build_resume_chain

    logger.info("Initializing Resume Builder chains...")

    router_chain = create_router_chain()
    answer_chain = create_answer_chain()
    build_resume_chain = create_build_resume_chain()

    logger.info("All chains initialized successfully")


def node_router(state: ResumeBuilderState) -> ResumeBuilderState:
    """
    Route user question to appropriate handler.

    Input: state['chat_history_summarized']
    Output: Updates state['routing_decision'] and returns state
    """
    logger.info("Router: Classifying user question")

    result_obj = router_chain.invoke({'chat_history_summarized': state['chat_history_summarized']})
    routing = result_obj.routing_decision

    logger.info(f"Routing decision: {routing}")

    if routing == 'Non-Resume Question':
        state['routing_decision'] = "node_exit"
    elif routing == 'Answer Simple Question':
        state['routing_decision'] = "node_answer_simple"
    elif routing == 'Build Resume':
        state['routing_decision'] = "node_build_resume"
    else:
        state['routing_decision'] = "node_answer_simple"  # Default fallback

    return state


def node_answer_simple_question(state: ResumeBuilderState) -> ResumeBuilderState:
    """
    Answer resume writing questions.

    Input: state['chat_history_summarized']
    Output: Appends answer to both histories, gets user input
    """
    logger.info("Answering simple resume question")

    # Get answer from chain
    result_obj = answer_chain.invoke({'chat_history_summarized': state['chat_history_summarized']})
    answer = result_obj.answer

    # Update both histories
    state['chat_history_summarized'].append(AIMessage(content=answer))
    state['chat_history'].append(AIMessage(content=answer))

    print("\n" + "="*70)
    print("Answer:", answer)
    print("="*70)

    # Get user input
    user_inp = get_user_input("\nYour next question (or 'exit' to quit): ")
    state['chat_history_summarized'].append(HumanMessage(content=user_inp))
    state['chat_history'].append(HumanMessage(content=user_inp))

    return state


def node_extract_resume(state: ResumeBuilderState) -> ResumeBuilderState:
    """
    Extract and parse resume file if user provided a file path.

    Runs BEFORE node_build_resume to ensure resume content is available
    when LLM is invoked.

    Steps:
    1. Check recent user messages for file paths
    2. If path found and DIFFERENT from current: validate, parse, inject content
    3. Set state variables for downstream nodes

    Input: state['chat_history_summarized']
    Output: Updates state with resume_file_path and current_resume_details
    """
    logger.info("Checking for resume file path in user messages")

    # Look for file path in recent messages (last 5 user messages)
    import re
    from pathlib import Path

    file_path_pattern = r'[~/][\w\s\-./()]+\.(?:pdf|docx|doc|txt)'

    # Check last few messages for file paths
    for msg in reversed(state['chat_history_summarized'][-5:]):
        if isinstance(msg, HumanMessage):
            # Search for file paths in message
            matches = re.findall(file_path_pattern, msg.content)

            for match in matches:
                file_path_str = match.strip()
                logger.info(f"Found potential file path: {file_path_str}")

                try:
                    # Expand ~ and resolve path
                    file_path = Path(file_path_str).expanduser().resolve()

                    if file_path.exists() and file_path.is_file():
                        logger.info(f"Valid file found: {file_path}")

                        # Check if this is the SAME resume already loaded
                        current_resume_path = state.get('resume_file_path')
                        if current_resume_path and str(file_path) == current_resume_path:
                            logger.info("Same resume already loaded, skipping re-parsing")
                            return state

                        # Different resume or first time - parse it
                        logger.info(f"Parsing new resume: {file_path.name}")
                        from src.parsers.document_parser import DocumentParser
                        parser = DocumentParser()
                        parsed = parser.parse(str(file_path))
                        resume_content = parsed.get('text', '')

                        if resume_content:
                            # Inject resume content as HumanMessage
                            resume_msg = HumanMessage(
                                content=f"[System: Resume file uploaded and parsed]\n\nResume Content:\n{resume_content}"
                            )
                            state['chat_history_summarized'].append(resume_msg)

                            # Set state variables
                            state['resume_file_path'] = str(file_path)
                            state['current_resume_details'] = resume_content

                            # Acknowledge to user
                            ack_msg = AIMessage(content=f"✓ Resume uploaded and parsed successfully: {file_path.name}")
                            state['chat_history_summarized'].append(ack_msg)
                            state['chat_history'].append(ack_msg)

                            print(f"\n✓ Resume parsed: {file_path.name}")
                            logger.info(f"Resume parsed and injected: {file_path.name}")

                            return state
                        else:
                            logger.warning("Resume parsed but content is empty")

                    else:
                        logger.warning(f"File not found or invalid: {file_path_str}")

                except Exception as e:
                    logger.error(f"Error processing file path '{file_path_str}': {e}")
                    continue

    # No file path found
    logger.info("No resume file path found in messages")
    return state


def node_build_resume(state: ResumeBuilderState) -> ResumeBuilderState:
    """
    Build resume - THE SMART NODE.

    Steps:
    1. Check for uploaded resume and parse if exists
    2. Prepare context for LLM (conversation + resume + required fields)
    3. Call build_resume_chain (LLM does smart collection)
    4. If question_to_user: ask user and loop back
    5. If no question: generate PDF and return

    Input: state['chat_history_summarized'], state['resume_file_path']
    Output: Updates state with PDF path or asks for more details
    """
    logger.info("Building resume - smart collection mode")

    # Step 1: Use cached resume content (already parsed in node_extract_resume)
    current_resume_details = state.get('current_resume_details')

    # Fallback: Parse if content missing but path exists (safety)
    if not current_resume_details and state.get('resume_file_path'):
        logger.info(f"Resume content missing, parsing from file: {state['resume_file_path']}")
        try:
            from src.parsers.document_parser import DocumentParser
            parser = DocumentParser()
            parsed = parser.parse(state['resume_file_path'])
            current_resume_details = parsed.get('text', '')
            state['current_resume_details'] = current_resume_details
            logger.info("Resume parsed successfully")
        except Exception as e:
            logger.error(f"Resume parsing failed: {e}")
            current_resume_details = None
    elif current_resume_details:
        logger.info("Using cached resume content (already parsed)")

    # Step 2: Get required/optional fields from config
    from src.parsers.resume_creator import ResumeCreator
    creator = ResumeCreator("format1")
    required_fields = creator.required_fields
    optional_fields = ["projects", "certifications"]  # These are optional for format1

    # Step 3: Prepare context for LLM
    import yaml
    from pathlib import Path
    prompts_path = Path(__file__).parent.parent.parent.parent / "config" / "prompts.yaml"
    with open(prompts_path) as f:
        prompts = yaml.safe_load(f)

    build_prompt_template = prompts["resume_builder"]["build_resume_prompt"]

    # Create ChatPromptTemplate with ALL variables (no .format() needed)
    from langchain_core.prompts import ChatPromptTemplate
    temp_prompt = ChatPromptTemplate.from_messages([
        ("system", build_prompt_template),
        ("placeholder", "{chat_history_summarized}")
    ])

    # Get LLM with structured output
    from src.agents.resume_builder.chains import BuildResumeOutput
    llm = get_llm_for_agent("resume_builder")
    structured_llm = llm.with_structured_output(BuildResumeOutput)
    temp_chain = temp_prompt | structured_llm

    # Step 4: Invoke the smart chain with ALL variables
    result_obj = temp_chain.invoke({
        'chat_history_summarized': state['chat_history_summarized'],
        'required_fields': ", ".join(required_fields),
        'optional_fields': ", ".join(optional_fields),
        'current_resume_details': current_resume_details or "No resume uploaded",
        'collected_details': str(state.get('collected_details', {})),
        'follow_up_asked': state.get('follow_up_asked', False)
    })

    question_to_user = result_obj.question_to_user
    resume_details = result_obj.resume_details

    # Update collected details
    state['collected_details'].update(resume_details)

    # Mark follow-up as asked when we ask a question for uploaded resume
    if question_to_user.strip() and state.get('resume_file_path'):
        state['follow_up_asked'] = True
        logger.info("Follow-up question asked, marking flag")

    # Step 5: Handle output
    if question_to_user.strip():
        # LLM needs more info - ask user
        logger.info("LLM is asking user for more details")

        state['chat_history_summarized'].append(AIMessage(content=question_to_user))
        state['chat_history'].append(AIMessage(content=question_to_user))

        print("\n" + "="*70)
        print("Question:", question_to_user)
        print("="*70)

        # Get user response
        user_inp = get_user_input("\nYour response: ")
        state['chat_history_summarized'].append(HumanMessage(content=user_inp))
        state['chat_history'].append(HumanMessage(content=user_inp))

        # Loop back to build_resume (router will route back here)
        return state

    else:
        # All details collected! Generate PDF
        logger.info("All details collected - generating PDF")

        # Generate timestamp for unique filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"data/artifacts/{state['user_id']}/resumes/resume_{timestamp}.pdf"

        # Generate PDF
        result = creator.generate_resume(resume_details, output_path)

        if result['success']:
            state['pdf_path'] = result['pdf_path']
            success_msg = f"✅ Resume generated successfully!\n\n📄 Your resume is ready at:\n{result['pdf_path']}\n\nYou can open this PDF file to view your resume."
            logger.info(f"PDF generated: {result['pdf_path']}")
        else:
            success_msg = f"❌ Failed to generate resume:\n{result['error']}"
            logger.error(f"PDF generation failed: {result['error']}")

        state['chat_history_summarized'].append(AIMessage(content=success_msg))
        state['chat_history'].append(AIMessage(content=success_msg))

        print("\n" + "="*70)
        print(success_msg)
        print("="*70)

        # Get user input
        user_inp = get_user_input("\nAnything else? (or 'exit'): ")
        state['chat_history_summarized'].append(HumanMessage(content=user_inp))
        state['chat_history'].append(HumanMessage(content=user_inp))

        return state


def node_check_tokens(state: ResumeBuilderState) -> ResumeBuilderState:
    """
    Check token count and route to summarization if needed.

    Input: state['chat_history']
    Output: Updates state['routing_decision'] and returns state
    """
    token_count = count_message_tokens(state['chat_history'])

    from src.utils.config_loader import get_config
    config = get_config()
    threshold = config.get_agent_config("resume_builder").get("summary_threshold", 5000)

    logger.info(f"Token count: {token_count}/{threshold}")

    if token_count > threshold:
        logger.info("Token threshold exceeded, routing to summarization")
        state['routing_decision'] = "node_handoff_summarizer"
    else:
        state['routing_decision'] = "node_router"

    return state


def node_handoff_summarizer(state: ResumeBuilderState) -> ResumeBuilderState:
    """
    Handoff to Summarization Agent.

    Input: state['chat_history'], state['chat_history_summarized']
    Output: Calls Summarization Agent, receives summary
    """
    logger.info("Handing off to Summarization Agent")

    from src.agents.summarization.graph import create_summarization_agent

    # Create summarization agent
    summarizer = create_summarization_agent()

    # Prepare input
    summarization_input = {
        "chat_history": state['chat_history'],
        "chat_history_summarized": state['chat_history_summarized'],
        "user_id": state['user_id'],
        "session_id": state['session_id'],
        "agent_name": "resume_builder",
        "save_to_db": True,
        "summary_message": AIMessage(content=""),
        "summary_heading": ""
    }

    # Call summarization agent (handoff)
    result = summarizer.invoke(summarization_input)

    # Receive summary
    summary_message = result.get('summary_message')

    # Update state
    state['chat_history_summarized'] = [summary_message]
    state['chat_history'] = []  # Clear chat_history after summarization

    logger.info("Received summary from Summarization Agent")
    print("\n" + "="*70)
    print("Conversation summarized (tokens exceeded threshold)")
    print("="*70)

    return state


def node_exit(state: ResumeBuilderState) -> ResumeBuilderState:
    """
    Exit to orchestrator.

    Input: state
    Output: Prints exit message, returns state
    """
    print("\n" + "="*70)
    print("Returning to orchestrator...")
    print("="*70)

    state['agent_status'] = 'completed'
    state['next_action'] = 'return_to_orchestrator'

    return state
