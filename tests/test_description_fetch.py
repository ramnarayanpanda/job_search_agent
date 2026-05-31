"""Test job scraping with full descriptions."""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from scraper.jobspy_scraper import scrape_jobs


def test_with_descriptions():
    """Test scraping with full job descriptions."""
    print("=" * 70)
    print(" TESTING WITH FULL DESCRIPTIONS")
    print("=" * 70)
    print("\nThis will fetch full job descriptions (slower but complete)")
    print("Testing with only 3 jobs to demonstrate...\n")

    result = scrape_jobs(
        search_term="python developer",
        location="Bangalore, India",
        results_wanted=3,
        fetch_description=True  # This is the key parameter
    )

    print(f"\n✓ Search completed")
    print(f"  Total jobs: {result['total_jobs']}")
    print(f"  Output file: {result['output_file']}")

    # Show first job with description
    if result['jobs']:
        job = result['jobs'][0]
        print("\n" + "=" * 70)
        print(" FIRST JOB DETAILS (WITH DESCRIPTION)")
        print("=" * 70)
        print(f"\nTitle: {job['title']}")
        print(f"Company: {job['company']}")
        print(f"Location: {job['location']}")
        print(f"Posted: {job['date_posted']}")
        print(f"URL: {job['job_url']}")

        if job.get('description'):
            desc = job['description']
            print(f"\nDESCRIPTION (first 500 chars):")
            print("-" * 70)
            print(desc[:500] if len(desc) > 500 else desc)
            if len(desc) > 500:
                print(f"... (total {len(desc)} characters)")
            print("-" * 70)
            print(f"\n✓ Full description available! ({len(desc)} chars)")
        else:
            print("\n✗ No description found")

    print("\n" + "=" * 70)
    print(f"✓ Check output file for all job descriptions:")
    print(f"  {result['output_file']}")
    print("=" * 70)


if __name__ == "__main__":
    test_with_descriptions()
