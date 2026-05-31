"""
Chomsky LLM - Complete Implementation

Single file containing everything needed for Chomsky:
- ChomskyProvider: REST API calls to Chomsky Gateway
- ChomskyChat: LangChain-compatible wrapper (drop-in replacement for ChatOpenAI)
- StructuredChomskyRunnable: Structured output with Pydantic schemas

Usage (identical to ChatOpenAI):
    from src.llm.chomsky import ChomskyChat
    from langchain_core.prompts import ChatPromptTemplate

    llm = ChomskyChat(model="azure-chat-completions-...", temperature=0)
    llm_with_structure = llm.with_structured_output(YourPydanticModel)

    prompt = ChatPromptTemplate.from_messages([...])
    chain = prompt | llm_with_structure
    result = chain.invoke({'question': [...], 'chat_history': [...]})
"""

import json
import logging
import requests
from typing import Any, Type, TypeVar, Union, List, Dict
from pydantic import BaseModel
from langchain_core.messages import BaseMessage, AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import Runnable

logger = logging.getLogger(__name__)

T = TypeVar('T', bound=BaseModel)


# ============================================================================
# PART 1: Chomsky Provider (REST API Implementation)
# ============================================================================

class ChomskyProvider:
    """Chomsky LLM provider using Gateway API."""

    IAF_TOKEN_URL = "https://dcputilityexecutorsvc.vip.qa.ebay.com/dcp/executor/v1/apis/utilities/62f4a6871cb7d52b85a91429/run"
    GATEWAY_URL = "https://chomskygw.vip.qa.ebay.com/api/v1/genai"
    ENDPOINT = "https://api.openai.com/v1/chat/completions"

    def __init__(self, model: str, temperature: float = 0.5, max_tokens: int = 2000):
        """Initialize Chomsky provider."""
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    def _is_reasoning_model(self) -> bool:
        """Check if model is a reasoning model (GPT-5, o-series)."""
        reasoning_indicators = ["gpt-5", "o1-", "o3-", "o4-"]
        return any(indicator in self.model.lower() for indicator in reasoning_indicators)

    def _get_iaf_token(self) -> str:
        """
        Fetch IAF token for authentication.

        Returns:
            IAF token string
        """
        headers = {"Content-type": "application/json"}
        body = {"appName": "chomskygw"}

        for attempt in range(3):
            try:
                response = requests.post(
                    self.IAF_TOKEN_URL,
                    headers=headers,
                    json=body,
                    verify=False,
                    timeout=30
                )

                if response.status_code in [200, 201]:
                    return response.json()["outputData"]["appToken"]

            except Exception as e:
                if attempt == 2:  # Last attempt
                    raise Exception(f"Failed to get IAF token: {e}")

        raise Exception("Failed to get IAF token after 3 attempts")

    def _convert_to_dicts(self, messages: List[BaseMessage]) -> List[Dict[str, str]]:
        """
        Convert LangChain messages to dict format for Chomsky API.

        Args:
            messages: LangChain message objects

        Returns:
            List of message dicts with 'role' and 'content'
        """
        result = []
        for msg in messages:
            if isinstance(msg, HumanMessage):
                result.append({"role": "user", "content": msg.content})
            elif isinstance(msg, AIMessage):
                result.append({"role": "assistant", "content": msg.content})
            elif isinstance(msg, SystemMessage):
                result.append({"role": "system", "content": msg.content})
        return result

    def _is_retryable_error(self, exception: Exception) -> bool:
        """
        Check if error is retryable.

        Args:
            exception: The exception

        Returns:
            True if should retry
        """
        error_str = str(exception).lower()

        # Check for retryable HTTP status codes
        retryable_codes = ["503", "502", "429", "500"]
        if any(code in error_str for code in retryable_codes):
            return True

        # Check for connection/timeout errors
        retryable_errors = ["timeout", "connection", "timed out"]
        if any(err in error_str for err in retryable_errors):
            return True

        return False

    def generate_response(self, messages: List[BaseMessage]) -> AIMessage:
        """
        Generate response from Chomsky.

        Args:
            messages: LangChain message objects

        Returns:
            AIMessage with response
        """
        # Convert messages to dict format
        messages_dicts = self._convert_to_dicts(messages)

        # Build request body
        body = {
            "messages": messages_dicts,
            "temperature": self.temperature
        }

        # Use max_completion_tokens for reasoning models, max_tokens for others
        if self._is_reasoning_model():
            body["max_completion_tokens"] = self.max_tokens
        else:
            body["max_tokens"] = self.max_tokens

        # Retry logic
        for attempt in range(3):
            try:
                # Get IAF token
                iaf_token = self._get_iaf_token()

                # Build headers
                headers = {
                    "Authorization": f"Bearer {iaf_token}",
                    "Content-type": "application/json",
                    "X-TARGET-PATH": self.ENDPOINT,
                    "X-EBAY-CHOMSKY-MODEL-NAME": self.model
                }

                # Call Gateway
                response = requests.post(
                    self.GATEWAY_URL,
                    headers=headers,
                    json=body,
                    verify=False,
                    timeout=60
                )

                if response.status_code in [200, 201]:
                    response_data = response.json()

                    # Extract content from response
                    content = response_data["choices"][0]["message"]["content"]

                    # Return as AIMessage
                    return AIMessage(content=content)
                else:
                    error_msg = f"Gateway returned status {response.status_code}: {response.text}"
                    raise Exception(error_msg)

            except Exception as e:
                if attempt == 2:  # Last attempt
                    raise
                if not self._is_retryable_error(e):
                    raise

        raise Exception("Failed after 3 attempts")


# ============================================================================
# PART 2: Structured Output Support (Pydantic Schemas)
# ============================================================================

class StructuredChomskyRunnable(Runnable):
    """
    Runnable that wraps Chomsky to return structured Pydantic output.
    This mimics LangChain's with_structured_output behavior.
    """

    def __init__(self, chomsky_provider: ChomskyProvider, schema: Type[BaseModel]):
        self.chomsky_provider = chomsky_provider
        self.schema = schema
        self._schema_json = schema.model_json_schema()
        self._schema_name = schema.__name__

    def invoke(
        self,
        input: Union[str, List[BaseMessage], Dict[str, Any]],
        config: Any = None
    ) -> BaseModel:
        """
        Invoke the model with structured output.

        Args:
            input: Can be string, list of messages, or dict
            config: Optional config (ignored for now)

        Returns:
            Instance of the Pydantic schema
        """
        # Convert input to messages
        messages = self._prepare_messages(input)

        # Add JSON schema instruction to the messages
        messages = self._add_structure_instruction(messages)

        # Call Chomsky
        try:
            response = self.chomsky_provider.generate_response(messages)

            # Parse the JSON response
            parsed_data = self._parse_json_response(response.content)

            # Validate and return as Pydantic model
            return self.schema(**parsed_data)

        except Exception as e:
            logger.error(f"Error in structured output: {e}")
            raise

    def _prepare_messages(self, input: Union[str, List[BaseMessage], Dict[str, Any]]) -> List[BaseMessage]:
        """Convert various input formats to list of messages"""
        if isinstance(input, str):
            return [HumanMessage(content=input)]
        elif isinstance(input, list):
            return input
        elif isinstance(input, dict):
            # Handle dict with 'messages' key or convert to single message
            if 'messages' in input:
                return input['messages']
            else:
                # Convert dict to string representation
                return [HumanMessage(content=str(input))]
        else:
            return [HumanMessage(content=str(input))]

    def _add_structure_instruction(self, messages: List[BaseMessage]) -> List[BaseMessage]:
        """Add JSON schema instruction to enforce structured output"""

        # Create instruction message
        instruction = f"""IMPORTANT: You must respond with ONLY a valid JSON object that matches this exact schema:

Schema name: {self._schema_name}
Schema: {json.dumps(self._schema_json, indent=2)}

Rules:
1. Return ONLY the JSON object, no markdown, no code blocks, no extra text
2. Ensure all required fields are present
3. Match the exact field names and types from the schema
4. Do not add fields that are not in the schema

JSON response:"""

        # Insert instruction before the last user message
        # Find the last HumanMessage
        new_messages = []
        found_last_human = False

        for i in range(len(messages) - 1, -1, -1):
            if isinstance(messages[i], HumanMessage) and not found_last_human:
                # Insert instruction before this message
                new_messages = messages[:i] + [SystemMessage(content=instruction)] + messages[i:]
                found_last_human = True
                break

        if not found_last_human:
            # No HumanMessage found, append instruction at the end
            new_messages = messages + [SystemMessage(content=instruction)]

        return new_messages

    def _parse_json_response(self, content: str) -> Dict[str, Any]:
        """Parse JSON from response, handling markdown code blocks"""
        content = content.strip()

        # Remove markdown code blocks if present
        if content.startswith("```"):
            lines = content.split("\n")
            # Remove first line (```json or ```)
            lines = lines[1:]
            # Remove last line (```)
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            content = "\n".join(lines).strip()

        # Remove 'json' prefix if present
        if content.startswith("json"):
            content = content[4:].strip()

        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON: {content}")
            raise ValueError(f"Invalid JSON response: {e}")


# ============================================================================
# PART 3: LangChain-Compatible Wrapper (Drop-in Replacement for ChatOpenAI)
# ============================================================================

class ChomskyChat:
    """
    LangChain-compatible Chomsky Chat Model.

    Drop-in replacement for ChatOpenAI. To swap between OpenAI and Chomsky,
    change ONLY the LLM class:

    OpenAI:
        from langchain_openai import ChatOpenAI
        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0).with_structured_output(Schema)

    Chomsky (same code, different import):
        from src.llm.chomsky import ChomskyChat
        llm = ChomskyChat(model="azure-chat-completions-...", temperature=0).with_structured_output(Schema)

    Everything else (ChatPromptTemplate, chains, invoke) stays identical.

    Example:
        llm = ChomskyChat(model="azure-chat-completions-gpt-5-2-2025-12-11-sandbox", temperature=0)

        # Direct invoke
        response = llm.invoke([HumanMessage(content="Hello")])

        # With structured output
        class Person(BaseModel):
            name: str
            age: int

        llm_with_structure = llm.with_structured_output(Person)
        person = llm_with_structure.invoke("Extract: John is 30 years old")
    """

    def __init__(
        self,
        model: str = "gpt-4o-mini",
        temperature: float = 0.7,
        max_tokens: int = 2000,
        **kwargs
    ):
        """
        Initialize Chomsky chat model.

        Args:
            model: Model name (e.g., "gpt-4o-mini", "azure-chat-completions-gpt-5-2-2025-12-11-sandbox")
            temperature: Sampling temperature (0-1)
            max_tokens: Maximum tokens to generate
            **kwargs: Additional arguments (for API compatibility, mostly ignored)
        """
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

        # Create underlying Chomsky provider
        self._provider = ChomskyProvider(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens
        )

    def invoke(
        self,
        input: Union[str, List[BaseMessage], Dict[str, Any]],
        config: Any = None
    ) -> AIMessage:
        """
        Invoke the model directly (standard LLM call).

        Args:
            input: Can be string, list of messages, or dict
            config: Optional config (ignored for now)

        Returns:
            AIMessage with the response
        """
        # Convert input to messages
        if isinstance(input, str):
            messages = [HumanMessage(content=input)]
        elif isinstance(input, list):
            messages = input
        elif isinstance(input, dict):
            if 'messages' in input:
                messages = input['messages']
            else:
                messages = [HumanMessage(content=str(input))]
        else:
            messages = [HumanMessage(content=str(input))]

        # Call Chomsky
        return self._provider.generate_response(messages)

    def with_structured_output(self, schema: Type[T]) -> StructuredChomskyRunnable:
        """
        Return a runnable that outputs structured data matching the schema.

        This mimics LangChain's with_structured_output API.

        Args:
            schema: Pydantic BaseModel class defining the output structure

        Returns:
            Runnable that returns instances of the schema

        Example:
            class Person(BaseModel):
                name: str
                age: int

            structured_llm = llm.with_structured_output(Person)
            person = structured_llm.invoke("John is 30 years old")
            print(person.name, person.age)
        """
        return StructuredChomskyRunnable(self._provider, schema)

    def __or__(self, other):
        """Support pipe operator for LangChain chains"""
        from langchain_core.runnables import RunnableSequence
        return RunnableSequence(first=self, last=other)
