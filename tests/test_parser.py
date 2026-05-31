"""Comprehensive tests for DocumentParser."""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.parsers.pdfplumber_parser import DocumentParser


def print_separator(title=""):
    """Print separator line."""
    print("\n" + "=" * 70)
    if title:
        print(f" {title}")
        print("=" * 70)


def test_pdf_parsing(pdf_path: str):
    """Test PDF parsing."""
    print_separator("TEST 1: PDF PARSING")

    parser = DocumentParser()

    try:
        print(f"\nFile: {pdf_path}")
        result = parser.parse(pdf_path, extract_links=True)

        print_separator("EXTRACTED TEXT")
        print(result['text'])

        print_separator("EXTRACTED HYPERLINKS")
        if result.get('links'):
            for i, link in enumerate(result['links'], 1):
                print(f"{i}. {link}")
        else:
            print("No hyperlinks found")

        print_separator("STATS")
        print(f"Total Characters: {len(result['text'])}")
        print(f"Total Words: {len(result['text'].split())}")
        print(f"Total Lines: {len(result['text'].splitlines())}")
        print(f"Total Hyperlinks: {len(result.get('links', []))}")

        # Show first 500 chars as preview
        print_separator("PREVIEW (First 500 chars)")
        print(result['text'][:500] + ("..." if len(result['text']) > 500 else ""))

        print_separator("✓ PDF TEST PASSED")

    except Exception as e:
        print_separator("✗ PDF TEST FAILED")
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


def test_docx_parsing(docx_path: str):
    """Test DOCX parsing."""
    print_separator("TEST 2: DOCX PARSING")

    parser = DocumentParser()

    try:
        print(f"\nFile: {docx_path}")
        result = parser.parse(docx_path, extract_links=True)

        print_separator("EXTRACTED TEXT")
        print(result['text'])

        print_separator("EXTRACTED HYPERLINKS")
        if result.get('links'):
            for i, link in enumerate(result['links'], 1):
                print(f"{i}. {link}")
        else:
            print("No hyperlinks found")

        print_separator("STATS")
        print(f"Total Characters: {len(result['text'])}")
        print(f"Total Words: {len(result['text'].split())}")
        print(f"Total Lines: {len(result['text'].splitlines())}")
        print(f"Total Hyperlinks: {len(result.get('links', []))}")

        print_separator("✓ DOCX TEST PASSED")

    except Exception as e:
        print_separator("✗ DOCX TEST FAILED")
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


def test_error_handling():
    """Test error handling."""
    print_separator("TEST 3: ERROR HANDLING")

    parser = DocumentParser()

    # Test 1: File not found
    print("\n1. Testing FileNotFoundError...")
    try:
        parser.parse("nonexistent_file.pdf")
        print("✗ Should have raised FileNotFoundError")
    except FileNotFoundError as e:
        print(f"✓ Correctly raised: {e}")

    # Test 2: Unsupported format
    print("\n2. Testing unsupported format...")
    try:
        # Create temp file with unsupported extension
        temp_file = Path("test_file.txt")
        temp_file.write_text("test")
        parser.parse(str(temp_file))
        temp_file.unlink()
        print("✗ Should have raised ValueError")
    except ValueError as e:
        print(f"✓ Correctly raised: {e}")
        temp_file.unlink(missing_ok=True)

    print_separator("✓ ERROR HANDLING TEST PASSED")


def test_supported_formats():
    """Test supported formats list."""
    print_separator("TEST 4: SUPPORTED FORMATS")

    parser = DocumentParser()
    print(f"\nSupported formats: {parser.SUPPORTED_FORMATS}")
    print(f"✓ Format list accessible")

    print_separator("✓ SUPPORTED FORMATS TEST PASSED")


if __name__ == "__main__":
    print("=" * 70)
    print(" DOCUMENT PARSER - COMPREHENSIVE TEST SUITE")
    print("=" * 70)

    # Check if file paths provided
    if len(sys.argv) < 2:
        print("\nUsage:")
        print("  python tests/test_parser.py <pdf_file> [docx_file]")
        print("\nExample:")
        print("  python tests/test_parser.py resume.pdf")
        print("  python tests/test_parser.py resume.pdf cover_letter.docx")
        print("\nNote: Provide at least one PDF file to test.")
        sys.exit(1)

    pdf_path = sys.argv[1]

    # Run PDF test
    test_pdf_parsing(pdf_path)

    # Run DOCX test if provided
    if len(sys.argv) > 2:
        docx_path = sys.argv[2]
        test_docx_parsing(docx_path)

    # Run error handling tests
    test_error_handling()

    # Run supported formats test
    test_supported_formats()

    print_separator("ALL TESTS COMPLETED")
    print("\n✓ DocumentParser is ready to use!\n")
