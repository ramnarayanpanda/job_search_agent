"""JobSpy-based job scraper for LinkedIn and Naukri."""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List

from jobspy import scrape_jobs as jobspy_scrape

from src.utils.logging_util import get_logger

logger = get_logger(__name__)


def scrape_jobs(
    search_term: str,
    location: Optional[str] = None,
    job_type: Optional[str] = None,
    is_remote: Optional[bool] = None,
    hours_old: Optional[int] = None,
    distance: Optional[int] = None,
    results_wanted: int = 50,
    fetch_description: bool = True,
    easy_apply: Optional[bool] = None,
    country_indeed: str = "India",
    proxies: Optional[List[str]] = None,
    output_dir: str = "scraper/output"
) -> Dict[str, any]:
    """
    Scrape jobs from LinkedIn, Naukri, and Indeed using JobSpy.

    Args:
        search_term: Job title/keyword (required)
        location: Geographic location (e.g., "Bangalore, India")
        job_type: fulltime, parttime, internship, or contract
        is_remote: Filter for remote positions
        hours_old: Filter by posting age (e.g., 72 for last 3 days)
        distance: Search radius in miles (default: 50)
        results_wanted: Number of results per site (default: 50)
        fetch_description: Fetch full job descriptions (default: True, slower but complete)
        easy_apply: Filter for Indeed Apply jobs only (Indeed-specific)
        country_indeed: Country for Indeed searches (default: "India")
        proxies: List of proxy URLs in format ['user:pass@host:port']
        output_dir: Directory to save JSON output (default: "scraper/output")

    Note:
        Indeed filters are mutually exclusive - only one of these can be used:
        1. hours_old (date filter)
        2. job_type + is_remote (attribute filter)
        3. easy_apply (Indeed Apply filter)

    Returns:
        Dict with:
        {
            'total_jobs': int,
            'linkedin_jobs': int,
            'naukri_jobs': int,
            'indeed_jobs': int,
            'jobs': List[dict],
            'output_file': str
        }

    Raises:
        ValueError: If search_term is empty
        Exception: If scraping fails
    """
    # Validate required parameter
    if not search_term or not search_term.strip():
        raise ValueError("search_term is required and cannot be empty")

    logger.info(f"Starting job scrape: '{search_term}'" +
                (f" in {location}" if location else ""))

    # Build scraping parameters
    scrape_params = {
        "site_name": ["linkedin", "naukri", "indeed"],
        "search_term": search_term.strip(),
        "results_wanted": results_wanted,
        "country_indeed": country_indeed,
        "description_format": "markdown",
        "linkedin_fetch_description": fetch_description,  # Fetch full descriptions
        "verbose": 1  # Errors and warnings only
    }

    # Add optional parameters only if provided
    if location:
        scrape_params["location"] = location
    if job_type:
        scrape_params["job_type"] = job_type
    if is_remote is not None:
        scrape_params["is_remote"] = is_remote
    if hours_old:
        scrape_params["hours_old"] = hours_old
    if distance:
        scrape_params["distance"] = distance
    if easy_apply is not None:
        scrape_params["easy_apply"] = easy_apply
    if proxies:
        scrape_params["proxies"] = proxies

    try:
        # Scrape jobs
        logger.info(f"Scraping from LinkedIn, Naukri, and Indeed (max {results_wanted} each)...")
        jobs_df = jobspy_scrape(**scrape_params)

        # Convert DataFrame to list of dicts
        jobs_list = jobs_df.to_dict(orient='records')

        # Count jobs by site
        linkedin_count = len([j for j in jobs_list if j.get('site') == 'linkedin'])
        naukri_count = len([j for j in jobs_list if j.get('site') == 'naukri'])
        indeed_count = len([j for j in jobs_list if j.get('site') == 'indeed'])
        total_count = len(jobs_list)

        logger.info(f"Found {total_count} jobs: LinkedIn={linkedin_count}, Naukri={naukri_count}, Indeed={indeed_count}")

        # Prepare output
        output_data = {
            'search_params': {
                'search_term': search_term,
                'location': location,
                'job_type': job_type,
                'is_remote': is_remote,
                'hours_old': hours_old,
                'distance': distance,
                'results_wanted': results_wanted,
                'fetch_description': fetch_description,
                'easy_apply': easy_apply,
                'country_indeed': country_indeed
            },
            'timestamp': datetime.utcnow().isoformat(),
            'total_jobs': total_count,
            'linkedin_jobs': linkedin_count,
            'naukri_jobs': naukri_count,
            'indeed_jobs': indeed_count,
            'jobs': jobs_list
        }

        # Save to JSON file
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"jobs_{search_term.replace(' ', '_')}_{timestamp}.json"
        filepath = output_path / filename

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False, default=str)

        logger.info(f"Saved results to {filepath}")

        return {
            'total_jobs': total_count,
            'linkedin_jobs': linkedin_count,
            'naukri_jobs': naukri_count,
            'indeed_jobs': indeed_count,
            'jobs': jobs_list,
            'output_file': str(filepath)
        }

    except Exception as e:
        logger.error(f"Scraping failed: {str(e)}")
        raise
