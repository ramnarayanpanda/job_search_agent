"""Naukri search scraper - searches jobs with filters and extracts details."""

import json
import time
import yaml
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set
from concurrent.futures import ThreadPoolExecutor, as_completed

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from webdriver_manager.chrome import ChromeDriverManager

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.logging_util import get_logger
from scraper.naukri_single_job_scraper import scrape_naukri_job

logger = get_logger(__name__)

# Load config at module level
CONFIG_PATH = Path(__file__).parent.parent / "config" / "settings.yaml"
with open(CONFIG_PATH, 'r') as f:
    CONFIG = yaml.safe_load(f)
NAUKRI_CONFIG = CONFIG.get("naukri", {})

# Load filter mappings
MAPPINGS_PATH = Path(__file__).parent.parent / NAUKRI_CONFIG.get("filter_mappings_path", "config/naukri_filter_mappings.json")
with open(MAPPINGS_PATH, 'r') as f:
    FILTER_MAPPINGS = json.load(f)


def setup_driver(headless: bool = True) -> webdriver.Chrome:
    """Setup Chrome driver with stealth options."""
    chrome_options = Options()

    if headless:
        chrome_options.add_argument('--headless=new')

    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)
    chrome_options.add_argument('user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36')

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

    return driver


def extract_job_id(job_url: str) -> Optional[str]:
    """
    Extract unique job ID from Naukri URL.
    Format: https://www.naukri.com/job-listings-...-{JOB_ID}
    """
    # Job ID is typically a long number at the end of the URL
    match = re.search(r'-(\d{12})(?:\?|$)', job_url)
    return match.group(1) if match else None


def build_search_url(filters: Dict) -> str:
    """
    Build Naukri search URL from user filters.

    Args:
        filters: Dict with filter keys and values
                 e.g., {"job_desc": ["ML Engineer", "Data Scientist"], "experience": ["5-6 years"], "location": ["Bengaluru"]}

    Returns:
        Complete search URL with query parameters
        Format: https://www.naukri.com/{job-slug}-jobs?k={job_desc}&{filters}
        Example: https://www.naukri.com/ml-engineer-data-scientist-jobs?k=ml%20engineer%2C%20data%20scientist&experience=5
    """
    from urllib.parse import quote
    import re

    # Extract job_desc (not a filter mapping, but the search term)
    job_desc_list = filters.get("job_desc", [])

    # Ensure it's a list
    if isinstance(job_desc_list, str):
        job_desc_list = [job_desc_list] if job_desc_list else []

    # Build base URL based on whether we have job descriptions
    if job_desc_list:
        # Create URL slug from job descriptions
        # Example: ["ML Engineer", "Data Scientist"] -> "ml-engineer-data-scientist"
        slug_parts = []
        for desc in job_desc_list:
            # Remove special chars and convert to lowercase
            slug_part = re.sub(r'[^a-zA-Z0-9\s]', '', desc.lower())
            # Replace spaces with hyphens
            slug_part = re.sub(r'\s+', '-', slug_part.strip())
            if slug_part:
                slug_parts.append(slug_part)

        job_slug = "-".join(slug_parts)
        base_url = f"https://www.naukri.com/{job_slug}-jobs"

        # Add 'k' parameter with comma-separated job descriptions
        # Example: "ml engineer, data scientist"
        k_value = ", ".join(job_desc_list)
        params = [f"k={quote(k_value)}"]
    else:
        # Fallback to generic jobs URL
        base_url = NAUKRI_CONFIG.get("base_search_url", "https://www.naukri.com/jobs-in-india")
        params = []

    # Process other filters (not job_desc)
    for filter_key, filter_values in filters.items():
        # Skip job_desc as it's already handled
        if filter_key == "job_desc":
            continue

        if filter_key not in FILTER_MAPPINGS["filters"]:
            logger.warning(f"Unknown filter key: {filter_key}, skipping")
            continue

        filter_config = FILTER_MAPPINGS["filters"][filter_key]
        url_param = filter_config["url_param"]
        options = filter_config["options"]

        # Handle both single value and list of values
        if isinstance(filter_values, str):
            filter_values = [filter_values] if filter_values else []
        elif not isinstance(filter_values, list):
            filter_values = []

        # Skip empty lists
        if not filter_values:
            continue

        # Map values to their codes and collect
        codes = []
        for filter_value in filter_values:
            if filter_value not in options:
                logger.warning(f"Unknown value '{filter_value}' for filter '{filter_key}', skipping")
                continue
            codes.append(str(options[filter_value]))

        # Build URL params based on filter type
        if codes:
            # SPECIAL CASE: Experience accepts only ONE value (minimum)
            if filter_key == "experience":
                # Use minimum value only (first code = lowest experience)
                params.append(f"{url_param}={codes[0]}")
            else:
                # OTHER FILTERS: Use repeated parameter format for OR condition
                # Example: wfhType=0&wfhType=2&wfhType=3
                for code in codes:
                    params.append(f"{url_param}={code}")

    query_string = "&".join(params)
    search_url = f"{base_url}?{query_string}" if params else base_url

    logger.info(f"Built search URL: {search_url}")
    return search_url


def scrape_search_results_page(driver: webdriver.Chrome) -> List[Dict[str, str]]:
    """
    Extract job URLs and IDs from current search results page.

    Returns:
        List of dicts with job_id and job_url
    """
    jobs = []

    try:
        # Wait for job listing wrappers to load (correct selector from Naukri page)
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".srp-jobtuple-wrapper"))
        )

        # Find all job links that contain 'job-listings'
        all_links = driver.find_elements(By.CSS_SELECTOR, "a[href*='job-listings']")

        for link in all_links:
            try:
                job_url = link.get_attribute("href")

                if not job_url or "job-listings" not in job_url:
                    continue

                # Extract job ID
                job_id = extract_job_id(job_url)

                if not job_id:
                    continue

                if job_id not in [j["job_id"] for j in jobs]:
                    jobs.append({"job_id": job_id, "job_url": job_url})

            except Exception as e:
                logger.debug(f"Failed to extract job from link: {e}")
                continue

        logger.info(f"  Extracted {len(jobs)} job URLs from page")

    except TimeoutException:
        logger.warning("Timeout waiting for job listings to load - page may have no results")
    except Exception as e:
        logger.error(f"Error extracting search results: {e}")

    return jobs


def get_job_urls_with_filters(driver: webdriver.Chrome, filters: Dict[str, str], max_results: int = 50) -> Dict:
    """
    Get job URLs from search with filters, handle pagination.

    Args:
        driver: Selenium WebDriver
        filters: User filters
        max_results: Maximum number of job URLs to collect

    Returns:
        Dict with job_ids, job_urls, and filter info
    """
    search_url = build_search_url(filters)
    driver.get(search_url)

    # Wait for page to load
    time.sleep(5)

    all_jobs = []
    seen_job_ids = set()
    page_num = 1
    max_pages = NAUKRI_CONFIG.get("max_search_pages", 5)

    while len(all_jobs) < max_results and page_num <= max_pages:
        logger.info(f"Scraping page {page_num}...")

        # Extract jobs from current page
        page_jobs = scrape_search_results_page(driver)

        # Deduplicate by job_id
        for job in page_jobs:
            if job["job_id"] not in seen_job_ids:
                all_jobs.append(job)
                seen_job_ids.add(job["job_id"])

                if len(all_jobs) >= max_results:
                    break

        # Try to go to next page
        try:
            next_button = driver.find_element(By.CSS_SELECTOR, "a.styles_btn-secondary__2AsIP")
            if "next" in next_button.text.lower():
                next_button.click()
                time.sleep(NAUKRI_CONFIG.get("delay_between_pages", 2))
                page_num += 1
            else:
                logger.info("No more pages available")
                break
        except NoSuchElementException:
            logger.info("No next button found, reached last page")
            break

    logger.info(f"Total job URLs collected: {len(all_jobs)}")

    return {
        "filters": filters,
        "job_count": len(all_jobs),
        "jobs": all_jobs
    }


def scrape_jobs_multithreaded(job_data_list: List[Dict[str, str]], max_workers: int = 5) -> List[Dict]:
    """
    Scrape multiple jobs in parallel using ThreadPoolExecutor.

    Args:
        job_data_list: List of dicts with job_id and job_url
        max_workers: Number of concurrent threads

    Returns:
        List of successfully scraped job details
    """
    jobs_details = []
    total_jobs = len(job_data_list)

    logger.info(f"Starting multi-threaded scraping with {max_workers} workers for {total_jobs} jobs...")

    def scrape_single_job(job_data):
        """Wrapper to scrape a single job."""
        try:
            job_url = job_data["job_url"]
            job_id = job_data["job_id"]
            logger.info(f"  Scraping job {job_id}...")

            job_details = scrape_naukri_job(job_url)

            if job_details:
                job_details["job_id"] = job_id
                return job_details
            else:
                logger.warning(f"  Failed to scrape job {job_id}")
                return None

        except Exception as e:
            logger.error(f"  Error scraping job {job_data.get('job_id')}: {e}")
            return None

    # Use ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all jobs
        future_to_job = {executor.submit(scrape_single_job, job_data): job_data for job_data in job_data_list}

        # Collect results as they complete
        for future in as_completed(future_to_job):
            job_data = future_to_job[future]
            try:
                result = future.result()
                if result:
                    jobs_details.append(result)
            except Exception as e:
                logger.error(f"Exception in thread for job {job_data.get('job_id')}: {e}")

    logger.info(f"Successfully scraped {len(jobs_details)} out of {total_jobs} jobs")

    return jobs_details


def search_and_extract_jobs(filters: Dict[str, str], max_results: int = 50) -> Dict:
    """
    Main entry point: Search with filters and extract job details.

    Args:
        filters: Dict with filter keys and human-readable values
        max_results: Maximum number of jobs to extract

    Returns:
        Dict with search params and job details
    """
    driver = None

    try:
        logger.info("=" * 70)
        logger.info("NAUKRI SEARCH AND EXTRACTION")
        logger.info("=" * 70)

        # Setup driver
        logger.info("Setting up Chrome driver...")
        driver = setup_driver(headless=NAUKRI_CONFIG.get("headless_mode", True))

        # Get job URLs from search
        logger.info(f"Searching with filters: {filters}")
        search_results = get_job_urls_with_filters(driver, filters, max_results)

        # Close driver (not needed for job detail extraction)
        driver.quit()
        driver = None

        # Extract details for each job using multi-threading
        max_workers = NAUKRI_CONFIG.get("max_workers", 5)
        jobs_details = scrape_jobs_multithreaded(search_results["jobs"], max_workers)

        # Build final result
        result = {
            "metadata": {
                "search_timestamp": datetime.now(timezone.utc).isoformat(),
                "filters_applied": filters,
                "total_jobs_found": search_results["job_count"],
                "total_jobs_scraped": len(jobs_details)
            },
            "jobs": jobs_details
        }

        # Save to file
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir = Path(__file__).parent / "output"
        output_dir.mkdir(exist_ok=True)

        filter_desc = "_".join([f"{k}-{v[:10]}" for k, v in filters.items()])[:50]
        output_file = output_dir / f"naukri_search_{filter_desc}_{timestamp}.json"

        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

        logger.info("=" * 70)
        logger.info(f"SUCCESS - Saved {len(jobs_details)} jobs to {output_file}")
        logger.info("=" * 70)

        return result

    except Exception as e:
        logger.error(f"FAILED: {e}")
        import traceback
        traceback.print_exc()
        return None

    finally:
        if driver:
            driver.quit()
