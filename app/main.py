from typing import Optional
import asyncio

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .schemas import ExtractRequest, ExtractResponse, ResumeRequest, ResumeResponse, ResumeExtract, ResumeLinkRequest, UserUpsertRequest
from .services.github import fetch_github_repos
from .services.linkedin import fetch_linkedin_profile
from .services.codechef import fetch_codechef_stats
from .services.resume import resume_extractor
from .db import get_database, get_extracts_database
from .repositories import upsert_linkedin, upsert_github_repos, upsert_codechef, upsert_extract, upsert_resume, upsert_user
from .config import get_settings

app = FastAPI(title="Mentor Bot API", version="1.0.0")

# CORS for frontend dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:8081",
        "http://127.0.0.1:8081",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.post("/extract", response_model=ExtractResponse)
async def extract(request: ExtractRequest):
    settings = get_settings()
    
    async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
        tasks = []
        
        if request.linkedin_url:
            tasks.append(fetch_linkedin_profile(request.linkedin_url))
        else:
            tasks.append(asyncio.create_task(asyncio.sleep(0)))
            
        if request.github_url:
            tasks.append(fetch_github_repos(request.github_url, client))
        else:
            tasks.append(asyncio.create_task(asyncio.sleep(0)))
            
        if request.codechef_url:
            tasks.append(fetch_codechef_stats(request.codechef_url, client))
        else:
            tasks.append(asyncio.create_task(asyncio.sleep(0)))
        
        linkedin_res, github_res, codechef_res = await asyncio.gather(*tasks)
    
    # Store in MongoDB if configured
    database_status = "Data not stored in database"
    if settings.mongo_url:
        try:
            print(f"Attempting to store data in MongoDB...")
            print(f"LinkedIn data: {linkedin_res}")
            print(f"GitHub data: {github_res}")
            print(f"CodeChef data: {codechef_res}")
            
            await upsert_extract(
                linkedin_url=request.linkedin_url,
                github_url=request.github_url,
                codechef_url=request.codechef_url,
                linkedin_data=linkedin_res,
                github_data=github_res,
                codechef_data=codechef_res
            )
            database_status = "Data successfully posted to MongoDB database CareerMentor in Extracts collection"
            print("Data successfully stored in MongoDB")
        except Exception as e:
            database_status = f"❌ Error storing data in MongoDB: {e}"
            print(f"Error storing data in MongoDB: {e}")
            import traceback
            traceback.print_exc()
    
    return ExtractResponse(
        linkedin=linkedin_res,
        github_repos=github_res,
        codechef=codechef_res,
        message="Profile data extracted and processed successfully!",
        database_status=database_status
    )


@app.post("/extract-resume", response_model=ResumeResponse)
async def extract_resume(request: ResumeRequest):
    """Extract structured data from resume file (Drive link or base64) and store in MongoDB"""
    settings = get_settings()
    
    try:
        print(f"Attempting to extract resume data...")
        print(f"File type: {request.file_type}")
        print(f"Candidate name: {request.candidate_name}")
        print(f"Email: {request.email}")
        
        # Validate base64 content length only for raw base64 strings
        is_url = isinstance(request.resume_file, str) and (request.resume_file.startswith("http://") or request.resume_file.startswith("https://") or "drive.google.com" in request.resume_file)
        if not is_url:
            if len(request.resume_file) < 100:
                raise HTTPException(status_code=400, detail="Resume file content too short - may be truncated")
        
        # Extract resume data
        resume_data = await resume_extractor.extract_resume(
            resume_file=request.resume_file,
            file_type=request.file_type,
            candidate_name=request.candidate_name,
            email=request.email
        )
        
        # Store in MongoDB if configured
        database_status = "Data not stored in database"
        if settings.mongo_url:
            try:
                print(f"Attempting to store resume data in MongoDB...")
                await upsert_resume(
                    candidate_name=resume_data.get('candidate_name'),
                    email=resume_data.get('email'),
                    resume_data=resume_data
                )
                database_status = "Resume data successfully posted to MongoDB database CareerMentor in ResumeExtracts collection"
                print("Resume data successfully stored in MongoDB")
            except Exception as e:
                database_status = f"❌ Error storing resume data in MongoDB: {e}"
                print(f"Error storing resume data in MongoDB: {e}")
                import traceback
                traceback.print_exc()
        
        return ResumeResponse(
            resume_data=ResumeExtract(**resume_data),
            message="🎉 Resume data extracted and processed successfully!",
            database_status=database_status
        )
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error extracting resume: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error extracting resume: {e}")


@app.post("/extract-resume-link", response_model=ResumeResponse)
async def extract_resume_link(request: ResumeLinkRequest):
    """Extract structured data from a Google Drive link and store in MongoDB."""
    settings = get_settings()
    try:
        # Force file_type to pdf for Drive resumes unless proven otherwise
        resume_data = await resume_extractor.extract_resume(
            resume_file=request.drive_url,
            file_type='pdf',
            candidate_name=request.candidate_name,
            email=request.email
        )
        
        database_status = "Data not stored in database"
        if settings.mongo_url:
            try:
                await upsert_resume(
                    candidate_name=resume_data.get('candidate_name'),
                    email=resume_data.get('email'),
                    resume_data=resume_data
                )
                database_status = "Resume data successfully posted to MongoDB database CareerMentor in ResumeExtracts collection"
            except Exception as e:
                database_status = f"❌ Error storing resume data in MongoDB: {e}"
                import traceback
                traceback.print_exc()
        
        return ResumeResponse(
            resume_data=ResumeExtract(**resume_data),
            message="🎉 Resume data extracted and processed successfully!",
            database_status=database_status
        )
    except Exception as e:
        print(f"Error extracting from Drive link: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error extracting from Drive link: {e}")


@app.post("/users/upsert")
async def upsert_user_endpoint(request: UserUpsertRequest):
    try:
        await upsert_user(email=request.email, username=request.username)
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error upserting user: {e}")
