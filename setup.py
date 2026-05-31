"""Setup script for job search agent."""

from setuptools import setup, find_packages
from setuptools.command.develop import develop
from setuptools.command.install import install
from pathlib import Path


def create_data_folders():
    """Create data folders after installation."""
    # Use project data directory instead of home directory for development
    base_dir = Path(__file__).parent / "data"

    folders = [
        base_dir / "sqlite",
        base_dir / "chromadb",
        base_dir / "user_uploads",
        base_dir / "artifacts"
    ]

    for folder in folders:
        folder.mkdir(parents=True, exist_ok=True)
        print(f"Created folder: {folder}")


class PostDevelopCommand(develop):
    """Post-installation for development mode."""

    def run(self):
        develop.run(self)
        create_data_folders()


class PostInstallCommand(install):
    """Post-installation for installation mode."""

    def run(self):
        install.run(self)
        create_data_folders()


setup(
    name="job-search-agent",
    version="0.1.0",
    description="Multi-agent job search assistant using LangGraph",
    author="Ram Narayan Panda",
    packages=find_packages(),
    install_requires=[
        "langchain-core==0.3.78",
        "langchain-openai==0.2.0",
        "openai==1.50.0",
        "pydantic==2.9.0",
        "python-dotenv==1.0.1",
        "pyyaml==6.0.2",
        "requests==2.32.4",
        "chromadb==0.4.24",
        "tiktoken==0.7.0",
        "bcrypt==4.2.0",
        "pytest==8.3.0",
        "pdfplumber==0.10.3",
        "python-docx==1.1.0"
    ],
    cmdclass={
        'develop': PostDevelopCommand,
        'install': PostInstallCommand,
    },
    python_requires=">=3.8",
)
