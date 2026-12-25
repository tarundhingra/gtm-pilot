"""Public website content extraction using requests and BeautifulSoup."""

from typing import Dict
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

DEFAULT_TIMEOUT = 8
MAX_TEXT_CHARS = 5000
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


def normalize_url(url: str) -> str:
    """Ensure a URL has an http/https scheme; return empty string if invalid."""
    raw = (url or "").strip()
    if not raw:
        return ""
    if not raw.startswith(("http://", "https://")):
        raw = f"https://{raw}"
    parsed = urlparse(raw)
    if not parsed.netloc or "." not in parsed.netloc:
        return ""
    return raw


def fetch_website_content(url: str, timeout: int = DEFAULT_TIMEOUT) -> Dict[str, str]:
    """
    Fetch and extract clean text from a public website URL.

    Returns a dictionary with:
        - status: 'success' | 'unavailable' | 'invalid_url' | 'not_provided'
        - source_url: normalized URL
        - title: page title if found
        - meta_description: meta description if found
        - text_excerpt: cleaned body text up to MAX_TEXT_CHARS
        - error: human-readable reason if unavailable
    """
    if not (url or "").strip():
        return {
            "status": "not_provided",
            "source_url": "",
            "title": "",
            "meta_description": "",
            "text_excerpt": "",
            "error": "No website URL provided.",
        }

    normalized = normalize_url(url)
    if not normalized:
        return {
            "status": "invalid_url",
            "source_url": url.strip(),
            "title": "",
            "meta_description": "",
            "text_excerpt": "",
            "error": "Invalid website URL format.",
        }

    try:
        resp = requests.get(
            normalized,
            headers=HEADERS,
            timeout=timeout,
            allow_redirects=True,
        )
        resp.raise_for_status()
    except requests.Timeout:
        return {
            "status": "unavailable",
            "source_url": normalized,
            "title": "",
            "meta_description": "",
            "text_excerpt": "",
            "error": f"Website timed out after {timeout}s.",
        }
    except requests.RequestException as exc:
        return {
            "status": "unavailable",
            "source_url": normalized,
            "title": "",
            "meta_description": "",
            "text_excerpt": "",
            "error": f"Could not access website ({type(exc).__name__}).",
        }

    content_type = resp.headers.get("Content-Type", "").lower()
    if "text/html" not in content_type and "application/xhtml" not in content_type:
        return {
            "status": "unavailable",
            "source_url": resp.url or normalized,
            "title": "",
            "meta_description": "",
            "text_excerpt": "",
            "error": f"Non-HTML content type: {content_type or 'unknown'}.",
        }

    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "iframe"]):
        tag.decompose()

    title = soup.title.get_text(strip=True) if soup.title else ""
    meta_desc = ""
    meta_tag = soup.find("meta", attrs={"name": "description"}) or soup.find(
        "meta", attrs={"property": "og:description"}
    )
    if meta_tag and meta_tag.get("content"):
        meta_desc = str(meta_tag["content"]).strip()

    lines = [line.strip() for line in soup.get_text(separator="\n").splitlines()]
    cleaned_lines = [line for line in lines if len(line) > 2]
    excerpt = "\n".join(cleaned_lines)[:MAX_TEXT_CHARS]

    return {
        "status": "success" if excerpt or title or meta_desc else "unavailable",
        "source_url": resp.url or normalized,
        "title": title,
        "meta_description": meta_desc,
        "text_excerpt": excerpt,
        "error": "" if (excerpt or title or meta_desc) else "Website returned no readable text.",
    }
