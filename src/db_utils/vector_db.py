"""ChromaDB vector database utilities for unified message/document storage."""

import pickle
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

import chromadb
from chromadb.config import Settings
from langchain_core.messages import BaseMessage

from src.utils.chunk_utils import chunk_messages, chunk_text


class VectorDB:
    """ChromaDB manager for unified conversation and document storage."""

    def __init__(self, persist_directory: Optional[str] = None):
        """
        Initialize ChromaDB with unified collection.

        Args:
            persist_directory: Directory to persist ChromaDB data. If None, loads from config.
        """
        if persist_directory is None:
            from src.utils.config_loader import get_config
            config = get_config()
            persist_directory = config.config["database"]["vector_db"]["persist_directory"]
            self.msg_chunk_size = config.config["conversation"]["chunk_size_tokens"]
            self.doc_chunk_size = config.config["chunking"]["document_chunk_size"]
        else:
            # Default values if config not available
            self.msg_chunk_size = 500
            self.doc_chunk_size = 800

        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)

        # Initialize ChromaDB client
        self.client = chromadb.PersistentClient(
            path=str(self.persist_directory),
            settings=Settings(
                anonymized_telemetry=False
            )
        )

        # Get or create unified collection
        self.collection = self.client.get_or_create_collection(
            name="job_search_agent_data",
            metadata={"description": "Unified storage for messages and documents"}
        )

    # ========== MESSAGE STORAGE ==========

    def store_message_chunks(
        self,
        user_id: str,
        session_id: str,
        messages: List[BaseMessage],
        agent_name: str,
        summary_heading: str
    ) -> str:
        """
        Store conversation message chunks.

        Args:
            user_id: User ID
            session_id: Session ID
            messages: List of LangChain message objects
            agent_name: Agent name
            summary_heading: Brief description/summary

        Returns:
            summary_id (UUID for this storage operation)
        """
        if not messages:
            return ""

        # Generate summary_id for this batch
        summary_id = str(uuid.uuid4())

        # Chunk messages
        chunks = chunk_messages(messages, self.msg_chunk_size)

        documents = []
        metadatas = []
        ids = []

        chunk_total = len(chunks)
        created_at = datetime.utcnow().isoformat()

        for chunk_number, chunk in enumerate(chunks):
            # Pickle the message list
            pickled_content = pickle.dumps(chunk)

            # Create metadata
            metadata = {
                "user_id": user_id,
                "session_id": session_id,
                "summary_id": summary_id,
                "source_type": "message",
                "chunk_number": chunk_number,
                "chunk_total": chunk_total,
                "created_at": created_at,
                "token_count": sum(len(m.content) for m in chunk) // 4,  # Rough estimate
                "agent_name": agent_name,
                "summary_heading": summary_heading,
                "doc_path": "",  # Empty for messages
                "doc_type": ""   # Empty for messages
            }

            # Create unique ID
            chunk_id = f"{user_id}_{session_id}_{summary_id}_chunk{chunk_number}"

            # Convert pickled bytes to string for ChromaDB
            documents.append(pickled_content.decode('latin1'))
            metadatas.append(metadata)
            ids.append(chunk_id)

        # Add to collection
        self.collection.add(
            documents=documents,
            metadatas=metadatas,
            ids=ids
        )

        return summary_id

    # ========== DOCUMENT STORAGE ==========

    def store_document_chunks(
        self,
        user_id: str,
        session_id: str,
        doc_path: str,
        doc_type: str,
        agent_name: str,
        summary_heading: str,
        content: str
    ) -> str:
        """
        Store document chunks.

        Args:
            user_id: User ID
            session_id: Session ID
            doc_path: Path to document file
            doc_type: "user_shared" or "llm_generated"
            agent_name: Agent name
            summary_heading: Brief description/summary
            content: Document content (plain text)

        Returns:
            summary_id (UUID for this storage operation)
        """
        if not content:
            return ""

        # Generate summary_id for this batch
        summary_id = str(uuid.uuid4())

        # Chunk document text
        chunks = chunk_text(content, self.doc_chunk_size)

        documents = []
        metadatas = []
        ids = []

        chunk_total = len(chunks)
        created_at = datetime.utcnow().isoformat()

        for chunk_number, text_chunk in enumerate(chunks):
            # Create metadata
            metadata = {
                "user_id": user_id,
                "session_id": session_id,
                "summary_id": summary_id,
                "source_type": "document",
                "chunk_number": chunk_number,
                "chunk_total": chunk_total,
                "created_at": created_at,
                "token_count": len(text_chunk) // 4,  # Rough estimate
                "agent_name": agent_name,
                "summary_heading": summary_heading,
                "doc_path": doc_path,
                "doc_type": doc_type
            }

            # Create unique ID
            chunk_id = f"{user_id}_{session_id}_{summary_id}_chunk{chunk_number}"

            # Store plain text
            documents.append(text_chunk)
            metadatas.append(metadata)
            ids.append(chunk_id)

        # Add to collection
        self.collection.add(
            documents=documents,
            metadatas=metadatas,
            ids=ids
        )

        return summary_id

    # ========== RETRIEVAL ==========

    def retrieve(
        self,
        query: str,
        metadata_filters: Optional[Dict[str, Any]] = None,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Retrieve chunks by semantic similarity with optional metadata filtering.

        ChromaDB applies metadata filters BEFORE embedding search for efficiency.

        Args:
            query: Search query
            metadata_filters: Optional metadata filters (e.g., {"source_type": "message", "user_id": "xyz"})
            top_k: Number of results to return

        Returns:
            List of dicts with "content", "metadata", and "distance" keys.
            For messages: content is pickled bytes (caller should unpickle).
            For documents: content is plain text.
        """
        # Build query params
        query_params = {
            "query_texts": [query],
            "n_results": top_k
        }

        # Add metadata filters if provided
        if metadata_filters:
            # ChromaDB 0.4.24 requires $and for multiple conditions
            if len(metadata_filters) > 1:
                query_params["where"] = {
                    "$and": [{k: v} for k, v in metadata_filters.items()]
                }
            else:
                query_params["where"] = metadata_filters

        # Search
        results = self.collection.query(**query_params)

        # Parse results
        matches = []
        if results["documents"] and results["documents"][0]:
            for i, doc in enumerate(results["documents"][0]):
                metadata = results["metadatas"][0][i]

                # Check if this is a message (pickled) or document (plain text)
                if metadata.get("source_type") == "message":
                    # Convert string back to bytes and unpickle
                    content = pickle.loads(doc.encode('latin1'))
                else:
                    # Plain text
                    content = doc

                matches.append({
                    "content": content,
                    "metadata": metadata,
                    "distance": results["distances"][0][i] if "distances" in results else None
                })

        return matches

    # ========== UTILITY ==========

    def delete_user_data(self, user_id: str):
        """
        Delete all data for a user.

        Args:
            user_id: User ID
        """
        self.collection.delete(where={"user_id": user_id})

    def delete_session_data(self, session_id: str):
        """
        Delete all data for a session.

        Args:
            session_id: Session ID
        """
        self.collection.delete(where={"session_id": session_id})
