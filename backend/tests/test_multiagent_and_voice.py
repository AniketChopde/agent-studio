from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import delete

from app.main import app
from app.db.models import Appointment, SupportTicket
from app.db.session import AsyncSessionLocal, Base, engine
from app.runtime.tools.domain_tools import (
    check_availability_impl,
    book_appointment_impl,
    cancel_appointment_impl,
    create_ticket_impl,
    get_ticket_status_impl,
    update_ticket_impl,
)


@pytest.fixture(autouse=True)
async def ensure_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


@pytest.mark.asyncio
async def test_appointment_booking_flow():
    test_date = "2099-12-31"
    async with AsyncSessionLocal() as db:
        await db.execute(delete(Appointment).where(Appointment.date_str == test_date))
        await db.commit()

    avail1 = await check_availability_impl(test_date)
    assert "10:00 AM" in avail1["available_slots"]

    booked = await book_appointment_impl(
        customer_name="Jane Doe",
        date_str=test_date,
        time_slot="10:00 AM",
        topic="Product Demo",
    )
    assert booked["status"] == "confirmed"

    conflict = await book_appointment_impl(
        customer_name="John Smith",
        date_str=test_date,
        time_slot="10:00 AM",
    )
    assert conflict["status"] == "slot_unavailable"

    cancelled = await cancel_appointment_impl(booked["appointment_id"])
    assert cancelled["status"] == "cancelled"


@pytest.mark.asyncio
async def test_ticket_resolution_flow():
    created = await create_ticket_impl(
        title="Login timeout",
        description="User gets 504 on login",
        customer_name="Alex",
        priority="high",
    )
    code = created["ticket_code"]
    assert code.startswith("TKT-")
    assert created["status"] == "open"

    fetched = await get_ticket_status_impl(code)
    assert fetched["found"] is True
    assert fetched["title"] == "Login timeout"

    updated = await update_ticket_impl(code, status="resolved", resolution_note="Increased timeout.")
    assert updated["status"] == "resolved"
    assert updated["resolution_note"] == "Increased timeout."


@pytest.mark.asyncio
async def test_deepgram_voice_stt_and_tts():
    fake_stt_resp = MagicMock()
    fake_stt_resp.status_code = 200
    fake_stt_resp.json.return_value = {
        "results": {"channels": [{"alternatives": [{"transcript": "Book an appointment for tomorrow"}]}]}
    }

    fake_tts_resp = MagicMock()
    fake_tts_resp.status_code = 200
    fake_tts_resp.content = b"ID3FAKE_MP3_BYTES"

    fake_client = AsyncMock()
    fake_client.__aenter__.return_value = fake_client
    fake_client.post.side_effect = [fake_stt_resp, fake_tts_resp]

    with patch("app.api.voice.settings.DEEPGRAM_API_KEY", "dg_test_key"), \
         patch("app.api.voice.httpx.AsyncClient", return_value=fake_client):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            stt_res = await client.post(
                "/api/voice/stt",
                files={"audio": ("speech.webm", b"WEBM_BYTES", "audio/webm")},
            )
            assert stt_res.status_code == 200
            assert stt_res.json()["transcript"] == "Book an appointment for tomorrow"

            tts_res = await client.post(
                "/api/voice/tts",
                json={"text": "Your appointment is confirmed."},
            )
            assert tts_res.status_code == 200
            assert tts_res.headers["content-type"] == "audio/mpeg"
            assert tts_res.content == b"ID3FAKE_MP3_BYTES"


@pytest.mark.asyncio
async def test_internet_search_and_news_parsing():
    from app.runtime.tools.search_tool import search_news_impl, internet_search_impl

    fake_rss = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<rss><channel><item>"
        "<title>AI Agents Surge in 2026 - TechNews</title>"
        "<link>https://news.example.com/ai-agents</link>"
        "<pubDate>Mon, 30 Nov 2026 08:00:00 GMT</pubDate>"
        "<source>TechNews</source>"
        "</item></channel></rss>"
    )
    fake_ddg = (
        '<html><body><div class="result">'
        '<a class="result__a" href="https://duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fai">AI Guide</a>'
        '<a class="result__snippet">Complete guide to AI agents.</a>'
        "</div></body></html>"
    )

    rss_resp = MagicMock(status_code=200, text=fake_rss)
    ddg_resp = MagicMock(status_code=200, text=fake_ddg)

    fake_client = AsyncMock()
    fake_client.__aenter__.return_value = fake_client
    fake_client.get.side_effect = [rss_resp, ddg_resp]

    with patch("app.runtime.tools.search_tool.settings.SERPAPI_API_KEY", ""), \
         patch("app.runtime.tools.search_tool.httpx.AsyncClient", return_value=fake_client):
        news = await search_news_impl("AI agents", max_results=3)
        assert news["status"] == "ok"
        assert news["count"] == 1
        assert news["articles"][0]["url"] == "https://news.example.com/ai-agents"

        web = await internet_search_impl("AI agents guide", max_results=3)
        assert web["status"] == "ok"
        assert web["engine"] == "duckduckgo"
        assert web["results"][0]["url"] == "https://example.com/ai"

    serp_web_resp = MagicMock(status_code=200)
    serp_web_resp.json.return_value = {
        "organic_results": [{"title": "Serp Result", "link": "https://serp.example.com", "snippet": "Live Google result"}]
    }
    serp_news_resp = MagicMock(status_code=200)
    serp_news_resp.json.return_value = {
        "news_results": [{"title": "Serp News", "link": "https://news.serp.example.com", "date": "1 hour ago", "source": {"name": "Reuters"}}]
    }
    serp_client = AsyncMock()
    serp_client.__aenter__.return_value = serp_client
    serp_client.get.side_effect = [serp_web_resp, serp_news_resp]

    with patch("app.runtime.tools.search_tool.settings.SERPAPI_API_KEY", "serp_test_key"), \
         patch("app.runtime.tools.search_tool.httpx.AsyncClient", return_value=serp_client):
        s_web = await internet_search_impl("AI agents", max_results=3)
        assert s_web["engine"] == "serpapi_google"
        assert s_web["results"][0]["url"] == "https://serp.example.com"

        s_news = await search_news_impl("AI agents", max_results=3)
        assert s_news["engine"] == "serpapi_google_news"
        assert s_news["articles"][0]["source"] == "Reuters"
