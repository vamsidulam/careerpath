from typing import List, Optional
import httpx

from ..config import get_settings
from ..schemas import GitHubRepo
from ..validators import parse_github_username_from_url


GITHUB_API_BASE = "https://api.github.com"


def _build_github_headers(token: Optional[str]) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "mentor-bot/1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


async def fetch_github_repos(github_url: str, client: httpx.AsyncClient, token_override: Optional[str] = None) -> List[GitHubRepo]:
    settings = get_settings()
    username = parse_github_username_from_url(github_url)
    headers = _build_github_headers(token_override or settings.github_token)

    repos_resp = await client.get(
        f"{GITHUB_API_BASE}/users/{username}/repos",
        params={"per_page": 100, "type": "owner", "sort": "updated", "direction": "desc"},
        headers=headers,
        timeout=settings.request_timeout_seconds,
    )
    repos_resp.raise_for_status()
    repos = repos_resp.json()

    results: List[GitHubRepo] = []
    for r in repos:
        topics = r.get("topics") or []
        repo = GitHubRepo(
            name=r.get("name"),
            description=r.get("description"),
            html_url=r.get("html_url"),
            live_link=(r.get("homepage") or None),
            stargazers_count=int(r.get("stargazers_count") or 0),
            forks_count=int(r.get("forks_count") or 0),
            language=r.get("language") or None,
            topics=topics,
        )
        results.append(repo)

    return results
