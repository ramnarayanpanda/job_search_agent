"""Test Indeed scraping to show company_description and other fields."""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from scraper.jobspy_scraper import scrape_jobs


def test_indeed_company_fields():
    """Test Indeed scraping with focus on company data fields."""
    print("=" * 70)
    print(" TESTING INDEED - Company Description & Employee Data")
    print("=" * 70)
    print("\nFetching 5 jobs from Indeed to demonstrate company fields...")
    print("Fields to check: company_description, company_num_employees,")
    print("                 company_revenue, company_addresses\n")

    result = scrape_jobs(
        search_term="python developer",
        location="Bangalore, India",
        results_wanted=5,
        fetch_description=True,
        country_indeed="India"
    )

    print(f"\n✓ Search completed")
    print(f"  Total jobs: {result['total_jobs']}")
    print(f"  LinkedIn: {result['linkedin_jobs']}")
    print(f"  Naukri: {result['naukri_jobs']}")
    print(f"  Indeed: {result['indeed_jobs']}")
    print(f"  Output file: {result['output_file']}")

    # Find first Indeed job
    indeed_jobs = [j for j in result['jobs'] if j.get('site') == 'indeed']

    if indeed_jobs:
        job = indeed_jobs[0]
        print("\n" + "=" * 70)
        print(" FIRST INDEED JOB - COMPLETE FIELDS")
        print("=" * 70)

        print(f"\n📋 Basic Info:")
        print(f"  Title: {job['title']}")
        print(f"  Company: {job['company']}")
        print(f"  Location: {job['location']}")
        print(f"  Posted: {job['date_posted']}")
        print(f"  URL: {job['job_url']}")

        print(f"\n🏢 Company Data (Indeed-specific):")
        print(f"  Description: {job.get('company_description', 'N/A')}")
        print(f"  Employees: {job.get('company_num_employees', 'N/A')}")
        print(f"  Revenue: {job.get('company_revenue', 'N/A')}")
        print(f"  Addresses: {job.get('company_addresses', 'N/A')}")
        print(f"  Industry: {job.get('company_industry', 'N/A')}")

        print(f"\n💰 Salary Info:")
        print(f"  Min: {job.get('min_amount', 'N/A')} {job.get('currency', '')}")
        print(f"  Max: {job.get('max_amount', 'N/A')} {job.get('currency', '')}")
        print(f"  Interval: {job.get('interval', 'N/A')}")
        print(f"  Source: {job.get('salary_source', 'N/A')}")

        print(f"\n📝 Job Details:")
        print(f"  Type: {job.get('job_type', 'N/A')}")
        print(f"  Remote: {job.get('is_remote', 'N/A')}")

        if job.get('description'):
            desc = job['description']
            print(f"\n  Description (first 300 chars):")
            print(f"  {desc[:300]}...")
            print(f"  Total length: {len(desc)} characters")

        print("\n" + "=" * 70)
        print("✓ Check the JSON file for all fields from all 3 platforms!")
        print("=" * 70)
    else:
        print("\n⚠️  No Indeed jobs found - check output file for LinkedIn/Naukri")

    print(f"\n📁 Full results saved to:")
    print(f"   {result['output_file']}")


if __name__ == "__main__":
    test_indeed_company_fields()
