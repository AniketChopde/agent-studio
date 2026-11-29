import pytest
import uuid
import json
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.core.config import settings
from app.core.security import create_access_token

@pytest.fixture
def auth_headers():
    token = create_access_token({"sub": settings.ADMIN_EMAIL, "role": "admin"})
    return {"Authorization": f"Bearer {token}"}

@pytest.mark.asyncio
async def test_full_platform_lifecycle(auth_headers):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Create Agent
        slug = f"platform-agent-{uuid.uuid4().hex[:6]}"
        resp = await client.post(
            "/api/agents",
            json={"name": "Platform Test Agent", "slug": slug, "instructions": "You assist customers with orders."},
            headers=auth_headers,
        )
        assert resp.status_code == 201
        agent = resp.json()
        agent_id = agent["id"]

        # 2. Knowledge Ingestion (Upload TXT file)
        file_content = b"Order #12345 has been shipped via FedEx. Return policy allows returns within 30 days."
        files = {"file": ("order_policy.txt", file_content, "text/plain")}
        know_resp = await client.post(
            f"/api/agents/{agent_id}/knowledge",
            files=files,
            headers=auth_headers,
        )
        assert know_resp.status_code == 202
        source = know_resp.json()
        assert source["filename"] == "order_policy.txt"

        # List knowledge
        list_know = await client.get(f"/api/agents/{agent_id}/knowledge", headers=auth_headers)
        assert list_know.status_code == 200
        assert len(list_know.json()) >= 1

        # 3. Tools Creation (HTTP REST connector with encrypted secrets)
        tool_payload = {
            "name": "get_order_status",
            "kind": "http",
            "description": "Fetches order status by order id.",
            "config": {
                "request": {
                    "method": "GET",
                    "url": "https://httpbin.org/get?order_id={order_id}",
                    "headers": {"Authorization": "Bearer {{secret:API_KEY}}"},
                },
                "params_schema": {
                    "properties": {"order_id": {"type": "string", "description": "The order ID"}}
                },
            },
            "secrets": {"API_KEY": "secret_token_12345"},
        }
        tool_resp = await client.post(
            f"/api/agents/{agent_id}/tools",
            json=tool_payload,
            headers=auth_headers,
        )
        assert tool_resp.status_code == 201
        tool = tool_resp.json()
        assert tool["has_secrets"] is True
        tool_id = tool["id"]

        # List tools
        tools_list = await client.get(f"/api/agents/{agent_id}/tools", headers=auth_headers)
        assert tools_list.status_code == 200
        assert len(tools_list.json()) >= 1

        # 4. Flows Creation (Deterministic flow)
        flow_payload = {
            "name": "RefundFlow",
            "description": "Deterministic refund process",
            "definition": {
                "nodes": [
                    {"id": "n1", "type": "start", "data": {}},
                    {"id": "n2", "type": "llm", "data": {"prompt": "Check refund: {input}"}},
                    {"id": "n3", "type": "approval", "data": {}},
                ],
                "edges": [
                    {"source": "n1", "target": "n2"},
                    {"source": "n2", "target": "n3"},
                ],
            },
        }
        flow_resp = await client.post(
            f"/api/agents/{agent_id}/flows",
            json=flow_payload,
            headers=auth_headers,
        )
        assert flow_resp.status_code == 201
        assert flow_resp.json()["name"] == "RefundFlow"

        # 5. Publish Agent (Creates immutable version v1)
        pub_resp = await client.post(
            f"/api/agents/{agent_id}/publish",
            json={"note": "Initial Release v1"},
            headers=auth_headers,
        )
        assert pub_resp.status_code == 200
        v1 = pub_resp.json()
        assert v1["version_no"] == 1
        assert len(v1["config"]["tools"]) >= 1

        # List versions
        versions_list = await client.get(f"/api/agents/{agent_id}/versions", headers=auth_headers)
        assert versions_list.status_code == 200
        assert len(versions_list.json()) == 1

        # 6. Create API Key for published agent
        key_resp = await client.post(
            f"/api/agents/{agent_id}/keys",
            json={"name": "Test Key"},
            headers=auth_headers,
        )
        assert key_resp.status_code == 201
        key_data = key_resp.json()
        full_key = key_data["full_key"]
        assert full_key.startswith("agst_")

        # 7. Public metadata endpoint
        public_meta = await client.get(f"/v1/agents/{slug}/public")
        assert public_meta.status_code == 200
        assert public_meta.json()["name"] == "Platform Test Agent"

        # 8. Rollback test
        rollback_resp = await client.post(
            f"/api/agents/{agent_id}/rollback/1",
            headers=auth_headers,
        )
        assert rollback_resp.status_code == 200

        # Clean up
        del_resp = await client.delete(f"/api/agents/{agent_id}", headers=auth_headers)
        assert del_resp.status_code == 204
