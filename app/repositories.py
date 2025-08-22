from typing import Any, Dict, List, Optional
from datetime import datetime

from motor.motor_asyncio import AsyncIOMotorDatabase
from .schemas import LinkedInProfile, GitHubRepo, CodeChefStats


async def upsert_linkedin(db: AsyncIOMotorDatabase, linkedin_url: str, profile: Dict[str, Any]) -> None:
    doc = {
        "linkedin_url": linkedin_url,
        "profile": profile,
        "updated_at": datetime.utcnow(),
    }
    await db["LinkedInProfiles"].update_one(
        {"linkedin_url": linkedin_url}, {"$set": doc}, upsert=True
    )


async def upsert_github_repos(db: AsyncIOMotorDatabase, github_url: str, repos: List[Dict[str, Any]]) -> None:
    doc = {
        "github_url": github_url,
        "repos": repos,
        "updated_at": datetime.utcnow(),
    }
    await db["GitHubRepos"].update_one(
        {"github_url": github_url}, {"$set": doc}, upsert=True
    )


async def upsert_codechef(db: AsyncIOMotorDatabase, codechef_url: str, stats: Dict[str, Any]) -> None:
    doc = {
        "codechef_url": codechef_url,
        "stats": stats,
        "updated_at": datetime.utcnow(),
    }
    await db["CodeChefProfiles"].update_one(
        {"codechef_url": codechef_url}, {"$set": doc}, upsert=True
    )


async def upsert_extract(
    linkedin_url: Optional[str],
    github_url: Optional[str], 
    codechef_url: Optional[str],
    linkedin_data: Optional[LinkedInProfile],
    github_data: Optional[List[GitHubRepo]],
    codechef_data: Optional[CodeChefStats]
) -> None:
    """Upsert all extracted data into unified extracts collection"""
    from .db import get_extracts_database
    
    db = get_extracts_database()
    
    # Create document key from URLs
    doc_key = {
        "linkedin_url": linkedin_url,
        "github_url": github_url,
        "codechef_url": codechef_url
    }
    
    # Remove None values
    doc_key = {k: v for k, v in doc_key.items() if v is not None}
    
    # Prepare data for storage
    data = {
        "linkedin": linkedin_data.model_dump() if linkedin_data and hasattr(linkedin_data, 'model_dump') else linkedin_data,
        "github_repos": [repo.model_dump() for repo in github_data] if github_data and isinstance(github_data, list) else github_data,
        "codechef": codechef_data.model_dump() if codechef_data and hasattr(codechef_data, 'model_dump') else codechef_data,
        "extracted_at": datetime.utcnow()
    }
    
    await db["Extracts"].update_one(
        doc_key,
        {"$set": data},
        upsert=True
    )


async def upsert_resume(
    candidate_name: Optional[str],
    email: Optional[str],
    resume_data: Dict[str, Any]
) -> None:
    """Upsert resume data into ResumeExtracts collection"""
    from .db import get_extracts_database
    
    db = get_extracts_database()
    
    # Create document key from candidate name and email
    doc_key = {
        "candidate_name": candidate_name,
        "email": email
    }
    
    # Remove None values
    doc_key = {k: v for k, v in doc_key.items() if v is not None}
    
    # If no key fields, use timestamp as key
    if not doc_key:
        doc_key = {"extracted_at": resume_data.get("extracted_at")}
    
    # Prepare data for storage
    data = {
        "resume_data": resume_data,
        "updated_at": datetime.utcnow()
    }
    
    await db["ResumeExtracts"].update_one(
        doc_key,
        {"$set": data},
        upsert=True
    )


async def upsert_user(email: str, username: str) -> None:
    """Upsert Clerk user info into Users collection"""
    from .db import get_extracts_database

    db = get_extracts_database()

    doc_key = {"email": email}
    data = {
        "email": email,
        "username": username,
        "updated_at": datetime.utcnow()
    }

    await db["Users"].update_one(
        doc_key,
        {"$set": data},
        upsert=True
    )