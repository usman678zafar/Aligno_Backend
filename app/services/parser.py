# PDF/DOCX text extraction with OCR support
import PyPDF2
import pdfplumber
import fitz  # PyMuPDF
from pdf2image import convert_from_bytes
import pytesseract
from PIL import Image
from docx import Document as DocxDocument
from typing import Optional, List, Dict
import io
import logging
import tempfile
import os
import re

logger = logging.getLogger(__name__)

class ResumeParser:
    @staticmethod
    def extract_text_from_pdf(file_bytes: bytes) -> str:
        """Extract text from PDF using multiple methods including OCR"""
        text = ""
        
        # Method 1: Try PyMuPDF (fitz) first - often most reliable
        try:
            logger.info("Attempting PDF extraction with PyMuPDF...")
            pdf_document = fitz.open(stream=file_bytes, filetype="pdf")
            
            for page_num in range(pdf_document.page_count):
                page = pdf_document[page_num]
                page_text = page.get_text()
                if page_text:
                    text += page_text + "\n"
            
            pdf_document.close()
            
            if text.strip() and len(text.strip()) > 50:
                logger.info(f"Successfully extracted {len(text)} characters with PyMuPDF")
                return text.strip()
            else:
                logger.warning(f"PyMuPDF extracted only {len(text)} characters")
        except Exception as e:
            logger.warning(f"PyMuPDF extraction failed: {str(e)}")
        
        # Method 2: Try pdfplumber
        try:
            logger.info("Attempting PDF extraction with pdfplumber...")
            with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
            
            if text.strip() and len(text.strip()) > 50:
                logger.info(f"Successfully extracted {len(text)} characters with pdfplumber")
                return text.strip()
        except Exception as e:
            logger.warning(f"pdfplumber extraction failed: {str(e)}")
        
        # Method 3: Try PyPDF2
        try:
            logger.info("Attempting PDF extraction with PyPDF2...")
            pdf_reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
            
            for page_num, page in enumerate(pdf_reader.pages):
                try:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
                except Exception as e:
                    logger.warning(f"Failed to extract page {page_num}: {str(e)}")
            
            if text.strip() and len(text.strip()) > 50:
                logger.info(f"Successfully extracted {len(text)} characters with PyPDF2")
                return text.strip()
        except Exception as e:
            logger.warning(f"PyPDF2 extraction failed: {str(e)}")
        
        # Method 4: OCR as last resort (for image-based PDFs)
        logger.warning("Standard text extraction failed. Attempting OCR...")
        try:
            text = ResumeParser.extract_text_with_ocr(file_bytes)
            if text and len(text.strip()) > 50:
                logger.info(f"Successfully extracted {len(text)} characters with OCR")
                return text.strip()
        except Exception as e:
            logger.error(f"OCR extraction failed: {str(e)}")
        
        # If all methods fail
        logger.error(f"All extraction methods failed. Total text extracted: {len(text)} characters")
        return text.strip() if text else ""
    
    @staticmethod
    def extract_text_with_ocr(file_bytes: bytes) -> str:
        """Extract text from PDF using OCR (for scanned/image PDFs)"""
        text = ""
        
        try:
            # Check if Tesseract is installed
            tesseract_cmd = pytesseract.get_tesseract_version()
            logger.info(f"Using Tesseract version: {tesseract_cmd}")
        except Exception as e:
            logger.error(f"Tesseract not found. Please install Tesseract OCR: {str(e)}")
            # Provide installation instructions
            raise Exception(
                "OCR extraction requires Tesseract. Install it:\n"
                "Windows: Download from https://github.com/UB-Mannheim/tesseract/wiki\n"
                "Mac: brew install tesseract\n"
                "Linux: sudo apt-get install tesseract-ocr"
            )
        
        try:
            # Convert PDF to images
            logger.info("Converting PDF to images for OCR...")
            
            # Save bytes to temporary file (pdf2image requires file path or bytes)
            images = convert_from_bytes(file_bytes, dpi=200)
            
            logger.info(f"Converted PDF to {len(images)} images")
            
            # Extract text from each image using OCR
            for i, image in enumerate(images):
                logger.info(f"Processing page {i+1}/{len(images)} with OCR...")
                
                # Apply OCR to the image
                page_text = pytesseract.image_to_string(image, lang='eng')
                
                if page_text:
                    text += page_text + "\n"
                    logger.info(f"Extracted {len(page_text)} characters from page {i+1}")
            
            return text
            
        except Exception as e:
            logger.error(f"OCR processing failed: {str(e)}")
            raise

    @staticmethod
    def extract_text_from_docx(file_bytes: bytes) -> str:
        """Extract text from DOCX bytes"""
        try:
            doc = DocxDocument(io.BytesIO(file_bytes))
            paragraphs = []
            
            # Extract text from paragraphs
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    paragraphs.append(paragraph.text)
            
            # Also extract text from tables
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        if cell.text.strip() and cell.text not in paragraphs:
                            paragraphs.append(cell.text)
            
            text = "\n".join(paragraphs)
            logger.info(f"Successfully extracted {len(text)} characters from DOCX")
            return text.strip()
        except Exception as e:
            logger.error(f"DOCX extraction failed: {str(e)}")
            return ""

    @staticmethod
    def parse_resume_sections(text: str) -> dict:
        """Parse resume text into structured sections - returns properly formatted dictionaries"""
        import re
        
        sections = {
            "name": None,
            "email": None,
            "phone": None,
            "skills": [],
            "experience": [],  # Will be list of dicts
            "education": [],   # Will be list of dicts
            "summary": None
        }
        
        if not text:
            return sections

        # Extract email
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = re.findall(email_pattern, text)
        sections["email"] = emails[0] if emails else None

        # Extract phone (multiple formats)
        phone_patterns = [
            r'[\+]?[(]?[0-9]{1,3}[)]?[-\s\.]?[(]?[0-9]{1,4}[)]?[-\s\.]?[0-9]{1,4}[-\s\.]?[0-9]{1,9}',
            r'\+?[0-9]{10,14}',
            r'\d{3}[-\.\s]?\d{3}[-\.\s]?\d{4}',
        ]
        
        for pattern in phone_patterns:
            phones = re.findall(pattern, text)
            if phones:
                sections["phone"] = phones[0]
                break

        # Extract name from resume
        lines = text.split('\n')
        for line in lines[:10]:  # Check first 10 lines
            line = line.strip()
            # Look for name patterns (MUHAMMAD USMAN from your resume)
            if line and not any(char.isdigit() or char in '@.-+' for char in line):
                # Check if it's likely a name (2-4 words, all caps or title case)
                words = line.split()
                if 1 <= len(words) <= 4:
                    if line.isupper() or all(word[0].isupper() for word in words if word):
                        # Additional check - not a section header
                        if not any(header in line.lower() for header in ['experience', 'education', 'skills', 'contact']):
                            sections["name"] = line.title()
                            break

        # Extract skills
        common_skills = [
            'python', 'java', 'javascript', 'typescript', 'react', 'angular', 'vue',
            'node', 'nodejs', 'express', 'django', 'flask', 'fastapi',
            'sql', 'mysql', 'postgresql', 'mongodb', 'redis',
            'aws', 'azure', 'gcp', 'docker', 'kubernetes',
            'git', 'jenkins', 'ci/cd', 'agile', 'scrum',
            'html', 'css', 'sass', 'bootstrap', 'tailwind',
            'photoshop', 'illustrator', 'excel', 'word', 'teaching',
            'machine learning', 'data science', 'ai'
        ]
        
        text_lower = text.lower()
        sections["skills"] = [skill for skill in common_skills if skill in text_lower]

        # Parse EDUCATION section - return as list of dicts
        education_keywords = ['education', 'academic', 'qualification', 'degree', 'bachelor', 'master', 'phd']
        education_text = ""
        
        for keyword in education_keywords:
            pattern = rf'(?i)\b{keyword}\b'
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                start_pos = match.end()
                # Find next major section
                next_section_pattern = r'(?i)\b(experience|skills|projects|achievements|certifications|references)\b'
                next_match = re.search(next_section_pattern, text[start_pos:])
                
                if next_match:
                    education_text = text[start_pos:start_pos + next_match.start()]
                else:
                    education_text = text[start_pos:start_pos + 1000]  # Take next 1000 chars
                break
        
        if education_text:
            # Parse education entries
            edu_lines = education_text.strip().split('\n')
            current_edu = {}
            
            for line in edu_lines:
                line = line.strip()
                if not line:
                    if current_edu:
                        sections["education"].append(current_edu)
                        current_edu = {}
                    continue
                
                # Check for degree keywords
                if any(deg in line.lower() for deg in ['bachelor', 'master', 'phd', 'diploma', 'degree', 'intermediate', 'matriculation']):
                    if current_edu:
                        sections["education"].append(current_edu)
                    current_edu = {
                        "degree": line,
                        "institution": None,
                        "year": None,
                        "details": None
                    }
                # Check for year patterns
                elif re.search(r'\b(19|20)\d{2}\b', line):
                    if current_edu:
                        current_edu["year"] = line
                    else:
                        current_edu = {"degree": None, "institution": None, "year": line, "details": None}
                # Check for institution keywords
                elif any(inst in line.lower() for inst in ['university', 'college', 'school', 'institute']):
                    if current_edu:
                        current_edu["institution"] = line
                    else:
                        current_edu = {"degree": None, "institution": line, "year": None, "details": None}
                # Add as details
                elif current_edu:
                    if current_edu.get("details"):
                        current_edu["details"] += " " + line
                    else:
                        current_edu["details"] = line
            
            if current_edu:
                sections["education"].append(current_edu)

        # Parse EXPERIENCE section - return as list of dicts  
        experience_keywords = ['experience', 'employment', 'work history', 'professional experience']
        experience_text = ""
        
        for keyword in experience_keywords:
            pattern = rf'(?i)\b{keyword}\b'
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                start_pos = match.end()
                # Find next major section
                next_section_pattern = r'(?i)\b(education|skills|projects|achievements|certifications|references)\b'
                next_match = re.search(next_section_pattern, text[start_pos:])
                
                if next_match:
                    experience_text = text[start_pos:start_pos + next_match.start()]
                else:
                    experience_text = text[start_pos:start_pos + 1500]  # Take next 1500 chars
                break
        
        if experience_text:
            # Parse experience entries
            exp_lines = experience_text.strip().split('\n')
            current_exp = {}
            
            for line in exp_lines:
                line = line.strip()
                if not line:
                    if current_exp:
                        sections["experience"].append(current_exp)
                        current_exp = {}
                    continue
                
                # Check for job titles (usually in caps or contains common job keywords)
                if any(title in line.lower() for title in ['manager', 'developer', 'engineer', 'analyst', 'specialist', 'coordinator', 'administrator', 'designer', 'teaching', 'teacher', 'product', 'research']):
                    if current_exp:
                        sections["experience"].append(current_exp)
                    current_exp = {
                        "title": line,
                        "company": None,
                        "duration": None,
                        "description": None
                    }
                # Check for duration patterns (e.g., 2019-2020, Jan 2019 - Dec 2020)
                elif re.search(r'\b(19|20)\d{2}\s*[-–]\s*(19|20)\d{2}\b|\b(Present|Current)\b', line, re.IGNORECASE):
                    if current_exp:
                        current_exp["duration"] = line
                    else:
                        current_exp = {"title": None, "company": None, "duration": line, "description": None}
                # Add as description
                elif current_exp:
                    if current_exp.get("description"):
                        current_exp["description"] += " " + line
                    else:
                        current_exp["description"] = line
            
            if current_exp:
                sections["experience"].append(current_exp)

        # Extract summary if present
        summary_keywords = ['summary', 'objective', 'profile', 'about']
        for keyword in summary_keywords:
            pattern = rf'(?i)\b{keyword}\b'
            match = re.search(pattern, text)
            if match:
                start_pos = match.end()
                # Take next 200-500 characters as summary
                summary_text = text[start_pos:start_pos + 500].strip()
                # Stop at next section
                for section_keyword in ['experience', 'education', 'skills', 'contact']:
                    section_match = re.search(rf'(?i)\b{section_keyword}\b', summary_text)
                    if section_match:
                        summary_text = summary_text[:section_match.start()]
                        break
                sections["summary"] = summary_text.strip()[:500]
                break

        # Ensure we always return list of dicts for education and experience
        if not sections["education"]:
            sections["education"] = []
        if not sections["experience"]:
            sections["experience"] = []

        logger.info(f"Parsed sections: {len(sections['education'])} education, {len(sections['experience'])} experience")
        
        return sections
