import asyncio
import aiohttp
import json
from pathlib import Path

async def test_resume_analyzer():
    base_url = "http://localhost:8000"
    
    # Sample resume text for testing
    sample_resume = """
    John Doe
    john.doe@email.com | (555) 123-4567
    
    SUMMARY
    Experienced Full Stack Developer with 5 years of experience in Python, FastAPI, React, 
    and MongoDB. Strong background in building scalable web applications and RESTful APIs.
    
    SKILLS
    - Programming: Python, JavaScript, TypeScript
    - Backend: FastAPI, Django, Node.js
    - Frontend: React, Vue.js, HTML5, CSS3
    - Databases: MongoDB, PostgreSQL, Redis
    - Cloud: AWS, Docker, Kubernetes
    
    EXPERIENCE
    Senior Developer at Tech Corp (2020-2023)
    - Developed RESTful APIs using FastAPI serving 10,000+ users
    - Implemented microservices architecture with Docker and Kubernetes
    - Reduced API response time by 40% through optimization
    
    EDUCATION
    Bachelor of Computer Science (2018)
    """
    
    # Save sample as PDF (you'll need to have a test PDF file)
    # For testing, create a simple test.pdf file with the above content
    
    job_description = """
    We are looking for a Full Stack Developer with experience in:
    - Python and FastAPI for backend development
    - React.js for frontend
    - MongoDB for database management
    - Docker and Kubernetes for deployment
    - AWS cloud services
    - Strong problem-solving skills
    - Experience with Agile methodology
    """
    
    async with aiohttp.ClientSession() as session:
        print("=" * 50)
        print("Testing Resume Analyzer API")
        print("=" * 50)
        
        # Test 1: Health Check
        print("\n1. Testing Health Check...")
        async with session.get(f"{base_url}/health") as resp:
            if resp.status == 200:
                print("✓ Health check passed")
            else:
                print(f"✗ Health check failed: {resp.status}")
        
        # Test 2: Upload Resume (you need a test.pdf file)
        print("\n2. Testing Resume Upload...")
        test_pdf_path = Path("test.pdf")
        
        if test_pdf_path.exists():
            with open(test_pdf_path, 'rb') as f:
                data = aiohttp.FormData()
                data.add_field('file',
                             f,
                             filename='test.pdf',
                             content_type='application/pdf')
                
                async with session.post(f"{base_url}/api/upload/resume", data=data) as resp:
                    if resp.status == 200:
                        result = await resp.json()
                        resume_id = result['resume_id']
                        print(f"✓ Resume uploaded successfully. ID: {resume_id}")
                        
                        # Test 3: Analyze Resume
                        print("\n3. Testing Resume Analysis...")
                        analyze_data = {
                            "resume_id": resume_id,
                            "job_description": job_description
                        }
                        
                        async with session.post(
                            f"{base_url}/api/analyze",
                            json=analyze_data
                        ) as analyze_resp:
                            if analyze_resp.status == 200:
                                analysis_result = await analyze_resp.json()
                                print(f"✓ Analysis completed")
                                print(f"  - Match Score: {analysis_result['match_score']}%")
                                print(f"  - ATS Passed: {analysis_result['ats_passed']}")
                                print(f"  - Analysis ID: {analysis_result['analysis_id']}")
                                
                                # Test 4: Get Full Analysis
                                print("\n4. Testing Get Analysis...")
                                analysis_id = analysis_result['analysis_id']
                                async with session.get(f"{base_url}/api/analysis/{analysis_id}") as get_resp:
                                    if get_resp.status == 200:
                                        full_analysis = await get_resp.json()
                                        print("✓ Retrieved full analysis")
                                        print(f"  - Keywords matched: {len(full_analysis['data']['match_analysis']['keyword_matches'])}")
                                        print(f"  - Missing keywords: {len(full_analysis['data']['match_analysis']['missing_keywords'])}")
                                    else:
                                        print(f"✗ Failed to get analysis: {get_resp.status}")
                                        print(await get_resp.text())
                            else:
                                print(f"✗ Analysis failed: {analyze_resp.status}")
                                print(await analyze_resp.text())
                    else:
                        print(f"✗ Upload failed: {resp.status}")
                        print(await resp.text())
        else:
            print("✗ test.pdf not found. Please create a test PDF file.")
            print("   You can use any PDF with text content for testing.")

if __name__ == "__main__":
    asyncio.run(test_resume_analyzer())
