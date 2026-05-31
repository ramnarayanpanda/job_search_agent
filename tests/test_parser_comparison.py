"""Compare pdfplumber vs Unstructured parser output."""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.parsers.pdfplumber_parser import DocumentParser as PDFPlumberParser
from src.parsers.unstructured_parser import UnstructuredDocumentParser


def print_separator(title=""):
    """Print separator line."""
    print("\n" + "=" * 70)
    if title:
        print(f" {title}")
        print("=" * 70)


def test_pdfplumber(pdf_path: str):
    """Test pdfplumber parser."""
    print_separator("PARSER 1: PDFPLUMBER")

    parser = PDFPlumberParser()

    try:
        print(f"\nFile: {pdf_path}")
        result = parser.parse(pdf_path, extract_links=True)

        print_separator("STATS")
        print(f"Characters: {len(result['text'])}")
        print(f"Words: {len(result['text'].split())}")
        print(f"Lines: {len(result['text'].splitlines())}")
        print(f"Hyperlinks: {len(result.get('links', []))}")

        print_separator("TEXT PREVIEW (First 800 chars)")
        print(result['text'][:800])
        print("...")

        # Save to file
        output_file = "extracted_pdfplumber.txt"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("="*70 + "\n")
            f.write("PDFPLUMBER EXTRACTION\n")
            f.write("="*70 + "\n\n")
            f.write(result['text'])
            f.write("\n\n")
            f.write("="*70 + "\n")
            f.write("HYPERLINKS\n")
            f.write("="*70 + "\n")
            for i, link in enumerate(result.get('links', []), 1):
                f.write(f"{i}. {link}\n")

        print(f"\n✓ Saved full output to: {output_file}")

        return result

    except Exception as e:
        print(f"\n✗ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return None


def test_unstructured(pdf_path: str):
    """Test Unstructured parser."""
    print_separator("PARSER 2: UNSTRUCTURED (LANGCHAIN)")

    parser = UnstructuredDocumentParser()

    try:
        print(f"\nFile: {pdf_path}")
        result = parser.parse(pdf_path)

        print_separator("STATS")
        print(f"Characters: {len(result['text'])}")
        print(f"Words: {len(result['text'].split())}")
        print(f"Lines: {len(result['text'].splitlines())}")

        print_separator("METADATA")
        for key, value in result.get('metadata', {}).items():
            print(f"{key}: {value}")

        print_separator("TEXT PREVIEW (First 800 chars)")
        print(result['text'][:800])
        print("...")

        # Save to file
        output_file = "extracted_unstructured.txt"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("="*70 + "\n")
            f.write("UNSTRUCTURED (LANGCHAIN) EXTRACTION\n")
            f.write("="*70 + "\n\n")
            f.write(result['text'])

        print(f"\n✓ Saved full output to: {output_file}")

        return result

    except Exception as e:
        print(f"\n✗ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return None


def compare_results(result1, result2):
    """Compare results from both parsers."""
    print_separator("COMPARISON")

    if not result1 or not result2:
        print("Cannot compare - one or both parsers failed")
        return

    text1 = result1['text']
    text2 = result2['text']

    print(f"\nPDFPlumber:")
    print(f"  - Characters: {len(text1)}")
    print(f"  - Words: {len(text1.split())}")
    print(f"  - Has spacing issues: {'Yes' if 'SeniorMLEngineer' in text1 else 'No'}")

    print(f"\nUnstructured:")
    print(f"  - Characters: {len(text2)}")
    print(f"  - Words: {len(text2.split())}")
    print(f"  - Has spacing issues: {'Yes' if 'SeniorMLEngineer' in text2 else 'No'}")

    print(f"\nDifference:")
    print(f"  - Character difference: {abs(len(text1) - len(text2))}")
    print(f"  - Word difference: {abs(len(text1.split()) - len(text2.split()))}")


if __name__ == "__main__":
    print("=" * 70)
    print(" PARSER COMPARISON: PDFPlumber vs Unstructured")
    print("=" * 70)

    if len(sys.argv) < 2:
        print("\nUsage: python tests/test_parser_comparison.py <pdf_file>")
        print("\nExample: python tests/test_parser_comparison.py resume.pdf")
        sys.exit(1)

    pdf_path = sys.argv[1]

    # Test both parsers
    result1 = test_pdfplumber(pdf_path)
    result2 = test_unstructured(pdf_path)

    # Compare
    compare_results(result1, result2)

    print_separator("COMPARISON COMPLETE")
    print("\nCheck these files for full output:")
    print("  - extracted_pdfplumber.txt")
    print("  - extracted_unstructured.txt")
    print("\n✓ Done!")
