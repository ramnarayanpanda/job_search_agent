"""Naukri job scraper using Selenium (bypasses reCAPTCHA API issues)."""

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager

from src.utils.logging_util import get_logger

logger = get_logger(__name__)


def setup_driver(headless: bool = True) -> webdriver.Chrome:
    """
    Setup Chrome driver with stealth options.

    Args:
        headless: Run in headless mode (no browser window)

    Returns:
        Configured Chrome WebDriver
    """
    chrome_options = Options()

    if headless:
        chrome_options.add_argument('--headless=new')

    # Stealth options to avoid detection
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)

    # User agent
    chrome_options.add_argument('user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

    # Auto-download matching chromedriver version
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)

    # Remove webdriver property
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

    return driver


def scrape_naukri_job(job_url: str, headless: bool = True) -> Dict[str, any]:
    """
    Scrape a single Naukri job page.

    Args:
        job_url: Full Naukri job URL
        headless: Run browser in headless mode

    Returns:
        Dict with all extracted job fields

    Raises:
        Exception: If scraping fails
    """
    driver = None

    try:
        logger.info(f"Scraping Naukri job: {job_url}")

        driver = setup_driver(headless=headless)
        driver.get(job_url)

        # Wait longer for JavaScript to load
        wait = WebDriverWait(driver, 15)
        time.sleep(3)  # Additional wait for dynamic content

        # Initialize result
        result = {
            'job_url': job_url,
            'site': 'naukri',
            'scraped_at': datetime.utcnow().isoformat()
        }

        # Extract Job Title
        try:
            title_elem = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "h1.styles_jd-header-title__rZwM1, h1[class*='title']")))
            result['title'] = title_elem.text.strip()
            logger.info(f"Found title: {result['title']}")
        except TimeoutException:
            result['title'] = None
            logger.warning("Title not found")

        # Extract Company Name
        try:
            company_elem = driver.find_element(By.CSS_SELECTOR, "a.styles_jd-header-comp-name__MvqAI, a[class*='comp-name'], div.styles_jd-header-comp-name__MvqAI")
            result['company'] = company_elem.text.strip()
        except NoSuchElementException:
            result['company'] = None

        # Extract Experience Range - try multiple approaches
        import re

        experience_found = False

        try:
            # Try CSS selector
            exp_elem = driver.find_element(By.CSS_SELECTOR, "span.exp, span[class*='exp']")
            exp_text = exp_elem.text.strip()
            if exp_text:
                result['experience_range'] = exp_text
                experience_found = True
        except NoSuchElementException:
            pass

        if not experience_found:
            # Try extracting from URL (contains "2-to-4-years")
            url_match = re.search(r'(\d+)-to-(\d+)-years', job_url)
            if url_match:
                result['experience_range'] = f"{url_match.group(1)} to {url_match.group(2)} years"
                logger.info(f"Extracted experience from URL: {result['experience_range']}")
                experience_found = True

        if not experience_found:
            # Try finding in description - allow space separator without "to" or hyphen
            desc_match = re.search(r'(\d+)\s*(?:-|to|\s)\s*(\d+)\s*years?\s+of\s+experience', result.get('description', ''), re.IGNORECASE)
            if desc_match:
                result['experience_range'] = f"{desc_match.group(1)} to {desc_match.group(2)} years"
            else:
                result['experience_range'] = None

        # Extract Salary
        try:
            salary_elem = driver.find_element(By.CSS_SELECTOR, "span.styles_jhc__salary__jdfEC, span[class*='salary']")
            result['salary'] = salary_elem.text.strip()
        except NoSuchElementException:
            result['salary'] = None

        # Extract Location
        try:
            location_elem = driver.find_element(By.CSS_SELECTOR, "span.styles_jhc__location__lw7pC, span[class*='location']")
            result['location'] = location_elem.text.strip()
        except NoSuchElementException:
            result['location'] = None

        # Extract Job Description
        try:
            desc_elem = driver.find_element(By.CSS_SELECTOR, "div.styles_JDC__dang-inner-html__h0K4t, div[class*='dang-inner-html'], div.styles_job-desc-container__txpYf")
            result['description'] = desc_elem.text.strip()
        except NoSuchElementException:
            result['description'] = None

        # Extract Key Skills - try multiple selectors
        try:
            # Try primary selector
            skill_elements = driver.find_elements(By.CSS_SELECTOR, "a.chip")
            if not skill_elements:
                # Try alternative
                skill_elements = driver.find_elements(By.XPATH, "//div[contains(@class, 'key-skill')]//a | //a[contains(@class, 'chip')]")

            if skill_elements:
                result['skills'] = [skill.text.strip() for skill in skill_elements if skill.text.strip()]
            else:
                # Extract from description if skills section not found
                desc_text = result.get('description', '')
                if 'What you bring' in desc_text or 'Skills' in desc_text:
                    logger.warning("Skills section not found in DOM - may be in description")
                result['skills'] = []
        except NoSuchElementException:
            result['skills'] = []

        # Extract all fields from page text as fallback
        page_text = driver.find_element(By.TAG_NAME, "body").text

        # Extract About Company / Company Description
        try:
            # Try main company description section
            company_desc_elem = driver.find_element(By.XPATH, "//div[contains(text(), 'About company') or contains(text(), 'About Company')]//following-sibling::div | //div[@class='about-company']//p")
            result['about_company'] = company_desc_elem.text.strip()
        except NoSuchElementException:
            # Extract from page text
            match = re.search(r'About company\s+(.*?)(?=\n[A-Z][a-z]+:|\nAwa|$)', page_text, re.DOTALL)
            if match:
                result['about_company'] = match.group(1).strip()
            else:
                result['about_company'] = None

        # Extract Role
        try:
            role_elem = driver.find_element(By.XPATH, "//label[contains(text(), 'Role')]/following-sibling::a | //a[contains(@class, 'role')]")
            result['role'] = role_elem.text.strip()
        except NoSuchElementException:
            # Extract from page text
            match = re.search(r'Role:\s*(.+)', page_text)
            result['role'] = match.group(1).strip() if match else None

        # Extract Role Category
        try:
            role_cat_elem = driver.find_element(By.XPATH, "//label[contains(text(), 'Role Category')]/following-sibling::a")
            result['role_category'] = role_cat_elem.text.strip()
        except NoSuchElementException:
            # Extract from page text
            match = re.search(r'Role Category:\s*(.+)', page_text)
            result['role_category'] = match.group(1).strip() if match else None

        # Extract Industry Type
        try:
            industry_elem = driver.find_element(By.XPATH, "//label[contains(text(), 'Industry Type')]/following-sibling::a | //a[contains(@class, 'industry')]")
            result['industry_type'] = industry_elem.text.strip()
        except NoSuchElementException:
            # Extract from page text
            match = re.search(r'Industry Type:\s*(.+)', page_text)
            result['industry_type'] = match.group(1).strip() if match else None

        # Extract Department
        try:
            dept_elem = driver.find_element(By.XPATH, "//label[contains(text(), 'Department')]/following-sibling::a")
            result['department'] = dept_elem.text.strip()
        except NoSuchElementException:
            # Extract from page text
            match = re.search(r'Department:\s*(.+)', page_text)
            result['department'] = match.group(1).strip() if match else None

        # Extract Employment Type
        try:
            emp_type_elem = driver.find_element(By.XPATH, "//label[contains(text(), 'Employment Type')]/following-sibling::span")
            result['employment_type'] = emp_type_elem.text.strip()
        except NoSuchElementException:
            result['employment_type'] = None

        # Extract Education (UG, PG)
        try:
            # Get all education sections
            education_labels = driver.find_elements(By.XPATH, "//div[contains(@class, 'education')]//label | //section[contains(@class, 'education')]//label")
            education_dict = {}

            for label in education_labels:
                label_text = label.text.strip()
                if label_text in ['UG:', 'PG:']:
                    try:
                        value = label.find_element(By.XPATH, "./following-sibling::span").text.strip()
                        education_dict[label_text.replace(':', '')] = value
                    except:
                        pass

            if education_dict:
                result['education'] = education_dict
            else:
                # Fallback to single education field
                education_elem = driver.find_element(By.CSS_SELECTOR, "span.styles_jhc__education__PPNKt, span[class*='education']")
                result['education'] = education_elem.text.strip()
        except NoSuchElementException:
            result['education'] = None

        # Extract Posted Date
        try:
            date_elem = driver.find_element(By.XPATH, "//span[contains(text(), 'Posted:')] | //div[contains(@class, 'posted')]")
            result['date_posted'] = date_elem.text.strip().replace('Posted:', '').strip()
        except NoSuchElementException:
            result['date_posted'] = None

        # Extract Openings
        try:
            openings_elem = driver.find_element(By.XPATH, "//span[contains(text(), 'Openings:')] | //div[contains(text(), 'Openings')]")
            result['openings'] = openings_elem.text.strip().replace('Openings:', '').strip()
        except NoSuchElementException:
            # Extract from page text
            match = re.search(r'Openings:\s*(.+)', page_text)
            result['openings'] = match.group(1).strip() if match else None

        # Extract Applicants
        try:
            applicants_elem = driver.find_element(By.XPATH, "//span[contains(text(), 'Applicants:')] | //div[contains(text(), 'Applicants')]")
            result['applicants'] = applicants_elem.text.strip().replace('Applicants:', '').strip()
        except NoSuchElementException:
            # Extract from page text
            match = re.search(r'Applicants:\s*(.+)', page_text)
            result['applicants'] = match.group(1).strip() if match else None

        logger.info(f"Successfully scraped job: {result.get('title', 'Unknown')}")

        return result

    except Exception as e:
        logger.error(f"Failed to scrape {job_url}: {str(e)}")
        raise

    finally:
        if driver:
            driver.quit()


def save_job_to_json(job_data: Dict, output_dir: str = "scraper/output") -> str:
    """
    Save scraped job data to JSON file.

    Args:
        job_data: Job data dictionary
        output_dir: Output directory path

    Returns:
        Path to saved JSON file
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    job_title = job_data.get('title', 'unknown').replace(' ', '_')[:30]
    filename = f"naukri_{job_title}_{timestamp}.json"
    filepath = output_path / filename

    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(job_data, f, indent=2, ensure_ascii=False, default=str)

    logger.info(f"Saved job data to {filepath}")

    return str(filepath)
