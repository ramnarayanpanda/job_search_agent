"""
Resume Creator - Simple LaTeX Resume Generator

Generates PDF resumes from LaTeX templates with user data.
"""

import os
import yaml
import subprocess
import tempfile
import shutil
from pathlib import Path
from typing import Dict, Any, List


class ResumeCreator:
    """Simple resume creator using LaTeX templates."""

    def __init__(self, format_name: str = None):
        """
        Initialize Resume Creator.

        Args:
            format_name: Resume format to use (e.g., 'format1'). Uses default from config if None.
        """
        # Load config
        config_path = Path(__file__).parent.parent.parent / "config" / "resume_formats.yaml"
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)

        # Set format
        self.format_name = format_name or self.config['default_format']

        if self.format_name not in self.config['formats']:
            raise ValueError(f"Format '{self.format_name}' not found in config")

        self.format_config = self.config['formats'][self.format_name]

        # Get required fields and template path
        self.required_fields = self.format_config['required_fields']
        self.template_path = Path(__file__).parent.parent.parent / self.format_config['template_path']

        # Validate template exists
        if not self.template_path.exists():
            raise FileNotFoundError(f"Template not found: {self.template_path}")

    def generate_resume(self, resume_data: Dict[str, str], output_path: str) -> Dict[str, Any]:
        """
        Generate resume PDF from data.

        Args:
            resume_data: Dict with resume fields (keys match config required_fields)
            output_path: Path where PDF should be saved (e.g., 'data/artifacts/resume.pdf')

        Returns:
            Dict with:
                - success: bool
                - pdf_path: str (if successful)
                - error: str or None
        """
        # Validate required fields
        missing_fields = [field for field in self.required_fields if field not in resume_data]

        if missing_fields:
            return {
                "success": False,
                "pdf_path": None,
                "error": f"Missing required fields: {', '.join(missing_fields)}"
            }

        # Generate PDF
        try:
            pdf_path = self._pdf_generator(resume_data, output_path)
            return {
                "success": True,
                "pdf_path": pdf_path,
                "error": None
            }
        except Exception as e:
            return {
                "success": False,
                "pdf_path": None,
                "error": f"PDF generation failed: {str(e)}"
            }

    def _pdf_generator(self, resume_data: Dict[str, str], output_path: str) -> str:
        """
        Generate PDF from template and data.

        Args:
            resume_data: Resume data dict
            output_path: Output PDF path

        Returns:
            Path to generated PDF
        """
        # Load template
        with open(self.template_path, 'r', encoding='utf-8') as f:
            template_content = f.read()

        # Replace placeholders
        latex_content = template_content
        for field, value in resume_data.items():
            placeholder = f"{{{{{field.upper()}}}}}"
            # Handle optional fields - if empty, remove placeholder
            if value:
                latex_content = latex_content.replace(placeholder, value)
            else:
                latex_content = latex_content.replace(placeholder, "")

        # Create output directory if needed
        output_pdf_path = Path(output_path)
        output_pdf_path.parent.mkdir(parents=True, exist_ok=True)

        # Create temporary directory for compilation
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir_path = Path(temp_dir)

            # Save .tex file
            tex_filename = output_pdf_path.stem + ".tex"
            tex_path = temp_dir_path / tex_filename

            with open(tex_path, 'w', encoding='utf-8') as f:
                f.write(latex_content)

            # Copy PlushCV.cls, fonts, and icons from template directory
            template_dir = self.template_path.parent

            # Copy PlushCV.cls
            plushcv_cls = template_dir / "PlushCV.cls"
            if plushcv_cls.exists():
                shutil.copy(plushcv_cls, temp_dir_path / "PlushCV.cls")

            # Copy fonts folder
            fonts_dir = template_dir / "fonts"
            if fonts_dir.exists():
                shutil.copytree(fonts_dir, temp_dir_path / "fonts")

            # Copy icons folder
            icons_dir = template_dir / "icons"
            if icons_dir.exists():
                shutil.copytree(icons_dir, temp_dir_path / "icons")

            # Compile with xelatex
            try:
                # Run xelatex twice (for references)
                for _ in range(2):
                    result = subprocess.run(
                        ["xelatex", "-interaction=nonstopmode", tex_filename],
                        cwd=temp_dir_path,
                        capture_output=True,
                        text=True,
                        timeout=30
                    )

                # Check if PDF was created
                pdf_temp_path = temp_dir_path / (output_pdf_path.stem + ".pdf")

                if not pdf_temp_path.exists():
                    # Try to extract error from log
                    log_path = temp_dir_path / (output_pdf_path.stem + ".log")
                    error_msg = "PDF compilation failed"
                    if log_path.exists():
                        with open(log_path, 'r', encoding='utf-8', errors='ignore') as log_file:
                            log_content = log_file.read()
                            # Look for error line
                            for line in log_content.split('\n'):
                                if line.startswith('!'):
                                    error_msg = line
                                    break
                    raise RuntimeError(error_msg)

                # Copy PDF to output location
                shutil.copy(pdf_temp_path, output_pdf_path)

                # Copy .tex file to output location (same folder as PDF)
                output_tex_path = output_pdf_path.with_suffix('.tex')
                shutil.copy(tex_path, output_tex_path)

                return str(output_pdf_path.absolute())

            except subprocess.TimeoutExpired:
                raise RuntimeError("XeLaTeX compilation timed out (30s)")
            except FileNotFoundError:
                raise RuntimeError("XeLaTeX not found. Please install TeX Live or MiKTeX with XeLaTeX support.")
