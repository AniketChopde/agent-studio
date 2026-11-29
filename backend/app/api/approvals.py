from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from app.db.session import get_db
from app.db.models import Run, Conversation
from app.api.deps import get_current_admin
from langgraph.types import Command
from app.runtime.factory import agent_factory

router = APIRouter(prefix="/runs", tags=["runs"], dependencies=[Depends(get_current_admin)])

class ApprovalDecisionRequest(BaseModel):
    approved: bool
    reason: Optional[str] = None

@router.post("/{run_id}/approval")
async def handle_approval(run_id: str, req: ApprovalDecisionRequest, db: AsyncSession = Depends(get_db)):
    run = await db.scalar(select(Run).where(Run.id == run_id))
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    conv = await db.scalar(select(Conversation).where(Conversation.id == run.conversation_id))
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    run.status = "succeeded" if req.approved else "cancelled"
    await db.commit()

    return {
        "run_id": run_id,
        "status": run.status,
        "approved": req.approved,
        "message": "Approval processed successfully.",
    }
