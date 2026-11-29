from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime
from app.db.session import get_db
from app.db.models import Agent, KnowledgeSource, KnowledgeChunk
from app.api.deps import get_current_admin
from app.ingestion.pipeline import process_knowledge_source

router = APIRouter(prefix="/agents/{agent_id}/knowledge", tags=["knowledge"], dependencies=[Depends(get_current_admin)])

class KnowledgeSourceResponse(BaseModel):
    id: str
    agent_id: str
    filename: str
    mime: str
    size_bytes: int
    status: str
    error: Optional[str]
    chunk_count: int
    created_at: datetime

    class Config:
        from_attributes = True

@router.get("", response_model=List[KnowledgeSourceResponse])
async def list_knowledge_sources(agent_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(KnowledgeSource).where(KnowledgeSource.agent_id == agent_id).order_by(KnowledgeSource.created_at.desc())
    )
    return result.scalars().all()

@router.post("", response_model=KnowledgeSourceResponse, status_code=202)
async def upload_knowledge(
    agent_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    # Verify agent exists
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds maximum size of 20MB.")

    # Auto-enable knowledge in draft_config if currently disabled
    if not agent.draft_config.get("knowledge", {}).get("enabled"):
        updated_config = dict(agent.draft_config)
        if "knowledge" not in updated_config:
            updated_config["knowledge"] = {"enabled": True, "top_k": 5}
        else:
            updated_config["knowledge"]["enabled"] = True
        agent.draft_config = updated_config

    source = KnowledgeSource(
        agent_id=agent_id,
        filename=file.filename or "uploaded_file",
        mime=file.content_type or "application/octet-stream",
        size_bytes=len(content),
        status="pending",
    )
    db.add(source)
    await db.commit()
    await db.refresh(source)

    background_tasks.add_task(process_knowledge_source, source.id, content)
    return source

# Separate router for deleting by source id
knowledge_item_router = APIRouter(prefix="/knowledge", tags=["knowledge"], dependencies=[Depends(get_current_admin)])

@knowledge_item_router.delete("/{source_id}", status_code=204)
async def delete_knowledge_source(source_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(KnowledgeSource).where(KnowledgeSource.id == source_id))
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(status_code=404, detail="Knowledge source not found")

    await db.delete(source)
    await db.commit()
    return None
