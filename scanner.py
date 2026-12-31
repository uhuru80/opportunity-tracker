"""
scanner.py — Smart Google Search Scanner for Water Resources Engineering
Internships & Graduate Trainee Adverts (Uganda)

Upgrades in this version:
- Includes LinkedIn + key Ugandan water/engineering portals (6 queries/day)
- Filters out non-advert junk pages
- Auto-removes expired adverts older than 14 days
- Tags each advert with a clean source label (LinkedIn, NWSC, MWE, UNRA, ERA, etc.)
- Saves newly found adverts in latest_scan_summary.json for optional email alerts
"""

import json
import os
import re
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

SERPAPI_KEY = os.environ.get("SERPAPI_KEY", "").strip()
OUTPUT_FILE = Path("adverts.json")
SUMMARY_FILE = Path("latest_scan_summary.json")
KEEP_EXPIRED_DAYS = 14

SEARCH_QUERIES = [
    '"Water Resources Engineering" OR "hydrology" OR "hydropower" internship Uganda 2027',
    '"graduate trainee" ("water" OR "civil" OR "environmental") engineering Uganda 2026 OR 2027',
    'site:linkedin.com/jobs ("water engineering" OR "hydrology" OR "WASH" OR "irrigation") Uganda',
    'site:linkedin.com/jobs ("internship" OR "graduate trainee") engineering Uganda',
    '("WASH" OR "irrigation" OR "drainage" OR "GIS") engineering internship Uganda apply',
    'site:nwsc.co.ug OR site:mwe.go.ug OR site:unra.go.ug OR site:era.or.ug internship OR "graduate trainee"',
]

ADVERT_CLUES = [
    "intern", "internship", "trainee", "graduate", "vacancy", "vacancies",
    "job", "jobs", "career", "careers", "apply", "application", "deadline",
    "closing date", "fellowship", "placement", "attachment", "opportunity",
]

PHYSICAL_KEYWORDS = [
    "hand deliver", "deliver physically", "physical submission",
    "hard copy", "hardcopy", "drop off", "p.o. box", "sealed envelope",
]

EMAIL_KEYWORDS = [
    "send your application to", "email your cv", "apply via email", "submit via email",
]

ONLINE_KEYWORDS = [
    "apply online", "online application", "application portal",
    "submit online", "google form", "forms.gle", "linkedin.com/jobs",
]

MONTH_MAP = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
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
    if "linkedin.com" in url.lower():
        # LinkedIn blocks automated page scraping, so rely on Google's snippet
        return ""
    try:
        headers = {"User-Agent": "Mozilla/5.0 (compatible; OpportunityScanner/2.0)"}
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code != 200 or "text/html" not in resp.headers.get("Content-Type", ""):
            return ""
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        return " ".join(soup.get_text(" ").split())[:15000]
    except Exception:
        return ""


def is_likely_advert(title: str, snippet: str, url: str) -> bool:
    combined = f"{title} {snippet} {url}".lower()
    return any(clue in combined for clue in ADVERT_CLUES)


def detect_source(url: str) -> str:
    host = urlparse(url).netloc.lower().replace("www.", "")
    if "linkedin.com" in host:
        return "LinkedIn"
    if "nwsc.co.ug" in host:
        return "NWSC"
    if "mwe.go.ug" in host:
        return "MWE"
    if "unra.go.ug" in host:
        return "UNRA"
    if "era.or.ug" in host:
        return "ERA"
    return host.split(".")[0].capitalize() if host else "Web"


def detect_application_mode(text: str, url: str) -> str:
    if "linkedin.com/jobs" in url.lower():
        return "Online"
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
    patterns = [
        r"\b(202[6-9])-(\d{2})-(\d{2})\b",
        r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(202[6-9])\b",
        r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(202[6-9])\b",
    ]
    found_dates = []

    for m in re.finditer(patterns[0], text):
        try:
            found_dates.append(date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
        except ValueError:
            pass

    for m in re.finditer(patterns[1], text, flags=re.IGNORECASE):
        try:
            found_dates.append(date(int(m.group(3)), MONTH_MAP[m.group(2).lower()], int(m.group(1))))
        except (ValueError, KeyError):
            pass

    for m in re.finditer(patterns[2], text, flags=re.IGNORECASE):
        try:
            found_dates.append(date(int(m.group(3)), MONTH_MAP[m.group(1).lower()], int(m.group(2))))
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
    today = date.today()
    today_str = datetime.utcnow().strftime("%Y-%m-%d")
    cutoff = today - timedelta(days=KEEP_EXPIRED_DAYS)

    new_items = []
    skipped_junk = 0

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
                # Refresh source & validity label on already-saved adverts
                existing[link]["source"] = existing[link].get("source") or detect_source(link)
                existing[link]["validity"] = check_validity(existing[link].get("deadline") or None)
                continue

            if not is_likely_advert(title, snippet, link):
                skipped_junk += 1
                continue

            page_text = fetch_page_text(link)
            combined_text = f"{title} {snippet} {page_text}"
            deadline = extract_deadline(combined_text)
            validity = check_validity(deadline)
            app_mode = detect_application_mode(combined_text, link)
            source = detect_source(link)

            item = {
                "id": abs(hash(link)) % (10 ** 12),
                "title": title,
                "organization": r.get("source") or guess_organization(link),
                "source": source,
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
            existing[link] = item
            new_items.append(item)

    # Auto-clean expired adverts older than KEEP_EXPIRED_DAYS
    cleaned = []
    removed_expired = 0
    for item in existing.values():
        d_str = item.get("deadline") or ""
        if d_str:
            try:
                d = date.fromisoformat(d_str)
                if d < cutoff:
                    removed_expired += 1
                    continue
                item["validity"] = "Valid" if d >= today else "Expired"
            except ValueError:
                pass
        if not item.get("source"):
            item["source"] = detect_source(item.get("link", ""))
        cleaned.append(item)

    # Identify adverts closing in the next 3 days for email alerts
    closing_soon = []
    for item in cleaned:
        d_str = item.get("deadline") or ""
        if d_str:
            try:
                days_left = (date.fromisoformat(d_str) - today).days
                if 0 <= days_left <= 3:
                    closing_soon.append({**item, "daysLeft": days_left})
            except ValueError:
                pass

    OUTPUT_FILE.write_text(json.dumps(cleaned, indent=2, ensure_ascii=False), encoding="utf-8")
    SUMMARY_FILE.write_text(
        json.dumps(
            {
                "date": today_str,
                "total": len(cleaned),
                "newCount": len(new_items),
                "newAdverts": [
                    {"title": i["title"], "source": i["source"], "deadline": i["deadline"], "link": i["link"]}
                    for i in new_items
                ],
                "closingSoon": [
                    {"title": i["title"], "source": i["source"], "daysLeft": i["daysLeft"], "deadline": i["deadline"], "link": i["link"]}
                    for i in closing_soon
                ],
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print(
        f"Done! Saved {len(cleaned)} adverts ({len(new_items)} new, "
        f"{skipped_junk} skipped as non-adverts, {removed_expired} old expired removed)."
    )


if __name__ == "__main__":
    main()
