import pytest
import pytest_asyncio
import uuid
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.core.config import settings
from app.core.security import create_access_token

@pytest.fixture
def auth_headers():
    token = create_access_token({"sub": settings.ADMIN_EMAIL, "role": "admin"})
    return {"Authorization": f"Bearer {token}"}

@pytest.mark.asyncio
async def test_health():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

@pytest.mark.asyncio
async def test_admin_login():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Invalid
        resp = await client.post("/api/auth/login", json={"email": "wrong@example.com", "password": "bad"})
        assert resp.status_code == 401

        # Valid
        resp = await client.post("/api/auth/login", json={"email": settings.ADMIN_EMAIL, "password": "admin123"})
        assert resp.status_code == 200
        assert "access_token" in resp.json()

@pytest.mark.asyncio
async def test_agent_crud(auth_headers):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Create
        create_payload = {
            "name": "Customer Support Test",
            "slug": "customer-support-test",
            "instructions": "Be helpful and concise.",
        }
        resp = await client.post("/api/agents", json=create_payload, headers=auth_headers)
        assert resp.status_code == 201
        agent_data = resp.json()
        agent_id = agent_data["id"]
        assert agent_data["name"] == "Customer Support Test"
        assert agent_data["draft_config"]["model"]["tier"] == "fast"

        # List
        resp = await client.get("/api/agents", headers=auth_headers)
        assert resp.status_code == 200
        assert len(resp.json()) >= 1

        # Get
        resp = await client.get(f"/api/agents/{agent_id}", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["slug"] == "customer-support-test"

        # Update draft
        draft = agent_data["draft_config"]
        draft["instructions"] = "Updated instructions for order support."
        draft["model"]["tier"] = "pro"
        update_payload = {"draft_config": draft}
        resp = await client.put(f"/api/agents/{agent_id}", json=update_payload, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["draft_config"]["instructions"] == "Updated instructions for order support."
        assert resp.json()["draft_config"]["model"]["tier"] == "pro"

        # Delete
        resp = await client.delete(f"/api/agents/{agent_id}", headers=auth_headers)
        assert resp.status_code == 204

@pytest.mark.asyncio
async def test_chat_streaming(auth_headers, monkeypatch):
    from langchain_core.messages import AIMessageChunk
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
    from app.runtime.factory import agent_factory

    # Monkeypatch the agent factory to use a fake streaming chat model
    fake_llm = FakeMessagesListChatModel(
        responses=[
            AIMessageChunk(content="Hello! I am your AI assistant, ready to help.")
        ]
    )

    async def fake_get_agent(config, cache_key, checkpointer=None, **kwargs):
        from langgraph.prebuilt import create_react_agent
        from langgraph.checkpoint.memory import MemorySaver
        return create_react_agent(
            model=fake_llm,
            tools=[],
            prompt="You are a helpful assistant.",
            checkpointer=MemorySaver(),
        )

    monkeypatch.setattr(agent_factory, "get_agent", fake_get_agent)

    slug = f"chat-agent-{uuid.uuid4().hex[:6]}"
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Create an agent
        resp = await client.post(
            "/api/agents",
            json={"name": "Chat Agent", "slug": slug, "instructions": "Help users."},
            headers=auth_headers,
        )
        assert resp.status_code == 201
        agent_id = resp.json()["id"]

        # Call test-chat SSE endpoint
        chat_resp = await client.post(
            f"/api/agents/{agent_id}/test-chat",
            json={"message": "Hi there!"},
            headers=auth_headers,
        )
        assert chat_resp.status_code == 200
        assert "text/event-stream" in chat_resp.headers["content-type"]
        body = chat_resp.text
        assert "event: run_started" in body
        assert "event: token" in body
        assert "event: done" in body

        # Clean up
        await client.delete(f"/api/agents/{agent_id}", headers=auth_headers)
