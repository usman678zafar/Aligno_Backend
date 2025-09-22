# Resume data models
from beanie import Document
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List

class EducationItem(BaseModel):
    degree: Optional[str] = None
    institution: Optional[str] = None
    year: Optional[str] = None
    details: Optional[str] = None

class ExperienceItem(BaseModel):
    title: Optional[str] = None
    company: Optional[str] = None
    duration: Optional[str] = None
    description: Optional[str] = None

class ResumeData(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    skills: List[str] = []
    experience: List[ExperienceItem] = []  # Now properly typed
    education: List[EducationItem] = []    # Now properly typed
    summary: Optional[str] = None

class Resume(Document):
    user_id: Optional[str] = None
    filename: str
    raw_text: str
    parsed_data: ResumeData
    upload_date: datetime = Field(default_factory=datetime.utcnow)
    file_type: str  # 'pdf' or 'docx'

    class Settings:
        name = "resumes"
