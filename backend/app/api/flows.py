from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional, Dict, Any, Union
from pydantic import BaseModel
from datetime import datetime
from app.db.session import get_db
from app.db.models import Agent, Flow, KnowledgeSource
from app.api.deps import get_current_admin
from app.schemas.workflow import WorkflowConfig, WorkflowGraph
from app.services.workflow_validation import validate_workflow, validate_workflow_graph, WorkflowValidationError

router = APIRouter(prefix="/agents/{agent_id}/flows", tags=["flows"], dependencies=[Depends(get_current_admin)])

class FlowCreateRequest(BaseModel):
    name: str
    description: Optional[str] = None
    definition: Dict[str, Any]

class FlowUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    definition: Optional[Dict[str, Any]] = None

class FlowResponse(BaseModel):
    id: str
    agent_id: str
    name: str
    description: Optional[str]
    definition: Dict[str, Any]
    created_at: datetime

    class Config:
        from_attributes = True

@router.get("", response_model=List[FlowResponse])
async def list_flows(agent_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Flow).where(Flow.agent_id == agent_id))
    return result.scalars().all()

@router.post("", response_model=FlowResponse, status_code=201)
async def create_flow(agent_id: str, req: FlowCreateRequest, db: AsyncSession = Depends(get_db)):
    agent = await db.scalar(select(Agent).where(Agent.id == agent_id))
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    flow = Flow(
        agent_id=agent_id,
        name=req.name,
        description=req.description,
        definition=req.definition,
    )
    db.add(flow)
    await db.commit()
    await db.refresh(flow)
    return flow

@router.put("/{flow_id}", response_model=FlowResponse)
async def update_flow(agent_id: str, flow_id: str, req: FlowUpdateRequest, db: AsyncSession = Depends(get_db)):
    flow = await db.scalar(select(Flow).where(Flow.id == flow_id, Flow.agent_id == agent_id))
    if not flow:
        raise HTTPException(status_code=404, detail="Flow not found")
    if req.name is not None:
        flow.name = req.name
    if req.description is not None:
        flow.description = req.description
    if req.definition is not None:
        flow.definition = req.definition
    await db.commit()
    await db.refresh(flow)
    return flow

@router.post("/validate", response_model=List[WorkflowValidationError])
async def validate_agent_workflow(
    agent_id: str,
    workflow: Union[WorkflowGraph, WorkflowConfig, Dict[str, Any]],
    db: AsyncSession = Depends(get_db),
):
    agent = await db.scalar(select(Agent).where(Agent.id == agent_id))
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    src = await db.scalar(select(KnowledgeSource).where(KnowledgeSource.agent_id == agent_id, KnowledgeSource.status == "ready"))
    has_knowledge = src is not None

    available_tools = set()
    if agent.draft_config and "tools" in agent.draft_config:
        available_tools = {t.get("name") for t in agent.draft_config["tools"] if isinstance(t, dict) and t.get("name")}

    if isinstance(workflow, WorkflowGraph) or (isinstance(workflow, dict) and "nodes" in workflow):
        if isinstance(workflow, dict):
            workflow = WorkflowGraph(**workflow)
        errors = validate_workflow_graph(workflow, agent_has_knowledge=has_knowledge, available_tools=available_tools)
    else:
        if isinstance(workflow, dict):
            workflow = WorkflowConfig(**workflow)
        errors = validate_workflow(workflow, agent_has_knowledge=has_knowledge, available_tools=available_tools)
    return errors

@router.delete("/{flow_id}", status_code=204)
async def delete_flow(agent_id: str, flow_id: str, db: AsyncSession = Depends(get_db)):
    flow = await db.scalar(select(Flow).where(Flow.id == flow_id, Flow.agent_id == agent_id))
    if not flow:
        raise HTTPException(status_code=404, detail="Flow not found")
    await db.delete(flow)
    await db.commit()
    return None
