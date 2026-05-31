"""Document parser for PDF and DOCX files."""

import pdfplumber
from docx import Document
from pathlib import Path
from typing import Dict, List

from src.utils.logging_util import get_logger

logger = get_logger(__name__)


class DocumentParser:
    """Parse PDF and DOCX files to plain text."""

    SUPPORTED_FORMATS = {".pdf", ".docx", ".doc"}

    def parse(self, file_path: str, extract_links: bool = True) -> Dict[str, any]:
        """
        Auto-detect file type and parse to plain text with optional hyperlinks.

        Args:
            file_path: Path to document file
            extract_links: Whether to extract hyperlinks (default: True)

        Returns:
            Dict with 'text' and 'links' keys:
            {
                'text': str,           # Extracted text
                'links': List[str]     # List of URLs (if extract_links=True)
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

        logger.info(f"Parsing {ext} file: {path.name} ({file_size_kb:.1f} KB)")

        # Check format supported
        if ext not in self.SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported format: {ext}. "
                f"Supported: {', '.join(self.SUPPORTED_FORMATS)}"
            )

        # Parse based on extension
        try:
            if ext == ".pdf":
                result = self._parse_pdf(str(path), extract_links)
            elif ext in [".docx", ".doc"]:
                result = self._parse_docx(str(path), extract_links)

            char_count = len(result['text'])
            word_count = len(result['text'].split())
            link_count = len(result.get('links', []))

            logger.info(f"Extracted {char_count} chars, {word_count} words, {link_count} links")

            return result

        except Exception as e:
            logger.error(f"Parse failed: {str(e)}")
            raise

    def _parse_pdf(self, file_path: str, extract_links: bool = True) -> Dict[str, any]:
        """
        Parse PDF to plain text with optional hyperlinks.

        Args:
            file_path: Path to PDF file
            extract_links: Whether to extract hyperlinks

        Returns:
            Dict with 'text' and 'links' keys
        """
        text = ""
        links = []

        with pdfplumber.open(file_path) as pdf:
            page_count = len(pdf.pages)
            logger.info(f"PDF has {page_count} pages")

            for page in pdf.pages:
                # Extract text
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"

                # Extract hyperlinks
                if extract_links and hasattr(page, 'hyperlinks'):
                    for hyperlink in page.hyperlinks:
                        uri = hyperlink.get('uri')
                        if uri and uri not in links:
                            links.append(uri)

        return {
            'text': text.strip(),
            'links': links
        }

    def _parse_docx(self, file_path: str, extract_links: bool = True) -> Dict[str, any]:
        """
        Parse DOCX to plain text with optional hyperlinks.

        Args:
            file_path: Path to DOCX file
            extract_links: Whether to extract hyperlinks

        Returns:
            Dict with 'text' and 'links' keys
        """
        doc = Document(file_path)
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        para_count = len(paragraphs)
        links = []

        logger.info(f"DOCX has {para_count} paragraphs")

        # Extract hyperlinks
        if extract_links:
            for paragraph in doc.paragraphs:
                for run in paragraph.runs:
                    if run.element.tag.endswith('hyperlink'):
                        # Get hyperlink
                        hl_id = run.element.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
                        if hl_id:
                            rel = doc.part.rels[hl_id]
                            if rel.target_ref and rel.target_ref not in links:
                                links.append(rel.target_ref)

        return {
            'text': "\n".join(paragraphs).strip(),
            'links': links
        }
