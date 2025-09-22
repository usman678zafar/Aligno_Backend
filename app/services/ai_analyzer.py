# Gemini AI integration
import google.generativeai as genai
from app.config import settings
from typing import Dict, List
import json
import re
import logging
import asyncio

logger = logging.getLogger(__name__)

class AIAnalyzer:
    def __init__(self):
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self.model = genai.GenerativeModel('gemini-2.5-flash')
        
    async def analyze_resume_match(self, resume_text: str, job_description: str) -> Dict:
        """Analyze resume against job description using Gemini AI"""
        
        # Truncate texts if too long to avoid token limits
        resume_text = resume_text[:4000] if len(resume_text) > 4000 else resume_text
        job_description = job_description[:2000] if len(job_description) > 2000 else job_description
        
        prompt = f"""
        You are an expert ATS (Applicant Tracking System) and resume analyst. 
        Analyze this resume against the job description and provide a detailed, accurate assessment.
        
        RESUME TEXT:
        {resume_text}
        
        JOB DESCRIPTION:
        {job_description}
        
        Provide a thorough analysis in valid JSON format:
        {{
            "overall_score": <number between 0-100 based on actual match>,
            "keyword_matches": [<list of actual keywords found in both resume and job description>],
            "missing_keywords": [<list of important keywords from job description not in resume>],
            "skill_gaps": [<list of required skills the candidate appears to lack>],
            "strengths": [<list of candidate's strong points relevant to the job>],
            "weaknesses": [<list of areas where candidate doesn't meet requirements>],
            "summary": "<2-3 sentence summary of the match>"
        }}
        
        Be specific and accurate. Base scores on actual content matching.
        Respond with ONLY valid JSON, no additional text.
        """
        
        try:
            logger.info("Sending request to Gemini API...")
            response = self.model.generate_content(prompt)
            
            if not response.text:
                raise ValueError("Empty response from Gemini API")
                
            logger.info(f"Received response of length: {len(response.text)}")
            
            # Clean and parse the response
            result = self._parse_ai_response(response.text)
            
            # Validate the result has required fields
            required_fields = ["overall_score", "keyword_matches", "missing_keywords", "skill_gaps", "strengths", "weaknesses", "summary"]
            for field in required_fields:
                if field not in result:
                    logger.warning(f"Missing field '{field}' in AI response, adding default")
                    result[field] = self._get_default_value(field)
                    
            # Ensure overall_score is a number
            if not isinstance(result.get("overall_score"), (int, float)):
                result["overall_score"] = 50
                
            logger.info(f"Analysis complete with score: {result['overall_score']}")
            return result
            
        except Exception as e:
            logger.error(f"Error in AI analysis: {str(e)}")
            raise Exception(f"Failed to analyze resume: {str(e)}")
    
    def _parse_ai_response(self, response_text: str) -> Dict:
        """Parse and clean AI response to extract JSON"""
        
        try:
            # Try direct JSON parsing first
            return json.loads(response_text)
        except json.JSONDecodeError:
            logger.warning("Direct JSON parsing failed, attempting to extract JSON...")
            
            # Try to extract JSON from the response
            json_match = re.search(r'\{[\s\S]*\}', response_text)
            if json_match:
                try:
                    return json.loads(json_match.group())
                except json.JSONDecodeError:
                    pass
                    
            # If all parsing fails, raise an error
            raise ValueError("Could not parse AI response as JSON")
    
    def _get_default_value(self, field: str):
        """Get default value for a field"""
        defaults = {
            "overall_score": 50,
            "keyword_matches": [],
            "missing_keywords": [],
            "skill_gaps": [],
            "strengths": [],
            "weaknesses": [],
            "summary": "Analysis incomplete"
        }
        return defaults.get(field, None)
    
    async def generate_interview_questions(self, resume_text: str, job_description: str) -> List[str]:
        """Generate custom interview questions based on resume and job"""
        
        prompt = f"""
        Based on this resume and job description, generate 5 specific, relevant interview questions.
        Mix behavioral and technical questions that test the candidate's fit for this specific role.
        
        RESUME (first 1500 chars):
        {resume_text[:1500]}
        
        JOB DESCRIPTION (first 1000 chars):
        {job_description[:1000]}
        
        Generate exactly 5 questions. Return as a JSON array of strings.
        Example: ["Question 1?", "Question 2?", "Question 3?", "Question 4?", "Question 5?"]
        """
        
        try:
            response = self.model.generate_content(prompt)
            
            # Try to parse as JSON array
            try:
                questions = json.loads(response.text)
                if isinstance(questions, list) and len(questions) > 0:
                    return questions[:5]  # Return max 5 questions
            except json.JSONDecodeError:
                # Parse line by line if JSON fails
                lines = response.text.strip().split('\n')
                questions = []
                for line in lines:
                    # Clean up the line
                    cleaned = re.sub(r'^[\d\.\-\*\s]+', '', line).strip()
                    if len(cleaned) > 10 and '?' in cleaned:
                        questions.append(cleaned)
                if questions:
                    return questions[:5]
                    
        except Exception as e:
            logger.error(f"Error generating interview questions: {str(e)}")
            
        # Return generic questions as last resort
        return [
            "Tell me about your relevant experience for this position.",
            "What interests you most about this role?",
            "How do you handle challenging projects or deadlines?",
            "Describe a time you worked effectively in a team.",
            "What are your career goals for the next 3-5 years?"
        ]
    
    async def generate_suggestions(self, resume_text: str, weaknesses: List[str]) -> List[Dict]:
        """Generate improvement suggestions based on weaknesses"""
        
        if not weaknesses:
            return []
            
        prompt = f"""
        Provide specific improvement suggestions for these resume weaknesses:
        
        WEAKNESSES: {', '.join(weaknesses[:3])}
        
        RESUME EXCERPT: {resume_text[:800]}
        
        For each weakness, provide one specific suggestion in this JSON format:
        [
            {{
                "section": "Skills/Experience/Summary/etc",
                "original": "Current problematic text or missing element",
                "improved": "Suggested improvement with action verbs and metrics",
                "reason": "Why this change improves the resume"
            }}
        ]
        
        Provide 2-3 suggestions maximum. Return only valid JSON.
        """
        
        try:
            response = self.model.generate_content(prompt)
            suggestions = json.loads(response.text)
            if isinstance(suggestions, list):
                return suggestions[:3]  # Max 3 suggestions
        except Exception as e:
            logger.error(f"Error generating suggestions: {str(e)}")
            
        return []
