import os
from dataclasses import dataclass
from typing import Optional
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    github_token: Optional[str] = None
    proxycurl_api_key: Optional[str] = None
    leadmagic_api_key: Optional[str] = None
    request_timeout_seconds: int = 30
    mongo_url: Optional[str] = None
    mongo_db_name: str = "TWAIN"
    extracts_db_name: str = "career_mentor"


def get_settings() -> Settings:
    return Settings(
        github_token=os.getenv("GITHUB_TOKEN"),
        proxycurl_api_key=os.getenv("PROXYCURL_API_KEY"),
        leadmagic_api_key=os.getenv("LEADMAGIC_API_KEY"),
        request_timeout_seconds=int(os.getenv("REQUEST_TIMEOUT_SECONDS", "30")),
        mongo_url=os.getenv("MONGO_URL"),
        mongo_db_name=os.getenv("MONGO_DB_NAME", "TWAIN"),
        extracts_db_name=os.getenv("MONGO_EXTRACTS_DB_NAME", "career_mentor"),
    )
