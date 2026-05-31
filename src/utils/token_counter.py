"""Token counting utilities using tiktoken."""

import tiktoken
from typing import List
from langchain_core.messages import BaseMessage


def count_tokens(text: str) -> int:
    """
    Count tokens in text using tiktoken.

    Args:
        text: Input text

    Returns:
        Token count
    """
    if not text:
        return 0

    encoding = tiktoken.get_encoding("cl100k_base")  # GPT-4 encoding
    return len(encoding.encode(text))


def count_message_tokens(messages: List[BaseMessage]) -> int:
    """
    Count total tokens in message list.

    Args:
        messages: List of LangChain message objects

    Returns:
        Total token count
    """
    total = 0
    for msg in messages:
        # Extract content from message
        content = msg.content if hasattr(msg, 'content') else str(msg)
        total += count_tokens(content)

        # Add overhead for role and formatting (~4 tokens per message)
        total += 4

    return total
