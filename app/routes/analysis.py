from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from bson import ObjectId
from app.services.ai_analyzer import AIAnalyzer
from app.services.ats_checker import ATSChecker
from app.services.cache import CacheService
from app.models.resume import Resume
from app.models.analysis import Analysis, MatchAnalysis, ATSResult, Suggestion
from typing import Dict, Optional, List
import logging
import asyncio
import json

router = APIRouter(prefix="/api", tags=["analysis"])
logger = logging.getLogger(__name__)

# Initialize cache service
cache_service = CacheService()

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await connection.send_text(message)

manager = ConnectionManager()

class AnalyzeRequest(BaseModel):
    resume_id: str
    job_description: str
    use_cache: bool = True

@router.websocket("/ws/analysis")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Keep connection alive
    except WebSocketDisconnect:
        manager.disconnect(websocket)

@router.post("/analyze")
async def analyze_resume(request: AnalyzeRequest) -> Dict:
    """Perform comprehensive resume analysis with parallel processing"""
    
    # Send progress update
    await manager.broadcast(json.dumps({
        "stage": "Starting Analysis",
        "percentage": 0,
        "message": "Fetching resume data..."
    }))
    
    # Fetch resume
    try:
        resume = await Resume.get(request.resume_id)
        if not resume:
            from beanie import PydanticObjectId
            resume_obj_id = PydanticObjectId(request.resume_id)
            resume = await Resume.get(resume_obj_id)
    except Exception as e:
        logger.error(f"Error fetching resume: {str(e)}")
        raise HTTPException(404, f"Resume not found with ID: {request.resume_id}")
    
    if not resume:
        raise HTTPException(404, "Resume not found")
    
    # Check cache if enabled
    if request.use_cache:
        cache_key = cache_service.get_cache_key(resume.raw_text, request.job_description)
        cached_result = await cache_service.get_cached_analysis(cache_key)
        if cached_result:
            logger.info("Returning cached analysis result")
            await manager.broadcast(json.dumps({
                "stage": "Complete",
                "percentage": 100,
                "message": "Analysis retrieved from cache"
            }))
            return cached_result
    
    # Initialize AI analyzer
    analyzer = AIAnalyzer()
    
    # Send progress update
    await manager.broadcast(json.dumps({
        "stage": "Parsing Resume",
        "percentage": 10,
        "message": "Extracting resume content..."
    }))
    
    try:
        # Parallel execution of AI tasks
        logger.info(f"Starting parallel AI analysis for resume: {resume.filename}")
        
        # Create all tasks
        tasks = []
        
        # Task 1: Match analysis
        match_task = asyncio.create_task(
            analyzer.analyze_resume_match(resume.raw_text, request.job_description)
        )
        tasks.append(("match", match_task))
        
        # Wait for match result first (needed for other analyses)
        await manager.broadcast(json.dumps({
            "stage": "Matching Keywords",
            "percentage": 30,
            "message": "Analyzing job requirements match..."
        }))
        
        match_result = await match_task
        
        # Extract keywords for ATS check
        job_keywords = match_result.get("keyword_matches", []) + \
                      match_result.get("missing_keywords", [])
        
        # Now create parallel tasks for remaining analyses
        await manager.broadcast(json.dumps({
            "stage": "Generating Insights",
            "percentage": 50,
            "message": "Creating suggestions and questions..."
        }))
        
        # Task 2: Generate suggestions
        suggestions_task = asyncio.create_task(
            analyzer.generate_suggestions(resume.raw_text, match_result.get("weaknesses", []))
        )
        
        # Task 3: Generate interview questions
        interview_task = asyncio.create_task(
            analyzer.generate_interview_questions(resume.raw_text, request.job_description)
        )
        
        # Task 4: ATS check (can run in parallel)
        ats_checker = ATSChecker()
        ats_task = asyncio.create_task(
            asyncio.to_thread(
                ats_checker.check_ats_compatibility,
                resume.raw_text,
                job_keywords
            )
        )
        
        # Execute all remaining tasks concurrently
        results = await asyncio.gather(
            suggestions_task,
            interview_task,
            ats_task,
            return_exceptions=True
        )
        
        suggestions, interview_questions, ats_result = results
        
        # Handle any exceptions in results
        if isinstance(suggestions, Exception):
            logger.warning(f"Failed to generate suggestions: {str(suggestions)}")
            suggestions = []
        
        if isinstance(interview_questions, Exception):
            logger.warning(f"Failed to generate interview questions: {str(interview_questions)}")
            interview_questions = []
        
        if isinstance(ats_result, Exception):
            logger.warning(f"Failed ATS check: {str(ats_result)}")
            ats_result = ats_checker.get_default_ats_result()
        
        logger.info(f"All analyses complete for resume: {resume.filename}")
        
    except Exception as e:
        logger.error(f"AI Analysis Error: {str(e)}")
        raise HTTPException(500, f"AI analysis failed. Please try again. Error: {str(e)}")
    
    await manager.broadcast(json.dumps({
        "stage": "Saving Results",
        "percentage": 90,
        "message": "Finalizing analysis..."
    }))
    
    # Save analysis to database
    analysis = Analysis(
        resume_id=str(resume.id),
        job_description=request.job_description,
        match_analysis=MatchAnalysis(**match_result),
        ats_result=ATSResult(**ats_result),
        suggestions=[Suggestion(**s) for s in suggestions] if suggestions else [],
        interview_questions=interview_questions
    )
    await analysis.save()
    
    # Prepare response
    response_data = {
        "success": True,
        "analysis_id": str(analysis.id),
        "match_score": match_result.get("overall_score", 0),
        "ats_passed": ats_result["passed"],
        "summary": match_result.get("summary", "Analysis complete"),
        "processing_time": "optimized"
    }
    
    # Cache the result if caching is enabled
    if request.use_cache:
        await cache_service.cache_analysis(cache_key, response_data)
    
    await manager.broadcast(json.dumps({
        "stage": "Complete",
        "percentage": 100,
        "message": "Analysis complete!"
    }))
    
    return response_data

@router.get("/analysis/{analysis_id}")
async def get_analysis(analysis_id: str) -> Dict:
    """Retrieve full analysis results"""
    
    try:
        analysis = await Analysis.get(analysis_id)
        if not analysis:
            from beanie import PydanticObjectId
            analysis_obj_id = PydanticObjectId(analysis_id)
            analysis = await Analysis.get(analysis_obj_id)
    except Exception as e:
        logger.error(f"Error fetching analysis: {str(e)}")
        raise HTTPException(404, f"Analysis not found with ID: {analysis_id}")
    
    if not analysis:
        raise HTTPException(404, "Analysis not found")
    
    # Convert to dict and prepare radar chart data
    analysis_dict = analysis.dict(exclude={"id"})
    
    # Generate dynamic radar chart data based on actual analysis
    radar_data = generate_radar_data(analysis_dict)
    analysis_dict["radar_data"] = radar_data
    
    return {
        "success": True,
        "data": analysis_dict
    }

def generate_radar_data(analysis):
    """Generate dynamic radar chart data from analysis results"""
    
    # Calculate scores based on actual analysis data
    match_analysis = analysis.get("match_analysis", {})
    ats_result = analysis.get("ats_result", {})
    
    # Calculate keyword match percentage
    total_keywords = len(match_analysis.get("keyword_matches", [])) + len(match_analysis.get("missing_keywords", []))
    keyword_score = (len(match_analysis.get("keyword_matches", [])) / max(total_keywords, 1)) * 100 if total_keywords > 0 else 50
    
    # Calculate skill gap score
    skill_gaps = len(match_analysis.get("skill_gaps", []))
    skill_score = max(0, 100 - (skill_gaps * 15))
    
    # Use ATS scores
    formatting_score = ats_result.get("formatting_score", 70)
    
    # Calculate experience score based on match analysis
    overall_score = match_analysis.get("overall_score", 50)
    experience_score = min(100, overall_score * 1.1)
    
    # Generate dynamic radar chart data
    radar_data = [
        {
            "skill": "Technical Skills",
            "resume": skill_score,
            "required": 85
        },
        {
            "skill": "Experience",
            "resume": experience_score,
            "required": 80
        },
        {
            "skill": "Keywords",
            "resume": keyword_score,
            "required": 90
        },
        {
            "skill": "Formatting",
            "resume": formatting_score,
            "required": 85
        },
        {
            "skill": "ATS Score",
            "resume": ats_result.get("score", 50),
            "required": 75
        },
        {
            "skill": "Overall Match",
            "resume": overall_score,
            "required": 80
        }
    ]
    
    return radar_data
