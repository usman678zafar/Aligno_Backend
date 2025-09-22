from fastapi import APIRouter, UploadFile, File, HTTPException
from app.services.parser import ResumeParser
from app.models.resume import Resume, ResumeData
from typing import Dict
import traceback
import logging

router = APIRouter(prefix="/api/upload", tags=["upload"])
logger = logging.getLogger(__name__)

@router.post("/resume")
async def upload_resume(file: UploadFile = File(...)) -> Dict:
    """Upload and parse resume file"""
    
    logger.info(f"📄 Received file: {file.filename}")
    
    # Validate file type
    if not file.filename:
        raise HTTPException(400, "No filename provided")
    
    file_extension = file.filename.lower().split('.')[-1]
    if file_extension not in ['pdf', 'docx']:
        raise HTTPException(
            400, 
            f"Only PDF and DOCX files are supported. Received: .{file_extension}"
        )
    
    try:
        # Read file
        file_bytes = await file.read()
        
        if not file_bytes:
            raise HTTPException(400, "Empty file uploaded")
        
        logger.info(f"📊 File size: {len(file_bytes)} bytes")
        
        # Extract text
        parser = ResumeParser()
        
        if file_extension == 'pdf':
            text = parser.extract_text_from_pdf(file_bytes)
            file_type = 'pdf'
        else:
            text = parser.extract_text_from_docx(file_bytes)
            file_type = 'docx'
        
        # Log extraction results
        logger.info(f"📝 Extracted text length: {len(text) if text else 0} characters")
        if text:
            logger.debug(f"First 200 chars: {text[:200]}...")
        
        # Validate extracted text
        if not text or len(text.strip()) < 50:
            error_msg = (
                f"Could not extract sufficient text from the {file_type.upper()} file. "
                f"Extracted only {len(text) if text else 0} characters. "
                "Please ensure:\n"
                "1. The file contains readable text (not just images)\n"
                "2. The PDF is not password protected or corrupted\n"
                "3. For scanned documents, the text is OCR-processed\n"
                "Try saving the document in a different format or use 'Save as PDF' from your editor."
            )
            logger.error(error_msg)
            raise HTTPException(400, error_msg)
        
        # Parse sections
        parsed_data = parser.parse_resume_sections(text)
        logger.info(f"✅ Successfully parsed resume sections")
        
        # Save to database
        resume = Resume(
            filename=file.filename,
            raw_text=text,
            parsed_data=ResumeData(**parsed_data),
            file_type=file_type
        )
        await resume.save()
        
        logger.info(f"💾 Resume saved with ID: {str(resume.id)}")
        
        # Return the ID as string with parsed info
        return {
            "success": True,
            "resume_id": str(resume.id),
            "filename": file.filename,
            "parsed_data": parsed_data,
            "text_length": len(text),
            "extraction_info": {
                "name": parsed_data.get("name", "Not found"),
                "email": parsed_data.get("email", "Not found"),
                "skills_found": len(parsed_data.get("skills", [])),
                "text_preview": text[:200] + "..." if len(text) > 200 else text
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Upload Error: {str(e)}")
        traceback.print_exc()
        
        # Provide more specific error message
        if "PDF" in str(e):
            raise HTTPException(
                500, 
                "Failed to process PDF. The file may be corrupted or use an unsupported format. "
                "Try opening it in a PDF reader and using 'Save As' to create a new PDF."
            )
        else:
            raise HTTPException(500, f"Failed to process resume: {str(e)}")
