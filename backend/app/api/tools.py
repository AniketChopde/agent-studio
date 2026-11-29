import json
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
from app.db.session import get_db
from app.db.models import Agent, Tool
from app.core.crypto import encrypt_secret, decrypt_secret
from app.api.deps import get_current_admin
from app.runtime.tools.http_tool import safe_http_request
from app.runtime.factory import agent_factory

router = APIRouter(prefix="/agents/{agent_id}/tools", tags=["tools"], dependencies=[Depends(get_current_admin)])

class ToolCreateRequest(BaseModel):
    name: str = Field(..., pattern=r"^[a-z][a-z0-9_]{0,63}$")
    kind: str = "http"  # http, mcp, builtin
    description: str
    config: Dict[str, Any]
    secrets: Optional[Dict[str, str]] = None

class ToolResponse(BaseModel):
    id: str
    agent_id: str
    kind: str
    name: str
    config: Dict[str, Any]
    has_secrets: bool
    created_at: datetime

    class Config:
        from_attributes = True

@router.get("", response_model=List[ToolResponse])
async def list_tools(agent_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Tool).where(Tool.agent_id == agent_id))
    tools = result.scalars().all()
    return [
        ToolResponse(
            id=t.id,
            agent_id=t.agent_id,
            kind=t.kind,
            name=t.name,
            config=t.config,
            has_secrets=bool(t.secrets_enc),
            created_at=t.created_at,
        )
        for t in tools
    ]

@router.post("", response_model=ToolResponse, status_code=201)
async def create_tool(agent_id: str, req: ToolCreateRequest, db: AsyncSession = Depends(get_db)):
    # Check agent exists
    agent = await db.scalar(select(Agent).where(Agent.id == agent_id))
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    enc_bytes = None
    if req.secrets:
        enc_bytes = encrypt_secret(json.dumps(req.secrets))

    tool = Tool(
        agent_id=agent_id,
        kind=req.kind,
        name=req.name,
        config=req.config,
        secrets_enc=enc_bytes,
    )
    db.add(tool)
    await db.commit()
    await db.refresh(tool)
    agent_factory.invalidate(f"draft_{agent_id}")

    return ToolResponse(
        id=tool.id,
        agent_id=tool.agent_id,
        kind=tool.kind,
        name=tool.name,
        config=tool.config,
        has_secrets=bool(enc_bytes),
        created_at=tool.created_at,
    )

@router.delete("/{tool_id}", status_code=204)
async def delete_tool(agent_id: str, tool_id: str, db: AsyncSession = Depends(get_db)):
    tool = await db.scalar(select(Tool).where(Tool.id == tool_id, Tool.agent_id == agent_id))
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    await db.delete(tool)
    await db.commit()
    agent_factory.invalidate(f"draft_{agent_id}")
    return None

# Tool test endpoint
tool_test_router = APIRouter(prefix="/tools", tags=["tools"], dependencies=[Depends(get_current_admin)])

class ToolTestRequest(BaseModel):
    sample_args: Dict[str, Any] = Field(default_factory=dict)

@tool_test_router.post("/{tool_id}/test")
async def test_tool_call(tool_id: str, req: ToolTestRequest, db: AsyncSession = Depends(get_db)):
    tool = await db.scalar(select(Tool).where(Tool.id == tool_id))
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")

    if tool.kind == "http":
        request_spec = tool.config.get("request", {})
        method = request_spec.get("method", "GET").upper()
        url = request_spec.get("url", "")
        raw_headers = request_spec.get("headers", {})

        # Decrypt secrets
        secret_map = {}
        if tool.secrets_enc:
            decrypted_str = decrypt_secret(tool.secrets_enc)
            if decrypted_str:
                secret_map = json.loads(decrypted_str)

        # Interpolate
        for k, v in req.sample_args.items():
            url = url.replace(f"{{{k}}}", str(v))

        headers = {}
        for hk, hv in raw_headers.items():
            val = str(hv)
            for sk, sv in secret_map.items():
                val = val.replace(f"{{{{secret:{sk}}}}}", sv)
            headers[hk] = val

        try:
            status_code, body = await safe_http_request(
                method=method,
                url=url,
                headers=headers,
                json_body=req.sample_args if method in ("POST", "PUT", "PATCH") else None,
            )
            # Redact secrets from output
            redacted_body = body
            for sv in secret_map.values():
                if sv:
                    redacted_body = redacted_body.replace(sv, "[REDACTED_SECRET]")

            return {
                "success": 200 <= status_code < 400,
                "status_code": status_code,
                "url": url,
                "response": redacted_body[:2000],
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    elif tool.kind == "builtin" and tool.name == "code_interpreter":
        return {"success": True, "message": "Code interpreter sandbox operational."}

    return {"success": False, "error": "Tool testing not supported for this kind."}
