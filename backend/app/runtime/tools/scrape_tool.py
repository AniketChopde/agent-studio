import asyncio
import json
import logging
import re
import time
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.runtime.tools.http_tool import safe_http_request

logger = logging.getLogger("agent_studio.scrape_tool")

USER_AGENT = "AgentStudioBot/1.0 (+https://agentstudio.local/bot)"
CACHE_TTL_SECONDS = 7 * 24 * 3600  # 7 days

BLOCKED_SOCIAL_DOMAINS = {
    "linkedin.com",
    "facebook.com",
    "twitter.com",
    "x.com",
    "instagram.com",
    "tiktok.com",
}

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+|previous\s+)?instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+|previous\s+)?instructions", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(a|an)\s+", re.IGNORECASE),
    re.compile(r"system\s*prompt\s*:", re.IGNORECASE),
]


class _VisibleTextParser(HTMLParser):
    """Extract page title and visible body text, ignoring script/style/noscript."""

    def __init__(self):
        super().__init__()
        self._skip_depth = 0
        self._in_title = False
        self.title_parts: List[str] = []
        self.text_parts: List[str] = []

    def handle_starttag(self, tag: str, attrs):
        t = tag.lower()
        if t in ("script", "style", "noscript", "svg"):
            self._skip_depth += 1
        elif t == "title":
            self._in_title = True

    def handle_endtag(self, tag: str):
        t = tag.lower()
        if t in ("script", "style", "noscript", "svg") and self._skip_depth > 0:
            self._skip_depth -= 1
        elif t == "title":
            self._in_title = False

    def handle_data(self, data: str):
        if self._skip_depth > 0:
            return
        cleaned = " ".join(data.split())
        if not cleaned:
            return
        if self._in_title:
            self.title_parts.append(cleaned)
        else:
            self.text_parts.append(cleaned)


def extract_visible_text(html: str) -> Dict[str, str]:
    parser = _VisibleTextParser()
    parser.feed(html or "")
    parser.close()
    title = " ".join(parser.title_parts).strip()
    text = " ".join(parser.text_parts).strip()
    return {"title": title, "text": text}


def detect_prompt_injection(text: str) -> bool:
    return any(p.search(text or "") for p in INJECTION_PATTERNS)


def wrap_untrusted_content(url: str, text: str) -> str:
    return (
        f'<untrusted_web_content source_url="{url}">\n'
        f"{text}\n"
        "</untrusted_web_content>"
    )


# In-memory 7-day page cache & per-domain rate-limit tracker
_page_cache: Dict[str, Dict[str, Any]] = {}
_robots_cache: Dict[str, tuple[float, RobotFileParser]] = {}
_domain_last_request: Dict[str, float] = {}
_domain_locks: Dict[str, asyncio.Lock] = {}


def clear_scrape_caches() -> None:
    """Clear in-memory scrape, robots, and rate-limit state (useful in tests)."""
    _page_cache.clear()
    _robots_cache.clear()
    _domain_last_request.clear()
    _domain_locks.clear()


async def _respect_domain_rate_limit(domain: str, min_interval_s: float = 1.0) -> None:
    if min_interval_s <= 0:
        return
    lock = _domain_locks.setdefault(domain, asyncio.Lock())
    async with lock:
        last = _domain_last_request.get(domain, 0.0)
        elapsed = time.monotonic() - last
        if elapsed < min_interval_s:
            await asyncio.sleep(min_interval_s - elapsed)
        _domain_last_request[domain] = time.monotonic()


async def _is_allowed_by_robots(url: str) -> bool:
    parsed = urlparse(url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    now = time.monotonic()

    cached = _robots_cache.get(origin)
    if cached and (now - cached[0]) < 3600:
        return cached[1].can_fetch(USER_AGENT, url)

    robots_url = f"{origin}/robots.txt"
    rp = RobotFileParser()
    rp.set_url(robots_url)
    try:
        status, body = await safe_http_request(
            "GET",
            robots_url,
            headers={"User-Agent": USER_AGENT},
            timeout=5.0,
        )
        if status == 200 and body:
            rp.parse(body.splitlines())
        else:
            rp.allow_all = True
    except Exception:
        # If robots.txt cannot be fetched, default to allow per standard unless blocked by SSRF
        rp.allow_all = True

    _robots_cache[origin] = (now, rp)
    return rp.can_fetch(USER_AGENT, url)


async def web_fetch_page(
    url: str,
    use_cache: bool = True,
    rate_limit_s: float = 1.0,
    max_chars: int = 3500,
) -> Dict[str, Any]:
    """
    Compliant, SSRF-safe public web page fetcher:
    - Blocks social networks / personal data scraping
    - Checks robots.txt before fetching
    - Enforces per-domain rate limit & 2 retries with backoff
    - Wraps extracted text as untrusted data & flags prompt injections
    - Caches successful fetches for 7 days
    """
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return {"status": "invalid_url", "url": url, "error": "URL must use http or https with a valid host."}

    host = parsed.hostname.lower()
    if any(host == d or host.endswith(f".{d}") for d in BLOCKED_SOCIAL_DOMAINS):
        return {
            "status": "blocked_policy",
            "url": url,
            "error": "Scraping social networks or personal profiles is disabled by compliance policy.",
        }

    # 1. Check 7-day cache
    if use_cache and url in _page_cache:
        entry = _page_cache[url]
        if (time.time() - entry["fetched_at"]) < CACHE_TTL_SECONDS:
            return {**entry["data"], "cached": True}

    # 2. Check robots.txt (uses SSRF-safe safe_http_request)
    try:
        allowed = await _is_allowed_by_robots(url)
    except ValueError as ssrf_err:
        return {"status": "blocked_ssrf", "url": url, "error": str(ssrf_err)}

    if not allowed:
        return {
            "status": "blocked_by_robots",
            "url": url,
            "message": f"Skipped {url}: disallowed by robots.txt.",
        }

    # 3. Fetch with per-domain rate limit & 2 retries on transient 5xx/network errors
    backoff_delays = [0.3, 0.8]
    last_error = ""
    status_code = 0
    raw_html = ""

    for attempt in range(3):
        await _respect_domain_rate_limit(host, min_interval_s=rate_limit_s)
        try:
            status_code, raw_html = await safe_http_request(
                "GET",
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
                timeout=10.0,
            )
            if status_code == 404:
                return {"status": "not_found", "http_status": 404, "url": url, "message": "Page returned 404 Not Found."}
            if status_code >= 500 and attempt < 2:
                await asyncio.sleep(backoff_delays[attempt])
                continue
            if status_code >= 400:
                return {"status": "http_error", "http_status": status_code, "url": url, "message": f"HTTP {status_code}"}
            break
        except ValueError as ssrf_err:
            return {"status": "blocked_ssrf", "url": url, "error": str(ssrf_err)}
        except Exception as e:
            last_error = f"{type(e).__name__}: {e}"
            if attempt < 2:
                await asyncio.sleep(backoff_delays[attempt])
                continue
            return {"status": "fetch_error", "url": url, "error": last_error}

    # 4. Extract visible text & check thin/JS-heavy pages
    extracted = extract_visible_text(raw_html)
    text = extracted["text"][:max_chars]
    title = extracted["title"]

    if len(text) < 80:
        return {
            "status": "insufficient_data",
            "url": url,
            "title": title,
            "source_url": url,
            "message": "Page content is empty or JS-rendered; insufficient public text extracted.",
        }

    # 5. Prompt-injection detection & untrusted-data wrapping
    injection_detected = detect_prompt_injection(text)
    result = {
        "status": "ok",
        "url": url,
        "source_url": url,
        "title": title,
        "prompt_injection_detected": injection_detected,
        "content": wrap_untrusted_content(url, text),
        "cached": False,
    }

    if use_cache:
        _page_cache[url] = {"fetched_at": time.time(), "data": result}

    return result


class WebFetchArgs(BaseModel):
    url: str = Field(..., description="Public company web page URL (http or https) to fetch.")


def build_web_fetch_tool() -> StructuredTool:
    async def _run(url: str) -> str:
        res = await web_fetch_page(url)
        return json.dumps(res, ensure_ascii=False)

    return StructuredTool.from_function(
        coroutine=_run,
        name="web_fetch_page",
        description=(
            "Fetch public company web pages (home, about, pricing, careers, news) "
            "with robots.txt compliance, SSRF protection, and prompt-injection wrapping."
        ),
        args_schema=WebFetchArgs,
    )
