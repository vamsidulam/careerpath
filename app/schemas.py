from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, field_validator

from .validators import (
    parse_github_username_from_url,
    parse_linkedin_url,
    parse_codechef_handle_from_url,
)


class ExtractRequest(BaseModel):
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    codechef_url: Optional[str] = None

    @field_validator("linkedin_url", mode="before")
    @classmethod
    def _validate_linkedin(cls, v: Any) -> Any:
        if v in (None, ""):
            return None
        return parse_linkedin_url(str(v))

    @field_validator("github_url", mode="before")
    @classmethod
    def _validate_github(cls, v: Any) -> Any:
        if v in (None, ""):
            return None
        username = parse_github_username_from_url(str(v))
        return f"https://github.com/{username}" if username else None

    @field_validator("codechef_url", mode="before")
    @classmethod
    def _validate_codechef(cls, v: Any) -> Any:
        if v in (None, ""):
            return None
        handle = parse_codechef_handle_from_url(str(v))
        return f"https://www.codechef.com/users/{handle}" if handle else None


class GitHubRepo(BaseModel):
    name: str
    description: Optional[str] = None
    html_url: str
    live_link: Optional[str] = None
    stargazers_count: int = 0
    forks_count: int = 0
    language: Optional[str] = None
    topics: List[str] = []


class LinkedInProfile(BaseModel):
    full_name: Optional[str] = None
    headline: Optional[str] = None
    bio: Optional[str] = None
    certifications: List[Dict] = []
    achievements: List[Dict] = []


class CodeChefStats(BaseModel):
    handle: str
    rating: Optional[int] = None
    stars: Optional[str] = None
    highest_rating: Optional[int] = None
    global_rank: Optional[int] = None
    country_rank: Optional[int] = None
    solved_count: Optional[int] = None
    certificates: List[str] = []


class ExtractResponse(BaseModel):
    linkedin: Optional[Dict[str, Any]] = None
    github_repos: Optional[List[GitHubRepo]] = None
    codechef: Optional[Dict[str, Any]] = None
    message: str = "Profile data extracted successfully"
    database_status: str = "Data not stored in database"


# New Resume Schemas
class ResumeRequest(BaseModel):
    resume_file: str = Field(description="Google Drive link or base64 encoded resume file content")
    file_type: str = Field(description="File type (pdf, docx, txt)")
    candidate_name: Optional[str] = Field(default=None, description="Candidate name if known")
    email: Optional[str] = Field(default=None, description="Candidate email if known")

class ResumeLinkRequest(BaseModel):
    drive_url: str = Field(description="Google Drive file link")
    candidate_name: Optional[str] = Field(default=None, description="Candidate name if known")
    email: Optional[str] = Field(default=None, description="Candidate email if known")

class ResumeExtract(BaseModel):
    candidate_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    summary: Optional[str] = None
    experience: List[Dict[str, Any]] = []
    education: List[Dict[str, Any]] = []
    skills: List[str] = []
    certifications: List[str] = []
    languages: List[str] = []
    projects: List[Dict[str, Any]] = []
    achievements: List[str] = []
    file_type: str
    extracted_at: str

class ResumeResponse(BaseModel):
    resume_data: ResumeExtract
    message: str = "Resume extracted successfully"
    database_status: str = "Data not stored in database"


# Users
class UserUpsertRequest(BaseModel):
    email: str
    username: str