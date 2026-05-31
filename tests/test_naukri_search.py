"""Test Naukri search with filters."""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from scraper.naukri_search_scraper import search_and_extract_jobs
from src.utils.logging_util import get_logger

logger = get_logger(__name__)


def test_search_without_filters():
    """Test search without any filters - just base search."""
    print("\n" + "=" * 70)
    print("TEST 1: Search Without Filters (Base Search)")
    print("=" * 70)

    filters = {}

    result = search_and_extract_jobs(filters, max_results=5)

    if result:
        print(f"\n✓ Found {result['metadata']['total_jobs_found']} jobs")
        print(f"✓ Scraped {result['metadata']['total_jobs_scraped']} job details")
        print("\nSample job titles:")
        for i, job in enumerate(result["jobs"][:5], 1):
            print(f"  {i}. {job.get('title', 'N/A')} at {job.get('company', 'N/A')}")
    else:
        print("\n✗ Test failed")


def test_search_with_multiple_filters():
    """Test search with multiple filters we extracted."""
    print("\n" + "=" * 70)
    print("TEST 2: Search with Multiple Filters")
    print("=" * 70)

    filters = {
        "experience": "2-3 years",
        "location": "Bengaluru"
    }

    result = search_and_extract_jobs(filters, max_results=10)

    if result:
        print(f"\n✓ Found {result['metadata']['total_jobs_found']} jobs")
        print(f"✓ Scraped {result['metadata']['total_jobs_scraped']} job details")
        print(f"✓ Filters applied: {result['metadata']['filters_applied']}")
        print("\nSample job titles:")
        for i, job in enumerate(result["jobs"][:5], 1):
            print(f"  {i}. {job.get('title', 'N/A')} at {job.get('company', 'N/A')}")
    else:
        print("\n✗ Test failed")


def test_search_with_industry_and_company():
    """Test search with industry and company type filters."""
    print("\n" + "=" * 70)
    print("TEST 3: Search with Industry and Company Type")
    print("=" * 70)

    filters = {
        "industry": "BPM / BPO",
        "company_type": "MNC",
        "experience": "3-4 years"
    }

    result = search_and_extract_jobs(filters, max_results=10)

    if result:
        print(f"\n✓ Found {result['metadata']['total_jobs_found']} jobs")
        print(f"✓ Scraped {result['metadata']['total_jobs_scraped']} job details")
        print(f"✓ Filters applied: {result['metadata']['filters_applied']}")
        print("\nSample job titles:")
        for i, job in enumerate(result["jobs"][:5], 1):
            print(f"  {i}. {job.get('title', 'N/A')} at {job.get('company', 'N/A')}")
    else:
        print("\n✗ Test failed")


def test_search_with_education():
    """Test search with education filters."""
    print("\n" + "=" * 70)
    print("TEST 4: Search with Education Filter")
    print("=" * 70)

    filters = {
        "education_ug": "B.Tech / B.E.",
        "location": "Bengaluru",
        "experience": "0-1 years"
    }

    result = search_and_extract_jobs(filters, max_results=10)

    if result:
        print(f"\n✓ Found {result['metadata']['total_jobs_found']} jobs")
        print(f"✓ Scraped {result['metadata']['total_jobs_scraped']} job details")
        print(f"✓ Filters applied: {result['metadata']['filters_applied']}")
        print("\nSample job titles:")
        for i, job in enumerate(result["jobs"][:5], 1):
            print(f"  {i}. {job.get('title', 'N/A')} at {job.get('company', 'N/A')}")
    else:
        print("\n✗ Test failed")


def test_search_with_job_desc_single():
    """Test search with single job description."""
    print("\n" + "=" * 70)
    print("TEST: Search with Single Job Description + Filters")
    print("=" * 70)

    filters = {
        "job_desc": ["ML Engineer"],
        "experience": ["6-7 years"],
        "location": ["Bengaluru"]
    }

    print(f"Testing with filters: {filters}")
    result = search_and_extract_jobs(filters, max_results=10)

    if result:
        print(f"\n✓ Found {result['metadata']['total_jobs_found']} jobs")
        print(f"✓ Scraped {result['metadata']['total_jobs_scraped']} job details")
        print(f"✓ Filters applied: {result['metadata']['filters_applied']}")
        print("\nSample job titles:")
        for i, job in enumerate(result["jobs"][:3], 1):
            print(f"  {i}. {job.get('title', 'N/A')} at {job.get('company', 'N/A')}")
            print(f"     Experience: {job.get('experience_range', 'N/A')}")
            print(f"     Location: {job.get('location', 'N/A')}")
        if result["jobs"]:
            print(f"\n  First job URL: {result['jobs'][0].get('job_url', 'N/A')}")
    else:
        print("\n✗ Test failed")


def test_search_with_job_desc_multiple():
    """Test search with multiple job descriptions."""
    print("\n" + "=" * 70)
    print("TEST: Search with Multiple Job Descriptions")
    print("=" * 70)

    filters = {
        "job_desc": ["ML Engineer", "Data Scientist"],
        "experience": ["5-6 years", "6-7 years"],
        "location": ["Bengaluru"]
    }

    print(f"Testing with filters: {filters}")
    result = search_and_extract_jobs(filters, max_results=10)

    if result:
        print(f"\n✓ Found {result['metadata']['total_jobs_found']} jobs")
        print(f"✓ Scraped {result['metadata']['total_jobs_scraped']} job details")
        print(f"✓ Filters applied: {result['metadata']['filters_applied']}")
        print("\nSample job titles:")
        for i, job in enumerate(result["jobs"][:3], 1):
            print(f"  {i}. {job.get('title', 'N/A')} at {job.get('company', 'N/A')}")
            print(f"     Experience: {job.get('experience_range', 'N/A')}")
            print(f"     Location: {job.get('location', 'N/A')}")
    else:
        print("\n✗ Test failed")


if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("NAUKRI SEARCH SCRAPER - JOB_DESC TESTS")
    print("=" * 70)

    # Test with single job description
    test_search_with_job_desc_single()

    # Test with multiple job descriptions
    # test_search_with_job_desc_multiple()
