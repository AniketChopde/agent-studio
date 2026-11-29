from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.session import get_db
from app.db.models import Agent
from app.schemas.api import ChatRequest
from app.schemas.agent_config import AgentConfig
from app.api.deps import get_current_admin
from app.runtime.executor import execute_chat_turn

router = APIRouter(tags=["chat"])

@router.post("/agents/{agent_id}/test-chat", dependencies=[Depends(get_current_admin)])
async def test_chat(agent_id: str, req: ChatRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    config = AgentConfig(**agent.draft_config)
    cache_key = f"draft_{agent.id}"

    async def event_generator():
        async for sse_chunk in execute_chat_turn(
            db=db,
            agent_id=agent.id,
            config=config,
            cache_key=cache_key,
            user_message=req.message,
            conversation_id=req.conversation_id,
            channel="test",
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
