"""Test Naukri Selenium scraper."""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from scraper.naukri_single_job_scraper import scrape_naukri_job, save_job_to_json


def test_single_job():
    """Test scraping single Naukri job page."""
    print("=" * 70)
    print(" TESTING NAUKRI SELENIUM SCRAPER")
    print("=" * 70)

    job_url = "https://www.naukri.com/job-listings-data-science-analyst-shell-pvt-ltd-bengaluru-2-to-4-years-160226505130?src=gnbjobs_homepage_srch&sid=17795970887122638&xp=1&px=1"

    print(f"\nScraping job from: {job_url}\n")

    try:
        # Scrape the job (headless=False to see browser)
        job_data = scrape_naukri_job(job_url, headless=True)

        print("\n" + "=" * 70)
        print(" EXTRACTED JOB DATA")
        print("=" * 70)

        print(f"\n📋 Basic Info:")
        print(f"  Title: {job_data.get('title', 'N/A')}")
        print(f"  Company: {job_data.get('company', 'N/A')}")
        print(f"  Location: {job_data.get('location', 'N/A')}")

        print(f"\n💼 Job Details:")
        print(f"  Experience: {job_data.get('experience_range', 'N/A')}")
        print(f"  Salary: {job_data.get('salary', 'N/A')}")
        print(f"  Employment Type: {job_data.get('employment_type', 'N/A')}")

        print(f"\n📊 Organization:")
        print(f"  Role: {job_data.get('role', 'N/A')}")
        print(f"  Role Category: {job_data.get('role_category', 'N/A')}")
        print(f"  Industry Type: {job_data.get('industry_type', 'N/A')}")
        print(f"  Department: {job_data.get('department', 'N/A')}")

        print(f"\n🎓 Education:")
        education = job_data.get('education', 'N/A')
        if isinstance(education, dict):
            for key, value in education.items():
                print(f"  {key}: {value}")
        else:
            print(f"  {education}")

        print(f"\n📅 Posting Info:")
        print(f"  Posted: {job_data.get('date_posted', 'N/A')}")
        print(f"  Openings: {job_data.get('openings', 'N/A')}")
        print(f"  Applicants: {job_data.get('applicants', 'N/A')}")

        print(f"\n🎯 Skills:")
        if job_data.get('skills'):
            for skill in job_data['skills']:
                print(f"  - {skill}")
        else:
            print("  N/A")

        print(f"\n📝 Description (first 300 chars):")
        desc = job_data.get('description', 'N/A')
        if desc and desc != 'N/A':
            print(f"  {desc[:300]}...")
            print(f"  Total length: {len(desc)} characters")
        else:
            print("  N/A")

        print(f"\n🏢 About Company:")
        about_company = job_data.get('about_company', 'N/A')
        if about_company and about_company != 'N/A':
            print(f"  {about_company[:300]}...")
            print(f"  Total length: {len(about_company)} characters")
        else:
            print("  N/A")

        # Save to JSON
        output_file = save_job_to_json(job_data)

        print("\n" + "=" * 70)
        print(f"✓ SUCCESS - Job scraped successfully!")
        print(f"  Saved to: {output_file}")
        print("=" * 70)

    except Exception as e:
        print("\n" + "=" * 70)
        print(f"✗ FAILED: {e}")
        print("=" * 70)
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    print("\nNOTE: This requires Chrome/Chromium browser and chromedriver")
    print("Install: brew install chromedriver (macOS)")
    print()
    test_single_job()
