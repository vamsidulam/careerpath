from typing import Any, Optional, List, Dict
from pydantic import BaseModel, Field, field_validator

from .validators import (
    parse_github_username_from_url,
    parse_linkedin_url,
    parse_codechef_handle_from_url,
)


class ExtractRequest(BaseModel):
    linkedin_url: Optional[str] = Field(default=None)
    github_url: Optional[str] = Field(default=None)
    codechef_url: Optional[str] = Field(default=None)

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
    linkedin: Optional[LinkedInProfile] = None
    github_repos: List[GitHubRepo] = []
    codechef: Optional[CodeChefStats] = None
