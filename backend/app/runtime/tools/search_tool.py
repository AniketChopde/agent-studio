import json
import logging
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from typing import Any, Dict, List
from urllib.parse import quote_plus, unquote, urlparse, parse_qs

import httpx
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.core.config import settings

logger = logging.getLogger("agent_studio.search_tool")

BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


class _DDGResultParser(HTMLParser):
    """Extract titles, URLs, and snippets from DuckDuckGo HTML search results."""

    def __init__(self):
        super().__init__()
        self.results: List[Dict[str, str]] = []
        self._in_title = False
        self._in_snippet = False
        self._curr_title: List[str] = []
        self._curr_url: str = ""
        self._curr_snippet: List[str] = []

    def handle_starttag(self, tag: str, attrs):
        attr_map = dict(attrs)
        cls = attr_map.get("class", "")
        if tag == "a" and "result__a" in cls:
            self._in_title = True
            self._curr_title = []
            raw_href = attr_map.get("href", "")
            # Unwrap DDG redirect /l/?uddg=...
            if "uddg=" in raw_href:
                qs = parse_qs(urlparse(raw_href).query)
                self._curr_url = unquote(qs.get("uddg", [raw_href])[0])
            else:
                self._curr_url = raw_href
        elif tag in ("a", "div", "span") and "result__snippet" in cls:
            self._in_snippet = True
            self._curr_snippet = []

    def handle_endtag(self, tag: str):
        if tag == "a" and self._in_title:
            self._in_title = False
        elif tag in ("a", "div", "span") and self._in_snippet:
            self._in_snippet = False
            title = " ".join("".join(self._curr_title).split()).strip()
            snippet = " ".join("".join(self._curr_snippet).split()).strip()
            if title and self._curr_url:
                self.results.append(
                    {"title": title, "url": self._curr_url, "snippet": snippet}
                )
            self._curr_title = []
            self._curr_url = ""
            self._curr_snippet = []

    def handle_data(self, data: str):
        if self._in_title:
            self._curr_title.append(data)
        elif self._in_snippet:
            self._curr_snippet.append(data)


def parse_google_news_rss(xml_text: str, max_results: int = 5) -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    root = ET.fromstring(xml_text)
    for item in root.findall("./channel/item")[:max_results]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        source_el = item.find("source")
        source = source_el.text.strip() if source_el is not None and source_el.text else ""
        if title and link:
            items.append(
                {
                    "title": title,
                    "url": link,
                    "published_at": pub_date,
                    "source": source,
                }
            )
    return items


async def search_news_impl(query: str, max_results: int = 5) -> Dict[str, Any]:
    """Fetch latest news articles via SerpAPI Google News (with Google News RSS fallback)."""
    if settings.SERPAPI_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                res = await client.get(
                    "https://serpapi.com/search.json",
                    params={
                        "engine": "google_news",
                        "q": query,
                        "api_key": settings.SERPAPI_API_KEY,
                    },
                )
            if res.status_code == 200:
                data = res.json()
                raw_news = data.get("news_results", [])[:max_results]
                articles = [
                    {
                        "title": item.get("title", ""),
                        "url": item.get("link", ""),
                        "published_at": item.get("date", ""),
                        "source": (item.get("source") or {}).get("name", "")
                        if isinstance(item.get("source"), dict)
                        else str(item.get("source") or ""),
                    }
                    for item in raw_news
                    if item.get("title") and item.get("link")
                ]
                return {
                    "status": "ok",
                    "engine": "serpapi_google_news",
                    "query": query,
                    "count": len(articles),
                    "articles": articles,
                }
            logger.warning(f"SerpAPI news HTTP {res.status_code}, falling back to RSS")
        except Exception as e:
            logger.warning(f"SerpAPI news failed, falling back to RSS: {e}")

    url = f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-US&gl=US&ceid=US:en"
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            res = await client.get(url, headers={"User-Agent": BROWSER_UA})
        if res.status_code >= 400:
            return {"status": "error", "error": f"News search HTTP {res.status_code}"}
        articles = parse_google_news_rss(res.text, max_results=max_results)
        return {"status": "ok", "engine": "google_news_rss", "query": query, "count": len(articles), "articles": articles}
    except Exception as e:
        logger.error(f"search_news error: {e}")
        return {"status": "error", "error": f"{type(e).__name__}: {e}"}


async def internet_search_impl(query: str, max_results: int = 5) -> Dict[str, Any]:
    """Search the live web via SerpAPI Google Search (with DuckDuckGo/RSS fallback)."""
    if settings.SERPAPI_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                res = await client.get(
                    "https://serpapi.com/search.json",
                    params={
                        "engine": "google",
                        "q": query,
                        "num": max_results,
                        "api_key": settings.SERPAPI_API_KEY,
                    },
                )
            if res.status_code == 200:
                data = res.json()
                organic = data.get("organic_results", [])[:max_results]
                hits = [
                    {
                        "title": item.get("title", ""),
                        "url": item.get("link", ""),
                        "snippet": item.get("snippet", ""),
                    }
                    for item in organic
                    if item.get("title") and item.get("link")
                ]
                return {
                    "status": "ok",
                    "engine": "serpapi_google",
                    "query": query,
                    "count": len(hits),
                    "results": hits,
                }
            logger.warning(f"SerpAPI search HTTP {res.status_code}, falling back to DuckDuckGo")
        except Exception as e:
            logger.warning(f"SerpAPI search failed, falling back to DuckDuckGo: {e}")

    ddg_url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            res = await client.get(ddg_url, headers={"User-Agent": BROWSER_UA})
        if res.status_code == 200 and res.text:
            parser = _DDGResultParser()
            parser.feed(res.text)
            parser.close()
            if parser.results:
                hits = parser.results[:max_results]
                return {"status": "ok", "engine": "duckduckgo", "query": query, "count": len(hits), "results": hits}
    except Exception as e:
        logger.warning(f"DuckDuckGo search failed, falling back to news RSS: {e}")

    # Fallback to Google News RSS so live queries always return results
    news = await search_news_impl(query, max_results=max_results)
    if news.get("status") == "ok":
        return {
            "status": "ok",
            "engine": "google_news_rss",
            "query": query,
            "count": news["count"],
            "results": news["articles"],
        }
    return news


class SearchQueryArgs(BaseModel):
    query: str = Field(..., min_length=2, description="Search query or news topic")
    max_results: int = Field(default=5, ge=1, le=10, description="Max results to return (1-10)")


def build_internet_search_tools() -> List[StructuredTool]:
    async def _web_search(query: str, max_results: int = 5) -> str:
        return json.dumps(await internet_search_impl(query, max_results), ensure_ascii=False)

    async def _news_search(query: str, max_results: int = 5) -> str:
        return json.dumps(await search_news_impl(query, max_results), ensure_ascii=False)

    return [
        StructuredTool.from_function(
            coroutine=_web_search,
            name="internet_search",
            description="Search the live internet for up-to-date facts, companies, and information with source URLs.",
            args_schema=SearchQueryArgs,
        ),
        StructuredTool.from_function(
            coroutine=_news_search,
            name="search_news",
            description="Search latest news headlines and articles from Google News with publication dates and source URLs.",
            args_schema=SearchQueryArgs,
        ),
    ]
