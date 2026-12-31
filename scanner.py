"""
scanner.py — Automated Google Search Scanner for Water Resources Engineering
Internships & Graduate Trainee Adverts (Uganda)

Note on Google Search API:
Google's older Custom Search JSON API is closed to new customers and shuts down
on January 1, 2027. This script uses SerpApi's Google Search endpoint instead,
which returns real Google results as JSON (free tier: 250 searches/month, no card).
"""

import json
import os
import re
from datetime import datetime, date
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

SERPAPI_KEY = os.environ.get("SERPAPI_KEY", "").strip()
OUTPUT_FILE = Path("adverts.json")

# Tailored Google queries (kept to 4 so daily runs stay within SerpApi's free tier:
# ~4 queries x 30 days = 120 searches/month < 250 free limit)
SEARCH_QUERIES = [
    '"Water Resources Engineering" OR "hydrology" OR "hydropower" internship Uganda 2027',
    '"graduate trainee" ("water" OR "civil" OR "environmental") engineering Uganda 2026 OR 2027',
    'site:linkedin.com/jobs ("water engineering" OR "hydrology" OR "WASH" OR "irrigation") Uganda',
    'site:linkedin.com/jobs ("internship" OR "graduate trainee") engineering Uganda',
    '("WASH" OR "irrigation" OR "drainage" OR "GIS") engineering internship Uganda apply',
    'site:nwsc.co.ug OR site:mwe.go.ug OR site:unra.go.ug OR site:era.or.ug internship OR "graduate trainee"',
]

PHYSICAL_KEYWORDS = [
    "hand deliver",
    "deliver physically",
    "physical submission",
    "hard copy",
    "hardcopy",
    "drop off",
    "p.o. box",
    "sealed envelope",
]

EMAIL_KEYWORDS = [
    "send your application to",
    "email your cv",
    "apply via email",
    "submit via email",
]

ONLINE_KEYWORDS = [
    "apply online",
    "online application",
    "application portal",
    "submit online",
    "google form",
    "forms.gle",
]

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


def load_existing() -> dict:
    if not OUTPUT_FILE.exists():
        return {}
    try:
        data = json.loads(OUTPUT_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return {item["link"]: item for item in data if item.get("link")}
    except Exception:
        pass
    return {}


def google_search_serpapi(query: str) -> list:
    url = "https://serpapi.com/search.json"
    params = {
        "engine": "google",
        "q": query,
        "gl": "ug",
        "hl": "en",
        "num": 8,
        "api_key": SERPAPI_KEY,
    }
    resp = requests.get(url, params=params, timeout=20)
    resp.raise_for_status()
    return resp.json().get("organic_results", [])


def fetch_page_text(url: str) -> str:
    try:
        headers = {"User-Agent": "Mozilla/5.0 (compatible; OpportunityScanner/1.0)"}
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code != 200 or "text/html" not in resp.headers.get("Content-Type", ""):
            return ""
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        return " ".join(soup.get_text(" ").split())[:15000]
    except Exception:
        return ""


def detect_application_mode(text: str) -> str:
    low = text.lower()
    has_physical = any(k in low for k in PHYSICAL_KEYWORDS)
    has_email = any(k in low for k in EMAIL_KEYWORDS)
    has_online = any(k in low for k in ONLINE_KEYWORDS)

    if has_physical and not has_online:
        return "Physical"
    if has_online:
        return "Online"
    if has_email:
        return "Email"
    if has_physical:
        return "Physical"
    return "Check Advert"


def detect_program_type(title: str, snippet: str) -> str:
    combined = f"{title} {snippet}".lower()
    if "graduate trainee" in combined or "trainee" in combined:
        return "Graduate Trainee"
    return "Internship"


def extract_deadline(text: str) -> Optional[str]:
    """Best-effort regex parser for common advert deadline formats."""
    patterns = [
        # e.g. 2027-01-31
        r"\b(202[6-9])-(\d{2})-(\d{2})\b",
        # e.g. 15 January 2027 or 15th Jan 2027
        r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(202[6-9])\b",
        # e.g. January 15, 2027
        r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(202[6-9])\b",
    ]

    found_dates = []

    for m in re.finditer(patterns[0], text):
        try:
            y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
            found_dates.append(date(y, mo, d))
        except ValueError:
            pass

    for m in re.finditer(patterns[1], text, flags=re.IGNORECASE):
        try:
            d = int(m.group(1))
            mo = MONTH_MAP[m.group(2).lower()]
            y = int(m.group(3))
            found_dates.append(date(y, mo, d))
        except (ValueError, KeyError):
            pass

    for m in re.finditer(patterns[2], text, flags=re.IGNORECASE):
        try:
            mo = MONTH_MAP[m.group(1).lower()]
            d = int(m.group(2))
            y = int(m.group(3))
            found_dates.append(date(y, mo, d))
        except (ValueError, KeyError):
            pass

    if not found_dates:
        return None

    today = date.today()
    upcoming = [d for d in found_dates if d >= today]
    chosen = min(upcoming) if upcoming else max(found_dates)
    return chosen.isoformat()


def check_validity(deadline_str: Optional[str]) -> str:
    if not deadline_str:
        return "Check Link"
    try:
        d = date.fromisoformat(deadline_str)
        return "Valid" if d >= date.today() else "Expired"
    except ValueError:
        return "Check Link"


def guess_organization(url: str) -> str:
    host = urlparse(url).netloc.lower().replace("www.", "")
    return host or "Web Advert"


def main():
    if not SERPAPI_KEY:
        raise SystemExit(
            "Missing SERPAPI_KEY environment variable. Add it in GitHub Secrets or your terminal."
        )

    existing = load_existing()
    today_str = datetime.utcnow().strftime("%Y-%m-%d")
    new_count = 0

    for query in SEARCH_QUERIES:
        print(f"Scanning Google for: {query}")
        try:
            results = google_search_serpapi(query)
        except Exception as exc:
            print(f"  Error querying SerpApi: {exc}")
            continue

        for r in results:
            link = (r.get("link") or "").strip()
            title = (r.get("title") or "").strip()
            snippet = (r.get("snippet") or "").strip()
            if not link or not title:
                continue

            if link in existing:
                continue

            page_text = fetch_page_text(link)
            combined_text = f"{title} {snippet} {page_text}"
            deadline = extract_deadline(combined_text)
            validity = check_validity(deadline)
            app_mode = detect_application_mode(combined_text)

            existing[link] = {
                "id": abs(hash(link)) % (10 ** 12),
                "title": title,
                "organization": r.get("source") or guess_organization(link),
                "type": detect_program_type(title, snippet),
                "focus": "Water / Engineering",
                "deadline": deadline or "",
                "validity": validity,
                "applicationMode": app_mode,
                "link": link,
                "notes": snippet,
                "checked": False,
                "applied": False,
                "foundDate": today_str,
                "checklist": {"cv": False, "coverLetter": False, "docs": False},
                "isSample": False,
            }
            new_count += 1

    items = list(existing.values())
    OUTPUT_FILE.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Done! Saved {len(items)} total adverts ({new_count} new) to {OUTPUT_FILE}.")


if __name__ == "__main__":
    main()
