"""
Test Resume Creator

Simple test to generate a resume PDF from sample data.
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.parsers.resume_creator import ResumeCreator


def test_resume_generation():
    """Test generating a resume from sample data."""

    print("="*80)
    print("Resume Creator Test")
    print("="*80)

    # Sample resume data
    resume_data = {
        "name": "John Doe",
        "title": "Senior Software Engineer",
        "github": "https://github.com/johndoe",
        "linkedin": "https://linkedin.com/in/johndoe",
        "email": "john.doe@example.com",
        "phone": "1234567890",
        "summary": "Experienced Software Engineer with 8 years in full-stack development, specializing in scalable cloud applications. Expert in Python, JavaScript, AWS, and microservices architecture.",
        "experience": """\\runsubsection{Tech Company Inc}
\\descript{| Senior Software Engineer}
\\location{Jan 2020 – Present | San Francisco, CA}
\\sectionsep
\\begin{tightemize}
\\item Built cloud-native microservices handling 10M+ requests/day using Python, FastAPI, and AWS Lambda
\\item Led team of 5 engineers in migrating monolithic application to microservices architecture
\\item Reduced API response time by 60\\% through optimization and caching strategies
\\item Implemented CI/CD pipelines using GitHub Actions and Docker
\\end{tightemize}
\\sectionsep

\\runsubsection{Startup XYZ}
\\descript{| Software Engineer}
\\location{Jun 2017 – Dec 2019 | Seattle, WA}
\\begin{tightemize}
\\sectionsep
\\item Developed RESTful APIs and web applications using Node.js, React, and MongoDB
\\item Built data pipeline processing 1TB+ daily using Apache Kafka and Spark
\\item Implemented authentication and authorization system using OAuth 2.0 and JWT
\\end{tightemize}
\\sectionsep""",
        "skills": """\\textbullet{} Python \\hspace{10.1} \\textbullet{} JavaScript \\\\
\\textbullet{} React \\hspace{5.7} \\textbullet{} Node.js \\\\
\\textbullet{} AWS Lambda, EC2, S3 \\\\
\\textbullet{} Docker \\& Kubernetes \\\\
\\textbullet{} PostgreSQL \\& MongoDB \\\\
\\textbullet{} CI/CD \\& DevOps \\\\
\\textbullet{} Microservices Architecture \\\\
\\textbullet{} RESTful API Design""",
        "education": """\\subsection{Stanford University}
Master in Computer Science \\\\
2015 - 2017 \\\\
GPA: 3.9 / 4.0
\\sectionsep
\\sectionsep
\\subsection{UC Berkeley}
Bachelor of Science (CS) \\\\
2011 - 2015 \\\\
GPA: 3.7 / 4.0""",
        "projects": """\\runsubsection{Personal Projects} \\\\
\\textbf{Project: E-commerce Platform}
\\location{}
\\begin{tightemize}
\\sectionsep
\\item Built full-stack e-commerce platform using MERN stack with payment integration, inventory management, and real-time notifications~\\href{https://github.com/johndoe/ecommerce}{\\textbf{[GitHub Link]}}
\\end{tightemize}
\\sectionsep""",
        "certifications": """\\section{Certifications}
\\sectionsep
\\vspace*{-\\baselineskip}
\\hline
\\textbf{[Link] \\href{https://example.com/cert1}{AWS Certified Solutions Architect}} \\hfill \\\\
\\textbf{[Link] \\href{https://example.com/cert2}{Docker Certified Associate}} \\hfill \\\\
\\textbf{[Link] \\href{https://example.com/cert3}{Kubernetes Application Developer}} \\hfill"""
    }

    # Create resume creator
    print("\n1. Creating ResumeCreator instance...")
    try:
        creator = ResumeCreator("format1")
        print(f"   ✅ Initialized with format: {creator.format_name}")
        print(f"   Required fields: {creator.required_fields}")
    except Exception as e:
        print(f"   ❌ Failed: {e}")
        return False

    # Generate resume
    print("\n2. Generating resume PDF...")
    output_path = "data/artifacts/test_resumes/john_doe_resume.pdf"

    result = creator.generate_resume(resume_data, output_path)

    if result["success"]:
        print(f"   ✅ PDF generated successfully!")
        print(f"   📄 Location: {result['pdf_path']}")
    else:
        print(f"   ❌ Failed: {result['error']}")
        return False

    print("\n" + "="*80)
    print("✅ Test completed successfully!")
    print("="*80)

    return True


def test_missing_fields():
    """Test validation with missing required fields."""

    print("\n" + "="*80)
    print("Testing Missing Fields Validation")
    print("="*80)

    # Data with missing required field
    incomplete_data = {
        "name": "Jane Smith",
        # missing 'title'
        "github": "https://github.com/janesmith",
        "linkedin": "https://linkedin.com/in/janesmith",
        # missing other required fields
    }

    creator = ResumeCreator("format1")
    result = creator.generate_resume(incomplete_data, "data/artifacts/test_resumes/test.pdf")

    print(f"\nValidation result:")
    print(f"  Success: {result['success']}")
    print(f"  Error: {result['error']}")

    if not result["success"] and "Missing required fields" in result["error"]:
        print("\n✅ Validation working correctly!")
    else:
        print("\n❌ Validation failed to catch missing fields")


if __name__ == "__main__":
    print("\n")
    print("╔" + "="*78 + "╗")
    print("║" + " "*20 + "RESUME CREATOR TEST SUITE" + " "*33 + "║")
    print("╚" + "="*78 + "╝")
    print("\n")

    # Test 1: Full resume generation
    test_resume_generation()

    # Test 2: Missing fields validation
    test_missing_fields()

    print("\n🎉 All tests completed!\n")
