"""Document parser using LangChain's UnstructuredPDFLoader and Docx2txtLoader."""

from pathlib import Path
from typing import Dict, List

from langchain_community.document_loaders import UnstructuredPDFLoader, Docx2txtLoader

from src.utils.logging_util import get_logger

logger = get_logger(__name__)


class UnstructuredDocumentParser:
    """Parse PDF and DOCX files using LangChain Unstructured loaders."""

    SUPPORTED_FORMATS = {".pdf", ".docx", ".doc"}

    def parse(self, file_path: str) -> Dict[str, any]:
        """
        Parse document to plain text using Unstructured loaders.

        Args:
            file_path: Path to document file

        Returns:
            Dict with 'text' and 'metadata' keys:
            {
                'text': str,              # Extracted text
                'metadata': dict          # Document metadata
            }

        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file format is unsupported
            Exception: If parsing fails
        """
        path = Path(file_path)

        # Check file exists
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        ext = path.suffix.lower()
        file_size_kb = path.stat().st_size / 1024

        logger.info(f"Parsing {ext} file: {path.name} ({file_size_kb:.1f} KB) [Unstructured]")

        # Check format supported
        if ext not in self.SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported format: {ext}. "
                f"Supported: {', '.join(self.SUPPORTED_FORMATS)}"
            )

        # Parse based on extension
        try:
            if ext == ".pdf":
                result = self._parse_pdf(str(path))
            elif ext in [".docx", ".doc"]:
                result = self._parse_docx(str(path))

            char_count = len(result['text'])
            word_count = len(result['text'].split())

            logger.info(f"Extracted {char_count} chars, {word_count} words")

            return result

        except Exception as e:
            logger.error(f"Parse failed: {str(e)}")
            raise

    def _parse_pdf(self, file_path: str) -> Dict[str, any]:
        """
        Parse PDF using UnstructuredPDFLoader.

        Args:
            file_path: Path to PDF file

        Returns:
            Dict with 'text' and 'metadata' keys
        """
        logger.info("Loading PDF with UnstructuredPDFLoader...")

        # Load with Unstructured
        loader = UnstructuredPDFLoader(file_path)
        documents = loader.load()

        logger.info(f"Loaded {len(documents)} document chunks")

        # Combine all document chunks
        text = "\n\n".join([doc.page_content for doc in documents])

        # Extract metadata from first document
        metadata = documents[0].metadata if documents else {}

        return {
            'text': text.strip(),
            'metadata': metadata
        }

    def _parse_docx(self, file_path: str) -> Dict[str, any]:
        """
        Parse DOCX using Docx2txtLoader.

        Args:
            file_path: Path to DOCX file

        Returns:
            Dict with 'text' and 'metadata' keys
        """
        logger.info("Loading DOCX with Docx2txtLoader...")

        # Load with Docx2txt
        loader = Docx2txtLoader(file_path)
        documents = loader.load()

        logger.info(f"Loaded {len(documents)} document chunks")

        # Combine all document chunks
        text = "\n\n".join([doc.page_content for doc in documents])

        # Extract metadata
        metadata = documents[0].metadata if documents else {}

        return {
            'text': text.strip(),
            'metadata': metadata
        }
