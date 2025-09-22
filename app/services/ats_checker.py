from typing import Dict, List
import re

class ATSChecker:
    @staticmethod
    def check_ats_compatibility(resume_text: str, job_keywords: List[str]) -> Dict:
        """Basic ATS compatibility check"""
        
        issues = []
        formatting_score = 100
        
        # Check for problematic characters
        if len(re.findall(r'[^\x00-\x7F]+', resume_text)) > 10:
            issues.append("Contains special characters that may not parse")
            formatting_score -= 20
        
        # Check for complex formatting
        if resume_text.count('|') > 20 or resume_text.count('│') > 10:
            issues.append("Complex table formatting detected")
            formatting_score -= 15
        
        # Check keyword density
        text_lower = resume_text.lower()
        matched_keywords = sum(1 for kw in job_keywords if kw.lower() in text_lower)
        keyword_density_score = (matched_keywords / max(len(job_keywords), 1)) * 100
        
        if keyword_density_score < 40:
            issues.append("Low keyword match - missing important terms")
        
        # Check resume length
        word_count = len(resume_text.split())
        if word_count < 200:
            issues.append("Resume too short - add more detail")
            formatting_score -= 10
        elif word_count > 1500:
            issues.append("Resume too long - consider condensing")
            formatting_score -= 5
        
        # Calculate overall score
        overall_score = (formatting_score * 0.4 + keyword_density_score * 0.6)
        
        return {
            "score": round(overall_score, 1),
            "passed": overall_score >= 70,
            "issues": issues,
            "formatting_score": formatting_score,
            "keyword_density_score": round(keyword_density_score, 1)
        }
    
    @staticmethod
    def get_default_ats_result() -> Dict:
        """Return default ATS result if check fails"""
        return {
            "score": 50.0,
            "passed": False,
            "issues": ["Unable to perform ATS check"],
            "formatting_score": 70,
            "keyword_density_score": 50.0
        }
