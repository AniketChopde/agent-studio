from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from app.db.session import get_db
from app.db.models import Agent
from app.schemas.api import AgentCreateRequest, AgentUpdateRequest, AgentResponse
from app.schemas.agent_config import AgentConfig
from app.api.deps import get_current_admin
from app.runtime.factory import agent_factory

router = APIRouter(prefix="/agents", tags=["agents"], dependencies=[Depends(get_current_admin)])

@router.get("", response_model=List[AgentResponse])
async def list_agents(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Agent).order_by(Agent.created_at.desc()))
    agents = result.scalars().all()
    return agents

@router.post("", response_model=AgentResponse, status_code=status.HTTP_201_CREATED)
async def create_agent(req: AgentCreateRequest, db: AsyncSession = Depends(get_db)):
    # Check slug uniqueness
    existing = await db.execute(select(Agent).where(Agent.slug == req.slug))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Slug already exists")

    # Initial draft config
    initial_config = AgentConfig(
        name=req.name,
        slug=req.slug,
        instructions=req.instructions,
        welcome_message="Hello! How can I help you today?",
        starters=["What can you do?", "Help me with my order"],
    )

    agent = Agent(
        slug=req.slug,
        name=req.name,
        description=req.description,
        draft_config=initial_config.model_dump(),
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return agent

@router.get("/{agent_id}", response_model=AgentResponse)
async def get_agent(agent_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent

@router.put("/{agent_id}", response_model=AgentResponse)
async def update_agent(agent_id: str, req: AgentUpdateRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    if req.name is not None:
        agent.name = req.name
    if req.description is not None:
        agent.description = req.description
    if req.draft_config is not None:
        # Enforce slug matches agent's slug
        req.draft_config.slug = agent.slug
        agent.draft_config = req.draft_config.model_dump()
        # Invalidate draft cache
        agent_factory.invalidate(f"draft_{agent.id}")

    await db.commit()
    await db.refresh(agent)
    return agent

@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agent(agent_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    agent_factory.invalidate(f"draft_{agent.id}")
    await db.delete(agent)
    await db.commit()
    return None
