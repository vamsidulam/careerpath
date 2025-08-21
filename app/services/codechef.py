from typing import Optional
import re
import httpx
from bs4 import BeautifulSoup, Tag

from ..schemas import CodeChefStats
from ..validators import parse_codechef_handle_from_url


INT_RE = re.compile(r"(\d+)")
NUMBER_WITH_COMMAS_RE = re.compile(r"(\d{1,3}(?:,\d{3})*|\d+)")


def _parse_int(text: str) -> Optional[int]:
    if not text:
        return None
    m = NUMBER_WITH_COMMAS_RE.search(text)
    if not m:
        return None
    try:
        return int(m.group(1).replace(",", ""))
    except ValueError:
        return None


def _extract_int_near_text(soup: BeautifulSoup, label_keywords: list[str]) -> Optional[int]:
    text = soup.get_text(" ", strip=True)
    for kw in label_keywords:
        m = re.search(rf"{re.escape(kw)}\D*(\d+)", text, flags=re.IGNORECASE)
        if m:
            return int(m.group(1))
    return None


def _extract_text_by_class(soup: BeautifulSoup, class_names: list[str]) -> Optional[str]:
    for cls in class_names:
        el = soup.select_one(f".{cls}")
        if el and el.get_text(strip=True):
            return el.get_text(strip=True)
    return None


def _extract_rank_by_label(soup: BeautifulSoup, labels: list[str]) -> Optional[int]:
    selectors = [
        "span.global-rank", "small.global-rank", "li.global-rank strong",
        "span.country-rank", "small.country-rank", "li.country-rank strong",
        "div.rating-ranks span strong",
    ]
    for sel in selectors:
        el = soup.select_one(sel)
        if el and el.get_text(strip=True):
            val = _parse_int(el.get_text(" ", strip=True))
            if val is not None:
                return val

    pattern = re.compile("|".join([re.escape(l) for l in labels]), re.IGNORECASE)
    for label_node in soup.find_all(string=pattern):
        parent: Optional[Tag] = label_node.parent
        if isinstance(parent, Tag):
            val = _parse_int(parent.get_text(" ", strip=True))
            if val is not None:
                return val
            for sub in parent.find_all(["strong", "b", "span", "div"], limit=5):
                val = _parse_int(sub.get_text(" ", strip=True))
                if val is not None:
                    return val
            sib = parent.next_sibling
            hops = 0
            while sib is not None and hops < 5:
                if isinstance(sib, Tag):
                    val = _parse_int(sib.get_text(" ", strip=True))
                    if val is not None:
                        return val
                sib = sib.next_sibling
                hops += 1
        grand = parent.parent if isinstance(parent, Tag) else None
        if isinstance(grand, Tag):
            val = _parse_int(grand.get_text(" ", strip=True))
            if val is not None:
                return val
            for sub in grand.find_all(["strong", "b", "span", "div"], limit=8):
                val = _parse_int(sub.get_text(" ", strip=True))
                if val is not None:
                    return val

    page_text = soup.get_text(" ", strip=True)
    for kw in labels:
        m = re.search(rf"{re.escape(kw)}(.{{0,80}}?)((?:\d{{1,3}}(?:,\d{{3}})*|\d+))", page_text, flags=re.IGNORECASE)
        if m:
            return _parse_int(m.group(2))
    return None


def _extract_ranks_scoped(soup: BeautifulSoup) -> tuple[Optional[int], Optional[int]]:
    containers = soup.select(
        ".rating-ranks, ul.rating-ranks, div.rating-ranks, section.rating-ranks, .rating-header, .rating-data"
    )
    for cont in containers:
        text = cont.get_text(" ", strip=True)
        if not text:
            continue
        mg = re.search(r"Global\s*Rank\s*[#:]?\s*([\d,]+)", text, re.IGNORECASE)
        g = _parse_int(mg.group(1)) if mg else None
        mc = re.search(r"Country\s*Rank\s*[#:]?\s*([\d,]+)", text, re.IGNORECASE)
        c = _parse_int(mc.group(1)) if mc else None
        if g is not None or c is not None:
            return g, c
        for li in cont.find_all(["li", "span", "div"], recursive=True):
            li_text = li.get_text(" ", strip=True)
            if not li_text:
                continue
            mg = re.search(r"Global\s*Rank\s*[#:]?\s*([\d,]+)", li_text, re.IGNORECASE)
            if mg and _parse_int(mg.group(1)) is not None:
                g = _parse_int(mg.group(1))
            mc = re.search(r"Country\s*Rank\s*[#:]?\s*([\d,]+)", li_text, re.IGNORECASE)
            if mc and _parse_int(mc.group(1)) is not None:
                c = _parse_int(mc.group(1))
            if g is not None or c is not None:
                return g, c
    return None, None


async def fetch_codechef_stats(codechef_url: str, client: httpx.AsyncClient) -> Optional[CodeChefStats]:
    handle = parse_codechef_handle_from_url(codechef_url)
    try:
        resp = await client.get(
            codechef_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://www.codechef.com/",
            },
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
    except httpx.HTTPError:
        return None

    soup = BeautifulSoup(resp.text, "lxml")

    rating = None
    highest = None
    stars = None

    rating_text = _extract_text_by_class(soup, ["rating-number", "rating" ])
    if rating_text:
        m = INT_RE.search(rating_text)
        if m:
            rating = int(m.group(1))

    stars = _extract_text_by_class(soup, ["rating-star", "star-marks"]) or None

    highest = _extract_int_near_text(soup, ["Highest Rating", "Highest rating"]) or highest

    global_rank, country_rank = _extract_ranks_scoped(soup)

    if global_rank is None:
        global_rank = _extract_rank_by_label(soup, ["Global Rank", "Global rank", "Global" ])
    if country_rank is None:
        country_rank = _extract_rank_by_label(soup, ["Country Rank", "Country rank", "Country" ])

    solved = _extract_int_near_text(soup, ["Fully Solved", "Problems Solved", "Solved"])

    cert_links = []
    for a in soup.find_all("a", href=True):
        t = (a.get_text(" ", strip=True) or "") + " " + a["href"]
        if re.search(r"cert(ificate)?", t, flags=re.IGNORECASE):
            cert_links.append(a["href"])

    return CodeChefStats(
        handle=handle,
        rating=rating,
        stars=stars,
        highest_rating=highest,
        global_rank=global_rank,
        country_rank=country_rank,
        solved_count=solved,
        certificates=cert_links,
    )
