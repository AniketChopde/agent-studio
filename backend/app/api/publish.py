import hashlib
import secrets
from fastapi import APIRouter, Depends, HTTPException, status, Header
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from datetime import datetime
from app.db.session import get_db, AsyncSessionLocal
from app.db.models import Agent, AgentVersion, ApiKey, KnowledgeSource, Tool, Flow
from app.schemas.api import AgentVersionResponse
from app.schemas.agent_config import AgentConfig
from app.api.deps import get_current_admin
from app.runtime.factory import agent_factory
from app.runtime.executor import execute_chat_turn
from app.core.rate_limit import chat_rate_limiter

router = APIRouter(tags=["publish"])

class PublishRequest(BaseModel):
    note: Optional[str] = "Version release"

class ApiKeyCreateRequest(BaseModel):
    name: str = "Production Key"
    allowed_origins: Optional[List[str]] = None

class ApiKeyResponse(BaseModel):
    id: str
    name: str
    prefix: str
    created_at: datetime
    last_used_at: Optional[datetime]
    revoked_at: Optional[datetime]

    class Config:
        from_attributes = True

class ApiKeyCreatedResponse(ApiKeyResponse):
    full_key: str

# 1. Publish & Versions
@router.post("/api/agents/{agent_id}/publish", response_model=AgentVersionResponse, dependencies=[Depends(get_current_admin)])
async def publish_agent(agent_id: str, req: PublishRequest, db: AsyncSession = Depends(get_db)):
    agent = await db.scalar(select(Agent).where(Agent.id == agent_id))
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    config = AgentConfig(**agent.draft_config)

    # 1. Validation checks
    if not config.instructions.strip():
        raise HTTPException(status_code=400, detail="Agent instructions cannot be empty.")

    if config.knowledge.enabled:
        ready_source = await db.scalar(
            select(KnowledgeSource).where(KnowledgeSource.agent_id == agent_id, KnowledgeSource.status == "ready")
        )
        if not ready_source:
            raise HTTPException(status_code=400, detail="Knowledge is enabled, but no knowledge source has reached 'ready' status.")

    # 2. Embed active tool definitions (with secret references preserved)
    tool_rows = (await db.execute(select(Tool).where(Tool.agent_id == agent_id))).scalars().all()
    embedded_tools = [
        {
            "id": t.id,
            "kind": t.kind,
            "name": t.name,
            "description": t.config.get("description", t.name),
            "config": t.config,
        }
        for t in tool_rows
    ]
    frozen_config = config.model_dump()
    frozen_config["tools"] = embedded_tools

    # 3. Determine next version number
    max_v = await db.scalar(
        select(func.max(AgentVersion.version_no)).where(AgentVersion.agent_id == agent_id)
    )
    next_v = (max_v or 0) + 1

    version = AgentVersion(
        agent_id=agent_id,
        version_no=next_v,
        config=frozen_config,
        note=req.note,
    )
    db.add(version)
    await db.commit()
    await db.refresh(version)

    # Update agent's published pointer
    agent.published_version_id = version.id
    await db.commit()

    # Invalidate cache
    agent_factory.invalidate(f"pub_{version.id}")
    return version

@router.get("/api/agents/{agent_id}/versions", response_model=List[AgentVersionResponse], dependencies=[Depends(get_current_admin)])
async def list_versions(agent_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(AgentVersion).where(AgentVersion.agent_id == agent_id).order_by(AgentVersion.version_no.desc())
    )
    return result.scalars().all()

@router.post("/api/agents/{agent_id}/rollback/{version_no}", response_model=AgentVersionResponse, dependencies=[Depends(get_current_admin)])
async def rollback_version(agent_id: str, version_no: int, db: AsyncSession = Depends(get_db)):
    agent = await db.scalar(select(Agent).where(Agent.id == agent_id))
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    target = await db.scalar(
        select(AgentVersion).where(AgentVersion.agent_id == agent_id, AgentVersion.version_no == version_no)
    )
    if not target:
        raise HTTPException(status_code=404, detail=f"Version {version_no} not found")

    agent.published_version_id = target.id
    await db.commit()
    agent_factory.invalidate(f"pub_{target.id}")
    return target

# 2. API Keys
@router.get("/api/agents/{agent_id}/keys", response_model=List[ApiKeyResponse], dependencies=[Depends(get_current_admin)])
async def list_api_keys(agent_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ApiKey).where(ApiKey.agent_id == agent_id).order_by(ApiKey.created_at.desc()))
    return result.scalars().all()

@router.post("/api/agents/{agent_id}/keys", response_model=ApiKeyCreatedResponse, status_code=201, dependencies=[Depends(get_current_admin)])
async def create_api_key(agent_id: str, req: ApiKeyCreateRequest, db: AsyncSession = Depends(get_db)):
    agent = await db.scalar(select(Agent).where(Agent.id == agent_id))
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    prefix = secrets.token_hex(4)
    raw_secret = secrets.token_urlsafe(24)
    full_key = f"agst_{prefix}_{raw_secret}"
    key_hash = hashlib.sha256(full_key.encode("utf-8")).hexdigest()

    key_row = ApiKey(
        agent_id=agent_id,
        name=req.name,
        prefix=f"agst_{prefix}",
        key_hash=key_hash,
        allowed_origins=req.allowed_origins,
    )
    db.add(key_row)
    await db.commit()
    await db.refresh(key_row)

    return ApiKeyCreatedResponse(
        id=key_row.id,
        name=key_row.name,
        prefix=key_row.prefix,
        created_at=key_row.created_at,
        last_used_at=key_row.last_used_at,
        revoked_at=key_row.revoked_at,
        full_key=full_key,
    )

@router.delete("/api/agents/{agent_id}/keys/{key_id}", status_code=204, dependencies=[Depends(get_current_admin)])
async def revoke_api_key(agent_id: str, key_id: str, db: AsyncSession = Depends(get_db)):
    key_row = await db.scalar(select(ApiKey).where(ApiKey.id == key_id, ApiKey.agent_id == agent_id))
    if not key_row:
        raise HTTPException(status_code=404, detail="API key not found")
    key_row.revoked_at = datetime.utcnow()
    await db.commit()
    return None

# 3. Public Runtime API (/v1)
class PublicChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None

async def _stream_published_agent_chat(
    agent: Agent,
    req: PublicChatRequest,
    db: AsyncSession,
    channel: str,
) -> StreamingResponse:
    if not await chat_rate_limiter.allow(f"slug:{agent.slug}"):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Please wait a moment and try again.")
    if not agent.published_version_id:
        raise HTTPException(status_code=400, detail="This agent has not been published yet.")

    published_version = await db.scalar(
        select(AgentVersion).where(AgentVersion.id == agent.published_version_id)
    )
    if not published_version:
        raise HTTPException(status_code=500, detail="Published version snapshot not found.")

    config = AgentConfig(**published_version.config)
    cache_key = f"pub_{published_version.id}"

    async def event_generator():
        async for sse_chunk in execute_chat_turn(
            db=db,
            agent_id=agent.id,
            config=config,
            cache_key=cache_key,
            user_message=req.message,
            conversation_id=req.conversation_id,
            channel=channel,
        ):
            yield sse_chunk.encode("utf-8")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )

@router.post("/v1/agents/{slug}/chat")
async def public_chat(
    slug: str,
    req: PublicChatRequest,
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing API Key in Authorization header.")

    token = authorization[7:].strip()
    key_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    # Find agent & key
    agent = await db.scalar(select(Agent).where(Agent.slug == slug))
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    key_row = await db.scalar(
        select(ApiKey).where(
            ApiKey.agent_id == agent.id,
            ApiKey.key_hash == key_hash,
            ApiKey.revoked_at.is_(None),
        )
    )
    if not key_row:
        raise HTTPException(status_code=401, detail="Invalid or revoked API key.")

    return await _stream_published_agent_chat(agent=agent, req=req, db=db, channel="api")

@router.post("/v1/agents/{slug}/public-chat")
async def hosted_public_chat(
    slug: str,
    req: PublicChatRequest,
    db: AsyncSession = Depends(get_db),
):
    """Public hosted web app chat endpoint for published agents."""
    agent = await db.scalar(select(Agent).where(Agent.slug == slug))
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return await _stream_published_agent_chat(agent=agent, req=req, db=db, channel="web")

@router.get("/v1/agents/{slug}/public")
async def get_public_agent_meta(slug: str, db: AsyncSession = Depends(get_db)):
    agent = await db.scalar(select(Agent).where(Agent.slug == slug))
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    welcome = "Hello! How can I help you today?"
    starters = []
    if agent.published_version_id:
        v = await db.scalar(select(AgentVersion).where(AgentVersion.id == agent.published_version_id))
        if v:
            welcome = v.config.get("welcome_message", welcome)
            starters = v.config.get("starters", starters)
    else:
        welcome = agent.draft_config.get("welcome_message", welcome)
        starters = agent.draft_config.get("starters", starters)

    from app.db.models import Tool
    voice_tool = await db.scalar(
        select(Tool).where(Tool.agent_id == agent.id, Tool.name == "voice_support")
    )

    return {
        "slug": agent.slug,
        "name": agent.name,
        "description": agent.description,
        "welcome_message": welcome,
        "starters": starters,
        "is_published": bool(agent.published_version_id),
        "voice_enabled": voice_tool is not None,
    }
