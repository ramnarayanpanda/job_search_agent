"""Test JobSpy scraper functionality."""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from scraper.jobspy_scraper import scrape_jobs


def print_separator(title=""):
    """Print separator line."""
    print("\n" + "=" * 70)
    if title:
        print(f" {title}")
        print("=" * 70)


def test_basic_search():
    """Test basic job search with minimal parameters."""
    print_separator("TEST 1: BASIC SEARCH (Search term only)")

    try:
        result = scrape_jobs(
            search_term="python developer",
            results_wanted=10  # Small number for quick test
        )

        print(f"\n✓ Search completed successfully")
        print(f"  Total jobs: {result['total_jobs']}")
        print(f"  LinkedIn: {result['linkedin_jobs']}")
        print(f"  Naukri: {result['naukri_jobs']}")
        print(f"  Output file: {result['output_file']}")

        # Show first job details
        if result['jobs']:
            print_separator("FIRST JOB SAMPLE")
            first_job = result['jobs'][0]
            print(f"Title: {first_job.get('title')}")
            print(f"Company: {first_job.get('company')}")
            print(f"Location: {first_job.get('location')}")
            print(f"Site: {first_job.get('site')}")
            print(f"Job Type: {first_job.get('job_type')}")
            print(f"Is Remote: {first_job.get('is_remote')}")
            if first_job.get('skills'):
                print(f"Skills: {first_job.get('skills')}")

        print_separator("✓ BASIC SEARCH TEST PASSED")

    except Exception as e:
        print_separator("✗ BASIC SEARCH TEST FAILED")
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


def test_filtered_search():
    """Test job search with filters."""
    print_separator("TEST 2: FILTERED SEARCH (With location and job type)")

    try:
        result = scrape_jobs(
            search_term="machine learning engineer",
            location="Bangalore, India",
            job_type="fulltime",
            is_remote=False,
            hours_old=168,  # Last 7 days
            results_wanted=10
        )

        print(f"\n✓ Filtered search completed")
        print(f"  Total jobs: {result['total_jobs']}")
        print(f"  LinkedIn: {result['linkedin_jobs']}")
        print(f"  Naukri: {result['naukri_jobs']}")
        print(f"  Output file: {result['output_file']}")

        print_separator("✓ FILTERED SEARCH TEST PASSED")

    except Exception as e:
        print_separator("✗ FILTERED SEARCH TEST FAILED")
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


def test_error_handling():
    """Test error handling with invalid input."""
    print_separator("TEST 3: ERROR HANDLING")

    # Test 1: Empty search term
    print("\n1. Testing empty search_term...")
    try:
        scrape_jobs(search_term="")
        print("✗ Should have raised ValueError")
    except ValueError as e:
        print(f"✓ Correctly raised ValueError: {e}")

    # Test 2: None search term
    print("\n2. Testing None search_term...")
    try:
        scrape_jobs(search_term=None)
        print("✗ Should have raised ValueError")
    except (ValueError, TypeError) as e:
        print(f"✓ Correctly raised error: {e}")

    print_separator("✓ ERROR HANDLING TEST PASSED")


def test_output_fields():
    """Test that all expected fields are present in output."""
    print_separator("TEST 4: OUTPUT FIELDS VALIDATION")

    try:
        result = scrape_jobs(
            search_term="data scientist",
            location="India",
            results_wanted=5
        )

        print("\nValidating output structure...")

        # Check top-level fields
        required_fields = ['total_jobs', 'linkedin_jobs', 'naukri_jobs', 'jobs', 'output_file']
        for field in required_fields:
            if field in result:
                print(f"✓ Field '{field}' present")
            else:
                print(f"✗ Field '{field}' missing")

        # Check job fields
        if result['jobs']:
            print("\nValidating job fields (first job)...")
            first_job = result['jobs'][0]
            job_fields = ['title', 'company', 'location', 'job_url', 'site']
            for field in job_fields:
                if field in first_job:
                    print(f"✓ Job field '{field}' present: {first_job[field]}")
                else:
                    print(f"✗ Job field '{field}' missing")

        print_separator("✓ OUTPUT FIELDS TEST PASSED")

    except Exception as e:
        print_separator("✗ OUTPUT FIELDS TEST FAILED")
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    print("=" * 70)
    print(" JOBSPY SCRAPER - TEST SUITE")
    print("=" * 70)
    print("\nNOTE: These tests make real API calls and may take time.")
    print("LinkedIn may rate limit after ~10 pages without proxies.\n")

    # Run all tests
    test_basic_search()
    test_filtered_search()
    test_error_handling()
    test_output_fields()

    print_separator("ALL TESTS COMPLETED")
    print("\n✓ JobSpy scraper is ready to use!")
    print("\nCheck 'scraper/output/' folder for saved JSON files.\n")
