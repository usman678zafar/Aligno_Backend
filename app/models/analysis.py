# Analysis result models
from beanie import Document
from pydantic import BaseModel, Field
from datetime import datetime
from typing import List, Dict, Optional

class MatchAnalysis(BaseModel):
    overall_score: float  # 0-100
    keyword_matches: List[str]
    missing_keywords: List[str]
    skill_gaps: List[str]
    strengths: List[str]
    weaknesses: List[str]

class ATSResult(BaseModel):
    score: float
    passed: bool
    issues: List[str]
    formatting_score: float
    keyword_density_score: float

class Suggestion(BaseModel):
    section: str
    original: str
    improved: str
    reason: str

class Analysis(Document):
    resume_id: str
    job_description: str
    match_analysis: MatchAnalysis
    ats_result: ATSResult
    suggestions: List[Suggestion]
    interview_questions: List[str]
    analysis_date: datetime = Field(default_factory=datetime.utcnow)
    
    class Settings:
        name = "analyses"
