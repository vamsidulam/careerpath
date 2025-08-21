from typing import Optional
import asyncio

import httpx
from fastapi import FastAPI, HTTPException

from .schemas import ExtractRequest, ExtractResponse
from .services.github import fetch_github_repos
from .services.linkedin import fetch_linkedin_profile
from .services.codechef import fetch_codechef_stats
from .db import get_database, get_extracts_database
from .repositories import upsert_linkedin, upsert_github_repos, upsert_codechef, upsert_extract
from .config import get_settings

app = FastAPI(title="Mentor Bot API", version="1.0.0")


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
    if settings.mongo_url:
        try:
            await upsert_extract(
                linkedin_url=request.linkedin_url,
                github_url=request.github_url,
                codechef_url=request.codechef_url,
                linkedin_data=linkedin_res,
                github_data=github_res,
                codechef_data=codechef_res
            )
        except Exception as e:
            print(f"Error storing data in MongoDB: {e}")
    
    return ExtractResponse(
        linkedin=linkedin_res,
        github_repos=github_res,
        codechef=codechef_res
    )
