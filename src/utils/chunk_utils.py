"""Utilities for chunking messages and documents."""

from typing import List
from langchain_core.messages import BaseMessage

from .token_counter import count_tokens


def chunk_messages(messages: List[BaseMessage], chunk_size: int) -> List[List[BaseMessage]]:
    """
    Chunk messages into smaller groups based on token count.

    Does not split individual messages - respects message boundaries.

    Args:
        messages: List of LangChain message objects
        chunk_size: Target tokens per chunk

    Returns:
        List of message lists (chunks)
    """
    if not messages:
        return []

    chunks = []
    current_chunk = []
    current_tokens = 0

    for msg in messages:
        # Count tokens for this message
        content = msg.content if hasattr(msg, 'content') else str(msg)
        msg_tokens = count_tokens(content) + 4  # +4 for role overhead

        # If adding this message exceeds chunk_size, finalize current chunk
        if current_tokens + msg_tokens > chunk_size and current_chunk:
            chunks.append(current_chunk.copy())
            current_chunk = []
            current_tokens = 0

        # Add message to current chunk
        current_chunk.append(msg)
        current_tokens += msg_tokens

    # Add final chunk if not empty
    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def chunk_text(text: str, chunk_size: int) -> List[str]:
    """
    Chunk document text into smaller pieces.

    Tries to split on paragraph boundaries, then sentence boundaries if needed.

    Args:
        text: Document text
        chunk_size: Target tokens per chunk

    Returns:
        List of text chunks
    """
    if not text:
        return []

    # Split by paragraphs (double newline)
    paragraphs = text.split("\n\n")

    chunks = []
    current_chunk = []
    current_tokens = 0

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        para_tokens = count_tokens(para)

        # If paragraph alone exceeds chunk_size, split by sentences
        if para_tokens > chunk_size:
            sentences = para.split(". ")
            for sent in sentences:
                sent = sent.strip()
                if not sent:
                    continue

                sent_tokens = count_tokens(sent)

                if current_tokens + sent_tokens > chunk_size and current_chunk:
                    # Finalize chunk
                    chunk_text = " ".join(current_chunk)
                    chunks.append(chunk_text)
                    current_chunk = []
                    current_tokens = 0

                current_chunk.append(sent)
                current_tokens += sent_tokens

        else:
            # Paragraph fits, check if adding it exceeds limit
            if current_tokens + para_tokens > chunk_size and current_chunk:
                # Finalize chunk
                chunk_text = "\n\n".join(current_chunk)
                chunks.append(chunk_text)
                current_chunk = []
                current_tokens = 0

            current_chunk.append(para)
            current_tokens += para_tokens

    # Add final chunk if not empty
    if current_chunk:
        chunk_text = "\n\n".join(current_chunk)
        chunks.append(chunk_text)

    return chunks
