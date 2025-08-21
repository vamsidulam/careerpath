import httpx
from typing import Optional, Dict, Any
from bs4 import BeautifulSoup
import re

from ..config import get_settings
from ..schemas import LinkedInProfile


async def fetch_linkedin_profile(linkedin_url: str) -> Optional[LinkedInProfile]:
    """
    Fetch LinkedIn profile data using public page scraping
    """
    settings = get_settings()
    
    try:
        async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
            return await _scrape_linkedin_public_page(linkedin_url, client)
                
    except Exception as e:
        print(f"Error fetching LinkedIn profile: {e}")
        return None


async def _scrape_linkedin_public_page(linkedin_url: str, client: httpx.AsyncClient) -> Optional[LinkedInProfile]:
    """
    Scrape LinkedIn public page for basic profile information
    """
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        
        response = await client.get(linkedin_url, headers=headers, follow_redirects=True)
        
        if response.status_code >= 400:
            print(f"LinkedIn page not accessible: {response.status_code}")
            return None
            
        soup = BeautifulSoup(response.text, "lxml")
        
        # Extract basic profile information
        bio = None
        certifications = []
        achievements = []
        
        # Try to get headline/title
        headline_elem = soup.find("h1", class_="text-heading-xlarge") or soup.find("h1", class_="top-card-layout__title")
        if headline_elem:
            bio = headline_elem.get_text(strip=True)
        
        # Try to get summary/about
        summary_elem = soup.find("div", class_="pv-shared-text-with-see-more") or soup.find("section", {"id": "summary"})
        if summary_elem:
            summary_text = summary_elem.get_text(strip=True)
            if bio:
                bio = f"{bio}\n\n{summary_text}"
            else:
                bio = summary_text
        
        # Look for certifications in experience sections
        experience_sections = soup.find_all("section", class_="experience-section") or soup.find_all("section", {"id": "experience"})
        for section in experience_sections:
            for exp in section.find_all("li", class_="artdeco-list__item"):
                title_elem = exp.find("h3") or exp.find("span", class_="t-16")
                if title_elem:
                    title = title_elem.get_text(strip=True).lower()
                    if any(keyword in title for keyword in ["certified", "certification", "certificate"]):
                        company_elem = exp.find("p", class_="pv-entity__secondary-title") or exp.find("span", class_="t-14")
                        company = company_elem.get_text(strip=True) if company_elem else ""
                        certifications.append(f"{title_elem.get_text(strip=True)} - {company}")
        
        # Look for achievements in experience descriptions
        for section in experience_sections:
            for exp in section.find_all("li", class_="artdeco-list__item"):
                desc_elem = exp.find("div", class_="pv-entity__description") or exp.find("p", class_="pv-entity__description")
                if desc_elem:
                    description = desc_elem.get_text(strip=True)
                    achievement_indicators = ["achieved", "awarded", "recognized", "won", "received", "top", "best", "exceeded"]
                    if any(indicator in description.lower() for indicator in achievement_indicators):
                        achievements.append(description)
        
        # If we found any data, return the profile
        if bio or certifications or achievements:
            return LinkedInProfile(
                bio=bio,
                certifications=certifications if certifications else None,
                achievements=achievements if achievements else None
            )
        
        return None
        
    except Exception as e:
        print(f"Error scraping LinkedIn public page: {e}")
        return None
