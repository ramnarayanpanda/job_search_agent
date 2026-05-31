"""Naukri filter mapping generator with parallel extraction for large filters."""

import json
import time
import yaml
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
import shutil

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.logging_util import get_logger

logger = get_logger(__name__)

# Load config
CONFIG_PATH = Path(__file__).parent.parent / "config" / "settings.yaml"
with open(CONFIG_PATH, 'r') as f:
    CONFIG = yaml.safe_load(f)
NAUKRI_CONFIG = CONFIG.get("naukri", {})

# Filter definitions - main categories are fixed
FILTER_DEFINITIONS = {
    "work_mode": {"display_name": "Work mode", "url_param": "wfhType", "has_modal": True},
    "experience": {"display_name": "Experience", "url_param": "experience"},
    "department": {"display_name": "Department", "url_param": "functionAreaIdGid"},
    "salary": {"display_name": "Salary", "url_param": "ctcFilter"},
    "company_type": {"display_name": "Company type", "url_param": "qbusinessSize"},
    "role_category": {"display_name": "Role category", "url_param": "glbl_qcrc", "has_modal": True},
    "stipend": {"display_name": "Stipend", "url_param": "qcstipend"},
    "duration": {"display_name": "Duration", "url_param": "qcinternshipDuration"},
    "education_ug": {"display_name": "Education", "url_param": "ugTypeGid"},
    "education_pg": {"display_name": "Education", "url_param": "pgTypeGid"},
    "posted_by": {"display_name": "Posted by", "url_param": "jobPostType"},
    "industry": {"display_name": "Industry", "url_param": "industryTypeIdGid", "has_modal": True},
    "top_companies": {"display_name": "Top companies", "url_param": "qctopGroupId", "has_modal": True},
    "freshness": {"display_name": "Freshness", "url_param": "jobAge"},
    "location": {"display_name": "Location", "url_param": "cityTypeGid", "has_modal": True}
}

BASE_URL = "https://www.naukri.com/jobs-in-india"


def setup_driver(headless: bool = True) -> webdriver.Chrome:
    """Setup Chrome driver with stealth options."""
    chrome_options = Options()
    if headless:
        chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--window-size=1920,1080')
    chrome_options.add_argument('user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36')

    # Use webdriver-manager to get matching ChromeDriver version
    service = Service(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=chrome_options)


def extract_hardcoded_filters() -> Dict:
    """Return hardcoded values for simple filters."""
    return {
        "experience": {
            "url_param": "experience",
            "options": {f"{i}-{i+1} years" if i < 30 else "30+ years": str(i) for i in range(31)}
        },
        "duration": {
            "url_param": "qcinternshipDuration",
            "options": {
                "1 Month": "1", "2 Months": "2", "3 Months": "3",
                "4 Months": "4", "5 Months": "5", "6 Months": "6", "Flexible": "-1"
            }
        },
        "freshness": {
            "url_param": "jobAge",
            "options": {
                "Last 24 hours": "1", "Last 3 days": "3", "Last 7 days": "7",
                "Last 15 days": "15", "Last 30 days": "30"
            }
        }
    }


def process_single_checkbox_direct(checkbox_index: int, total_count: int, filter_key: str, base_url: str) -> Tuple[Optional[str], Optional[str]]:
    """Process single checkbox for direct checkbox filters (NO modal, NO Apply button)."""
    filter_config = NAUKRI_CONFIG.get("filter_configs", {}).get(filter_key, {})
    data_filter_id = filter_config.get("data_filter_id")
    checkbox_suffix = filter_config.get("checkbox_suffix")
    url_param = FILTER_DEFINITIONS[filter_key]["url_param"]

    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--window-size=1920,1080')
    chrome_options.add_argument('user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)

    try:
        driver.get(base_url)
        wait = WebDriverWait(driver, 30)
        time.sleep(7)  # Increased from 6 to 7

        # Wait for filter section
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, f'[data-filter-id="{data_filter_id}"]')))
        time.sleep(3)  # Increased from 2 to 3

        # Get all checkboxes (direct - NO modal)
        checkboxes = driver.find_elements(By.CSS_SELECTOR, f'input[id*="{checkbox_suffix}"]')

        if checkbox_index >= len(checkboxes):
            return None, None

        # Get the target checkbox
        checkbox = checkboxes[checkbox_index]
        checkbox_id = checkbox.get_attribute('id')
        label_text = checkbox_id.replace('chk-', '').replace(checkbox_suffix, '').strip()

        # Click the checkbox (URL updates immediately, NO Apply button)
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", checkbox)
        time.sleep(1.3)  # Increased from 0.3 to 1.3
        driver.execute_script("arguments[0].click();", checkbox)
        time.sleep(3)  # Increased from 2 to 3 - Wait for URL to update

        # Get URL and extract value
        current_url = driver.current_url
        match = re.search(rf'{url_param}=([^&]+)', current_url)
        if match:
            return label_text, match.group(1)

        return None, None

    except Exception as e:
        logger.debug(f"Error processing checkbox {checkbox_index}: {e}")
        return None, None
    finally:
        driver.quit()


def process_single_checkbox_modal(checkbox_index: int, total_count: int, filter_key: str, base_url: str) -> Tuple[Optional[str], Optional[str]]:
    """Process single checkbox in modal (for filters with View More + Apply button)."""
    filter_config = NAUKRI_CONFIG.get("filter_configs", {}).get(filter_key, {})
    data_filter_id = filter_config.get("data_filter_id")
    view_more_id = filter_config.get("view_more_id")
    checkbox_suffix = filter_config.get("checkbox_suffix")
    url_param = FILTER_DEFINITIONS[filter_key]["url_param"]

    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--window-size=1920,1080')
    chrome_options.add_argument('user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)

    try:
        # Load page
        driver.get(base_url)
        wait = WebDriverWait(driver, 30)
        time.sleep(7)  # Increased from 6 to 7

        # Wait for filter section
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, f'[data-filter-id="{data_filter_id}"]')))
        time.sleep(3)  # Increased from 2 to 3

        # Click View More to open modal
        view_more = wait.until(EC.element_to_be_clickable((By.ID, view_more_id)))
        driver.execute_script("arguments[0].click();", view_more)
        time.sleep(2.5)  # Increased from 1.5 to 2.5

        # Get all checkboxes in modal (with -expanded suffix)
        checkboxes = driver.find_elements(By.CSS_SELECTOR, f'input[id$="{checkbox_suffix}expanded"]')

        if checkbox_index >= len(checkboxes):
            return None, None

        # Get the target checkbox
        checkbox = checkboxes[checkbox_index]
        checkbox_id = checkbox.get_attribute('id')
        label_text = checkbox_id.replace('chk-', '').replace(f'{checkbox_suffix}expanded', '').strip()

        # Click the checkbox
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", checkbox)
        time.sleep(1.3)  # Increased from 0.3 to 1.3
        driver.execute_script("arguments[0].click();", checkbox)
        time.sleep(1.5)  # Increased from 0.5 to 1.5

        # Click Apply
        apply_button = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, '.styles_filter-apply-btn__MDAUd')))
        driver.execute_script("arguments[0].click();", apply_button)
        time.sleep(3)  # Increased from 2 to 3

        # Get URL and extract value
        current_url = driver.current_url
        match = re.search(rf'{url_param}=([^&]+)', current_url)
        if match:
            return label_text, match.group(1)

        return None, None

    except Exception as e:
        logger.debug(f"Error processing checkbox {checkbox_index}: {e}")
        return None, None
    finally:
        driver.quit()


# COMMENTED OUT OLD CODE
# def process_single_checkbox_modal_OLD(checkbox_index: int, total_count: int, filter_key: str, url_param: str, display_name: str) -> Tuple[Optional[str], Optional[str]]:
#     """Process single checkbox in modal (for filters with Apply button)."""
#     driver = setup_driver(headless=True)
#
#     try:
#         driver.get(BASE_URL)
#         time.sleep(6)
#
#         # Find section by display name and click View More
#         section = driver.find_element(By.XPATH, f"//span[text()='{display_name}']/ancestor::div[contains(@class, 'filterHeading')]/following-sibling::div")
#         time.sleep(2)
#
#         # Click View More to open modal
#         view_more = section.find_element(By.XPATH, ".//a[contains(@class, 'read-more-link')]")
#         driver.execute_script("arguments[0].scrollIntoView(true);", view_more)
#         time.sleep(0.5)
#         driver.execute_script("arguments[0].click();", view_more)
#         time.sleep(2)
#
#         # Get all checkboxes in modal (with -expanded suffix)
#         checkboxes = driver.find_elements(By.XPATH, f"//input[contains(@id, '{url_param}-expanded')]")
#
#         if checkbox_index >= len(checkboxes):
#             return None, None
#
#         # Get target checkbox
#         checkbox = checkboxes[checkbox_index]
#         checkbox_id = checkbox.get_attribute('id')
#
#         # Get label text from associated label
#         try:
#             label = driver.find_element(By.XPATH, f"//label[@for='{checkbox_id}']")
#             label_text = label.text.strip().split('\n')[0]
#         except:
#             # Fallback: extract from checkbox ID
#             label_text = checkbox_id.replace('chk-', '').replace(f'-{url_param}-expanded', '').strip()
#
#         # Click checkbox
#         driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", checkbox)
#         time.sleep(0.3)
#         driver.execute_script("arguments[0].click();", checkbox)
#         time.sleep(0.5)
#
#         # Click Apply button
#         apply_button = driver.find_element(By.XPATH, "//button[contains(@class, 'styles_filter-apply-btn')]")
#         driver.execute_script("arguments[0].click();", apply_button)
#         time.sleep(2)
#
#         # Extract value from URL
#         current_url = driver.current_url
#         match = re.search(rf'{url_param}=([^&]+)', current_url)
#         if match:
#             return label_text, match.group(1)
#
#         return None, None
#
#     except Exception as e:
#         logger.debug(f"Error processing checkbox {checkbox_index}: {e}")
#         return None, None
#     finally:
#         driver.quit()


def extract_filter_parallel(filter_key: str, max_workers: int = 5) -> Optional[Dict]:
    """Extract filter using parallel processing."""
    config = FILTER_DEFINITIONS[filter_key]
    url_param = config["url_param"]
    display_name = config["display_name"]

    filter_config = NAUKRI_CONFIG.get("filter_configs", {}).get(filter_key, {})
    filter_type = filter_config.get("filter_type")
    data_filter_id = filter_config.get("data_filter_id")
    view_more_id = filter_config.get("view_more_id")
    checkbox_suffix = filter_config.get("checkbox_suffix")
    needs_view_more = filter_config.get("needs_view_more", False)

    logger.info(f"Extracting filter: {display_name} (parallel, type: {filter_type})")

    # Step 1: Count total checkboxes
    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    chrome_options.add_argument('user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)

    try:
        driver.get(BASE_URL)
        wait = WebDriverWait(driver, 30)
        time.sleep(7)  # Increased from 6 to 7

        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, f'[data-filter-id="{data_filter_id}"]')))
        time.sleep(3)  # Increased from 2 to 3

        if needs_view_more:
            # Click View More to open modal
            view_more = wait.until(EC.element_to_be_clickable((By.ID, view_more_id)))
            driver.execute_script("arguments[0].click();", view_more)
            time.sleep(2.5)  # Increased from 1.5 to 2.5
            # Count checkboxes in modal (with -expanded suffix)
            checkboxes = driver.find_elements(By.CSS_SELECTOR, f'input[id$="{checkbox_suffix}expanded"]')
        else:
            # Count direct checkboxes (NO modal)
            checkboxes = driver.find_elements(By.CSS_SELECTOR, f'input[id*="{checkbox_suffix}"]')

        total_count = len(checkboxes)
        logger.info(f"  Found {total_count} options")

    finally:
        driver.quit()

    # Step 2: Extract in parallel
    logger.info(f"  Extracting URLs with {max_workers} parallel workers...")
    options = {}

    # Choose the right processing function based on filter type
    if filter_type == "direct_checkbox":
        process_func = process_single_checkbox_direct
    elif filter_type == "modal_checkbox":
        process_func = process_single_checkbox_modal
    else:
        logger.error(f"  Unsupported filter type: {filter_type}")
        return None

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(process_func, i, total_count, filter_key, BASE_URL): i
            for i in range(total_count)
        }

        with tqdm(total=total_count, desc=f"Extracting {display_name}", unit="option") as pbar:
            for future in as_completed(futures):
                label, value = future.result()
                if label and value:
                    options[label] = value
                pbar.update(1)

    if options:
        logger.info(f"  Extracted {len(options)} options for {display_name}")
        return {"url_param": url_param, "options": options}
    return None


def extract_filter_sequential(driver: webdriver.Chrome, filter_key: str) -> Optional[Dict]:
    """Extract filter using sequential method (for regular checkboxes)."""
    config = FILTER_DEFINITIONS[filter_key]
    section_name = config["display_name"]

    logger.info(f"Extracting filter: {section_name} (sequential)")

    try:
        section = driver.find_element(By.XPATH, f"//span[text()='{section_name}']/ancestor::div[contains(@class, 'filterHeading')]/following-sibling::div")
        logger.info(f"  Found section for {section_name}")
        checkboxes = section.find_elements(By.XPATH, ".//input[@type='checkbox']")
        logger.info(f"  Found {len(checkboxes)} checkboxes")

        options = {}
        for checkbox in checkboxes:
            checkbox_id = checkbox.get_attribute('id')
            try:
                label = section.find_element(By.XPATH, f".//label[@for='{checkbox_id}']")
                label_text = label.text.strip().split('\n')[0]

                # Extract value from checkbox ID
                parts = checkbox_id.split('-')
                if len(parts) >= 3 and parts[1].isdigit():
                    value = parts[1]
                    options[label_text] = value
            except:
                continue

        if options:
            logger.info(f"  Extracted {len(options)} options for {section_name}")
            return {"url_param": config["url_param"], "options": options}
        return None

    except Exception as e:
        logger.error(f"  Error extracting {section_name}: {e}")
        # Save HTML for debugging
        try:
            with open(f"debug_{filter_key}.html", "w", encoding="utf-8") as f:
                f.write(driver.page_source)
            logger.info(f"  Saved debug HTML to debug_{filter_key}.html")
        except:
            pass
        return None


def extract_all_filters(output_path: str) -> Dict:
    """Extract all filter categories with incremental saves."""
    # Step 1: Load existing filters from JSON if it exists
    filters = {}
    output_file = Path(output_path)
    if output_file.exists():
        try:
            with open(output_file, 'r', encoding='utf-8') as f:
                existing = json.load(f)
                filters = existing.get('filters', {})
                logger.info(f"✓ Loaded {len(filters)} existing filters from {output_path}")
        except Exception as e:
            logger.warning(f"Could not load existing filters: {e}")
            filters = {}

    # Step 2: Update hardcoded filters (always overwrite)
    hardcoded = extract_hardcoded_filters()
    filters.update(hardcoded)
    logger.info(f"✓ Updated {len(hardcoded)} hardcoded filters (experience, duration, freshness)")

    success_count = len(filters)
    fail_count = 0
    failed_filters = []

    # Get config
    max_workers = NAUKRI_CONFIG.get("max_workers", 3)
    to_extract = NAUKRI_CONFIG.get("filter_mappings_to_extract", [])

    for filter_key, config in FILTER_DEFINITIONS.items():
            # Skip if already hardcoded
            if filter_key in filters:
                continue

            # Skip if not in extraction list (when list is not empty)
            if to_extract and filter_key not in to_extract:
                logger.info(f"Skipping {config['display_name']} (not in filter_mappings_to_extract)")
                continue

            try:
                # Use parallel extraction for all filters (config determines the type)
                result = extract_filter_parallel(filter_key, max_workers)

                if result:
                    filters[filter_key] = result
                    success_count += 1

                    # Save immediately after each successful extraction
                    mappings = {
                        "metadata": {
                            "generated_at": datetime.now(timezone.utc).isoformat(),
                            "generator_version": "2.0",
                            "naukri_base_url": BASE_URL,
                            "total_filters": len(FILTER_DEFINITIONS),
                            "extracted_successfully": success_count,
                            "extraction_failed": fail_count,
                            "parallel_workers": max_workers
                        },
                        "filters": filters
                    }
                    save_mappings(mappings, output_path)
                    logger.info(f"  ✓ Saved progress after {config['display_name']}")
                else:
                    fail_count += 1
                    failed_filters.append(filter_key)
                    logger.warning(f"  ✗ Failed to extract {config['display_name']}")

            except Exception as e:
                fail_count += 1
                failed_filters.append(filter_key)
                logger.error(f"  ✗ Error extracting {config['display_name']}: {e}")
                continue  # Continue to next filter

    logger.info(f"\nExtraction complete: {success_count} succeeded, {fail_count} failed")
    if failed_filters:
        logger.info(f"Failed filters: {', '.join(failed_filters)}")

    return {
        "metadata": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "generator_version": "2.0",
            "naukri_base_url": BASE_URL,
            "total_filters": len(FILTER_DEFINITIONS),
            "extracted_successfully": success_count,
            "extraction_failed": fail_count,
            "parallel_workers": max_workers
        },
        "filters": filters
    }


def save_mappings(mappings: Dict, output_path: str):
    """Save mappings to JSON file."""
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(mappings, f, indent=2, ensure_ascii=False)

    logger.info(f"\n✓ Saved mappings to {output_path}")


def main():
    """Main function to generate filter mappings."""
    print("=" * 70)
    print(" NAUKRI FILTER MAPPING GENERATOR (Parallel)")
    print("=" * 70)

    output_path = NAUKRI_CONFIG.get("filter_mappings_path", "config/naukri_filter_mappings.json")
    to_extract = NAUKRI_CONFIG.get("filter_mappings_to_extract", [])

    try:
        print(f"\n✓ Max workers: {NAUKRI_CONFIG.get('max_workers', 3)}")
        if to_extract:
            print(f"✓ Extracting {len(to_extract)} specific filters: {', '.join(to_extract)}")
        else:
            print(f"✓ Extracting all {len(FILTER_DEFINITIONS)} filter categories...")
        print("-" * 70)

        mappings = extract_all_filters(output_path)

        print("\n" + "=" * 70)
        print(" EXTRACTION SUMMARY")
        print("=" * 70)
        print(f"Total filters: {mappings['metadata']['total_filters']}")
        print(f"Successfully extracted: {mappings['metadata']['extracted_successfully']}")
        print(f"Failed: {mappings['metadata']['extraction_failed']}")

        print("\nFilter Options Count:")
        for filter_key, filter_data in mappings['filters'].items():
            option_count = len(filter_data.get('options', {}))
            if filter_key in FILTER_DEFINITIONS:
                filter_name = FILTER_DEFINITIONS[filter_key]['display_name']
            else:
                filter_name = filter_key
            print(f"  - {filter_name}: {option_count} options")

        print("\n" + "=" * 70)
        print(f"✓ SUCCESS - Mappings saved to: {output_path}")
        print("=" * 70)

    except Exception as e:
        print(f"\n✗ FAILED: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
