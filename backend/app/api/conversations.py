from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional, Any, Dict
from pydantic import BaseModel
from datetime import datetime
from app.db.session import get_db
from app.db.models import Agent, Conversation, Message, Run, RunStep
from app.api.deps import get_current_admin

router = APIRouter(tags=["conversations"], dependencies=[Depends(get_current_admin)])

class ConversationSummaryResponse(BaseModel):
    id: str
    agent_id: str
    channel: str
    created_at: datetime
    message_count: int = 0

    class Config:
        from_attributes = True

class MessageResponse(BaseModel):
    id: str
    role: str
    content: str
    citations: Optional[List[Any]] = None
    created_at: datetime

class RunStepResponse(BaseModel):
    id: str
    seq: int
    type: str
    name: str
    input: Optional[Dict[str, Any]] = None
    output: Optional[Dict[str, Any]] = None
    duration_ms: int

class ConversationDetailResponse(BaseModel):
    id: str
    agent_id: str
    channel: str
    created_at: datetime
    messages: List[MessageResponse]
    run_steps: List[RunStepResponse]

@router.get("/api/agents/{agent_id}/conversations", response_model=List[ConversationSummaryResponse])
async def list_agent_conversations(agent_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Conversation).where(Conversation.agent_id == agent_id).order_by(Conversation.created_at.desc())
    )
    convs = result.scalars().all()
    return [
        ConversationSummaryResponse(
            id=c.id,
            agent_id=c.agent_id,
            channel=c.channel,
            created_at=c.created_at,
            message_count=len(c.messages) if c.messages else 0,
        )
        for c in convs
    ]

@router.get("/api/conversations/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation_detail(conversation_id: str, db: AsyncSession = Depends(get_db)):
    conv = await db.scalar(select(Conversation).where(Conversation.id == conversation_id))
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Get messages
    msg_res = await db.execute(
        select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at.asc())
    )
    messages = msg_res.scalars().all()

    # Get run steps
    run_res = await db.execute(
        select(Run).where(Run.conversation_id == conversation_id).order_by(Run.created_at.desc())
    )
    latest_run = run_res.scalars().first()
    steps = []
    if latest_run:
        step_res = await db.execute(
            select(RunStep).where(RunStep.run_id == latest_run.id).order_by(RunStep.seq.asc())
        )
        steps = step_res.scalars().all()

    return ConversationDetailResponse(
        id=conv.id,
        agent_id=conv.agent_id,
        channel=conv.channel,
        created_at=conv.created_at,
        messages=[
            MessageResponse(
                id=m.id,
                role=m.role,
                content=m.content,
                citations=m.citations,
                created_at=m.created_at,
            )
            for m in messages
        ],
        run_steps=[
            RunStepResponse(
                id=s.id,
                seq=s.seq,
                type=s.type,
                name=s.name,
                input=s.input,
                output=s.output,
                duration_ms=s.duration_ms,
            )
            for s in steps
        ],
    )
