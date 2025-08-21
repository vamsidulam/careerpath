import re
from typing import Optional
from urllib.parse import urlparse


# Accept many linkedin host variants
_LINKEDIN_HOST_RE = re.compile(r"(^|\.)linkedin\.com$", re.IGNORECASE)

# Capture the slug directly after /in/, /pub/, or /profile/
_LINKEDIN_SLUG_RE = re.compile(r"/(in|pub|profile)/([^/?#]+)/?", re.IGNORECASE)

_GITHUB_ROOT_RE = re.compile(r"^https?://(www\.)?github\.com/([A-Za-z0-9-]+)/?", re.IGNORECASE)

_CODECHEF_USER_RE = re.compile(r"^https?://(www\.)?codechef\.com/users/([A-Za-z0-9_-]+)/?", re.IGNORECASE)


def parse_linkedin_url(url: str) -> str:
    url = url.strip()
    if not url.lower().startswith(("http://", "https://")):
        url = f"https://{url}"

    parsed = urlparse(url)
    netloc = parsed.netloc.split(":")[0].lower()
    if not _LINKEDIN_HOST_RE.search(netloc):
        raise ValueError("Invalid LinkedIn URL. Expected a linkedin.com profile URL.")

    # Normalize to www subdomain
    netloc = "www.linkedin.com"

    # Extract slug after /in|/pub|/profile
    m = _LINKEDIN_SLUG_RE.search(parsed.path)
    if not m:
        raise ValueError("Invalid LinkedIn profile URL. Expected linkedin.com/in/<handle>.")
    slug = m.group(2)

    normalized = f"https://{netloc}/in/{slug}"
    return normalized


def parse_github_username_from_url(url: str) -> Optional[str]:
    url = url.strip()
    if not url.lower().startswith(("http://", "https://")):
        url = f"https://{url}"
    m = _GITHUB_ROOT_RE.match(url)
    if not m:
        raise ValueError("Invalid GitHub URL. Expected github.com/<username>.")
    username = m.group(2)
    if username.lower() in {"orgs", "topics", "collections", "explore"}:
        raise ValueError("Provide a direct GitHub user URL like github.com/<username>.")
    return username


def parse_codechef_handle_from_url(url: str) -> Optional[str]:
    url = url.strip()
    if not url.lower().startswith(("http://", "https://")):
        url = f"https://{url}"
    m = _CODECHEF_USER_RE.match(url)
    if not m:
        raise ValueError("Invalid CodeChef URL. Expected codechef.com/users/<handle>.")
    return m.group(2)
