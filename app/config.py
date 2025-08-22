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
    mongo_url: Optional[str] = "mongodb+srv://vamsidulam11:Am5TNeH6YRnGuvLR@cluster0.4kq3vjn.mongodb.net/CareerMentor?retryWrites=true&w=majority&appName=Cluster0"
    mongo_db_name: str = "CareerMentor"
    extracts_db_name: str = "CareerMentor"


def get_settings() -> Settings:
    return Settings(
        github_token=os.getenv("GITHUB_TOKEN"),
        proxycurl_api_key=os.getenv("PROXYCURL_API_KEY"),
        leadmagic_api_key=os.getenv("LEADMAGIC_API_KEY"),
        request_timeout_seconds=int(os.getenv("REQUEST_TIMEOUT_SECONDS", "30")),
        mongo_url=os.getenv("MONGO_URL") or "mongodb+srv://vamsidulam11:Am5TNeH6YRnGuvLR@cluster0.4kq3vjn.mongodb.net/CareerMentor?retryWrites=true&w=majority&appName=Cluster0",
        mongo_db_name=os.getenv("MONGO_DB_NAME", "CareerMentor"),
        extracts_db_name=os.getenv("MONGO_EXTRACTS_DB_NAME", "CareerMentor"),
    )
