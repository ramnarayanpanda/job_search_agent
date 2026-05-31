"""
Test Naukri Parameter Extraction with Filter Mappings

Tests that LLM extracts parameters matching exact keys from naukri_filter_mappings.json
"""

import json
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from langchain_core.messages import HumanMessage, AIMessage
from src.agents.job_search.chains import create_naukri_param_extraction_chain


def load_filter_mappings():
    """Load Naukri filter mappings for validation"""
    mappings_path = Path(__file__).parent.parent / "config" / "naukri_filter_mappings.json"
    with open(mappings_path) as f:
        return json.load(f)


def validate_extracted_params(extracted_params, mappings):
    """
    Validate that extracted params match exact keys from mappings.

    Returns:
        (is_valid: bool, errors: List[str])
    """
    errors = []

    # Get valid options for each filter
    valid_filters = mappings["filters"]

    # Check experience
    if extracted_params.get("experience"):
        valid_exp = list(valid_filters["experience"]["options"].keys())
        for exp in extracted_params["experience"]:
            if exp not in valid_exp:
                errors.append(f"Invalid experience: '{exp}' not in {valid_exp}")

    # Check location
    if extracted_params.get("location"):
        valid_loc = list(valid_filters["location"]["options"].keys())
        for loc in extracted_params["location"]:
            if loc not in valid_loc:
                errors.append(f"Invalid location: '{loc}' not in {valid_loc}")

    # Check work_mode (if exists in mappings)
    if extracted_params.get("work_mode") and "work_mode" in valid_filters:
        valid_wm = list(valid_filters["work_mode"]["options"].keys())
        for wm in extracted_params["work_mode"]:
            if wm not in valid_wm:
                errors.append(f"Invalid work_mode: '{wm}' not in {valid_wm}")

    # Check department (if exists in mappings)
    if extracted_params.get("department") and "department" in valid_filters:
        valid_dept = list(valid_filters["department"]["options"].keys())
        for dept in extracted_params["department"]:
            if dept not in valid_dept:
                errors.append(f"Invalid department: '{dept}' not in {valid_dept}")

    is_valid = len(errors) == 0
    return is_valid, errors


def test_case_1_simple_query():
    """Test Case 1: Simple job search with basic params"""
    print("\n" + "="*70)
    print("TEST CASE 1: Simple Query - Python Developer in Bangalore")
    print("="*70)

    # Simulate conversation
    chat_history = [
        HumanMessage(content="I want to search for Python developer jobs"),
        AIMessage(content="Great! Where are you looking for jobs?"),
        HumanMessage(content="Bangalore, with 5+ years of experience")
    ]

    # Create chain (now dynamically creates Pydantic model!)
    chain = create_naukri_param_extraction_chain()

    # Extract params
    result = chain.invoke({'chat_history_summarized': chat_history})

    print("\n🔍 Dynamic Model Info:")
    print(f"  Model type: {type(result).__name__}")
    print(f"  Available fields: {list(result.model_dump().keys())}")

    print("\n📥 Extracted Parameters:")
    print(f"  job_desc: {result.job_desc}")
    print(f"  experience: {result.experience}")
    print(f"  location: {result.location}")
    print(f"  work_mode: {result.work_mode}")
    print(f"  department: {result.department}")
    print(f"  params_complete: {result.params_complete}")
    print(f"  question_to_user: {result.question_to_user}")

    # Validate
    mappings = load_filter_mappings()
    extracted = {
        "experience": result.experience,
        "location": result.location,
        "work_mode": result.work_mode,
        "department": result.department
    }

    is_valid, errors = validate_extracted_params(extracted, mappings)

    print("\n✅ Validation Results:")
    if is_valid:
        print("  ✓ All extracted values match filter mappings!")
    else:
        print("  ✗ ERRORS FOUND:")
        for error in errors:
            print(f"    - {error}")

    # Check specific mappings
    print("\n🔍 Specific Checks:")

    # Check if "Bangalore" mapped to "Bengaluru"
    if "Bengaluru" in result.location:
        print("  ✓ Location 'Bangalore' correctly mapped to 'Bengaluru'")
    elif "Bangalore" in result.location:
        print("  ✗ Location should be 'Bengaluru', not 'Bangalore'")
    else:
        print(f"  ⚠ Location not extracted: {result.location}")

    # Check if "5+ years" expanded to all ranges from 5-6 onwards
    expected_exp = ["5-6 years", "6-7 years", "7-8 years", "8-9 years", "9-10 years",
                    "10-11 years", "11-12 years", "12-13 years", "13-14 years", "14-15 years",
                    "15-16 years", "16-17 years", "17-18 years", "18-19 years", "19-20 years",
                    "20-21 years", "21-22 years", "22-23 years", "23-24 years", "24-25 years",
                    "25-26 years", "26-27 years", "27-28 years", "28-29 years", "29-30 years",
                    "30+ years"]

    if set(expected_exp).issubset(set(result.experience)):
        print(f"  ✓ Experience '5+ years' correctly expanded to all ranges from 5-6 onwards ({len(result.experience)} ranges)")
    else:
        print(f"  ✗ Experience range expansion incorrect")
        print(f"    Expected: {expected_exp[:3]} ... {expected_exp[-3:]}")
        print(f"    Got: {result.experience}")

    return is_valid


def test_case_2_delhi_mapping():
    """Test Case 2: Delhi location mapping"""
    print("\n" + "="*70)
    print("TEST CASE 2: Delhi Location Mapping")
    print("="*70)

    # Simulate conversation
    chat_history = [
        HumanMessage(content="Find me ML Engineer jobs in Delhi or Gurgaon")
    ]

    # Create chain
    chain = create_naukri_param_extraction_chain()

    # Extract params
    result = chain.invoke({'chat_history_summarized': chat_history})

    print("\n📥 Extracted Parameters:")
    print(f"  job_desc: {result.job_desc}")
    print(f"  location: {result.location}")

    # Validate
    mappings = load_filter_mappings()
    extracted = {
        "location": result.location
    }

    is_valid, errors = validate_extracted_params(extracted, mappings)

    print("\n✅ Validation Results:")
    if is_valid:
        print("  ✓ All locations match filter mappings!")
    else:
        print("  ✗ ERRORS FOUND:")
        for error in errors:
            print(f"    - {error}")

    # Check specific mappings
    print("\n🔍 Specific Checks:")

    # Check if "Delhi" mapped to "Delhi / NCR"
    if "Delhi / NCR" in result.location:
        print("  ✓ Location 'Delhi' correctly mapped to 'Delhi / NCR'")
    elif "Delhi" in result.location:
        print("  ✗ Location should be 'Delhi / NCR', not 'Delhi'")

    # Check if "Gurgaon" mapped to "Gurugram"
    if "Gurugram" in result.location:
        print("  ✓ Location 'Gurgaon' correctly mapped to 'Gurugram'")
    elif "Gurgaon" in result.location:
        print("  ✗ Location should be 'Gurugram', not 'Gurgaon'")

    return is_valid


def test_case_3_experience_ranges():
    """Test Case 3: Different experience range patterns"""
    print("\n" + "="*70)
    print("TEST CASE 3: Experience Range Patterns")
    print("="*70)

    test_cases = [
        ("3 to 7 years", ["3-4 years", "4-5 years", "5-6 years", "6-7 years"]),
        ("below 3 years", ["0-1 years", "1-2 years", "2-3 years"]),
        ("10+ years", ["10-11 years", "11-12 years", "12-13 years", "13-14 years", "14-15 years",
                       "15-16 years", "16-17 years", "17-18 years", "18-19 years", "19-20 years",
                       "20-21 years", "21-22 years", "22-23 years", "23-24 years", "24-25 years",
                       "25-26 years", "26-27 years", "27-28 years", "28-29 years", "29-30 years",
                       "30+ years"])
    ]

    chain = create_naukri_param_extraction_chain()
    all_valid = True

    for user_input, expected_ranges in test_cases:
        print(f"\n  Testing: '{user_input}'")

        chat_history = [
            HumanMessage(content=f"I want software engineer jobs with {user_input} experience")
        ]

        result = chain.invoke({'chat_history_summarized': chat_history})

        if set(expected_ranges).issubset(set(result.experience)):
            print(f"    ✓ Correctly expanded to {len(result.experience)} ranges")
        else:
            print(f"    ✗ Expansion incorrect")
            print(f"      Expected: {expected_ranges}")
            print(f"      Got: {result.experience}")
            all_valid = False

    return all_valid


def test_case_4_empty_filters():
    """Test Case 4: User says 'any' for optional filters"""
    print("\n" + "="*70)
    print("TEST CASE 4: Empty Filters - User says 'any'")
    print("="*70)

    # Simulate conversation
    chat_history = [
        HumanMessage(content="Find me Data Scientist jobs"),
        AIMessage(content="Where would you like to work?"),
        HumanMessage(content="Any location is fine, any experience level")
    ]

    # Create chain
    chain = create_naukri_param_extraction_chain()

    # Extract params
    result = chain.invoke({'chat_history_summarized': chat_history})

    print("\n📥 Extracted Parameters:")
    print(f"  job_desc: {result.job_desc}")
    print(f"  experience: {result.experience}")
    print(f"  location: {result.location}")
    print(f"  work_mode: {result.work_mode}")
    print(f"  department: {result.department}")

    print("\n✅ Validation Results:")
    if result.experience == [] and result.location == []:
        print("  ✓ Correctly set empty lists for 'any' filters")
        return True
    else:
        print("  ✗ Should have empty lists for 'any' filters")
        return False


def test_case_5_full_scenario():
    """Test Case 5: Full scenario with all filters"""
    print("\n" + "="*70)
    print("TEST CASE 5: Full Scenario - All Filters")
    print("="*70)

    # Simulate conversation
    chat_history = [
        HumanMessage(content="I'm looking for Senior Backend Engineer positions"),
        AIMessage(content="Great! Can you tell me more about your preferences?"),
        HumanMessage(content="I have 8 years of experience, want remote work, and prefer Bangalore or Mumbai locations")
    ]

    # Create chain
    chain = create_naukri_param_extraction_chain()

    # Extract params
    result = chain.invoke({'chat_history_summarized': chat_history})

    print("\n📥 Extracted Parameters:")
    print(f"  job_desc: {result.job_desc}")
    print(f"  experience: {result.experience}")
    print(f"  location: {result.location}")
    print(f"  work_mode: {result.work_mode}")
    print(f"  department: {result.department}")
    print(f"  params_complete: {result.params_complete}")

    # Validate
    mappings = load_filter_mappings()
    extracted = {
        "experience": result.experience,
        "location": result.location,
        "work_mode": result.work_mode,
        "department": result.department
    }

    is_valid, errors = validate_extracted_params(extracted, mappings)

    print("\n✅ Validation Results:")
    if is_valid:
        print("  ✓ All extracted values match filter mappings!")
    else:
        print("  ✗ ERRORS FOUND:")
        for error in errors:
            print(f"    - {error}")

    # Specific checks
    print("\n🔍 Specific Checks:")

    # Check locations
    if "Bengaluru" in result.location:
        print("  ✓ 'Bangalore' → 'Bengaluru'")
    if "Mumbai (All Areas)" in result.location or "Mumbai" in result.location:
        print("  ✓ Mumbai location included")

    # Check work_mode for remote
    if result.work_mode and any("remote" in wm.lower() or "work from home" in wm.lower() for wm in result.work_mode):
        print("  ✓ Remote work mode extracted")
    else:
        print(f"  ⚠ Remote work mode not extracted: {result.work_mode}")

    return is_valid


def main():
    """Run all tests"""
    print("\n" + "="*80)
    print("NAUKRI PARAMETER EXTRACTION - COMPREHENSIVE TESTS")
    print("="*80)
    print("\nTesting that LLM output matches exact keys from naukri_filter_mappings.json")

    results = {
        "Test 1 - Simple Query": test_case_1_simple_query(),
        "Test 2 - Delhi Mapping": test_case_2_delhi_mapping(),
        "Test 3 - Experience Ranges": test_case_3_experience_ranges(),
        "Test 4 - Empty Filters": test_case_4_empty_filters(),
        "Test 5 - Full Scenario": test_case_5_full_scenario()
    }

    print("\n" + "="*80)
    print("FINAL SUMMARY")
    print("="*80)

    for test_name, passed in results.items():
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"{status} - {test_name}")

    total_passed = sum(results.values())
    total_tests = len(results)

    print("\n" + "-"*80)
    print(f"Total: {total_passed}/{total_tests} tests passed")

    if total_passed == total_tests:
        print("\n🎉 ALL TESTS PASSED! Naukri parameter extraction is working correctly.")
        return 0
    else:
        print("\n⚠️ SOME TESTS FAILED. Please check the LLM prompt or mapping logic.")
        return 1


if __name__ == "__main__":
    exit(main())
