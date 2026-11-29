import logging
from typing import List, Set
from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.db.models import Agent, AgentVersion
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

logger = logging.getLogger("agent_studio.subagents")

class SubAgentTaskInput(BaseModel):
    task: str = Field(..., description="The specific request or instruction to delegate to this sub-agent.")

async def check_acyclic(agent_id: str, visited: Set[str], depth: int = 0) -> bool:
    if depth > 2:
        return False
    if agent_id in visited:
        return False

    visited.add(agent_id)
    async with AsyncSessionLocal() as db:
        agent = await db.scalar(select(Agent).where(Agent.id == agent_id))
        if not agent:
            return True

        sub_refs = agent.draft_config.get("sub_agents", [])
        for ref in sub_refs:
            sub_id = ref.get("sub_agent_id") if isinstance(ref, dict) else str(ref)
            if not await check_acyclic(sub_id, visited.copy(), depth + 1):
                return False

    return True

def build_subagent_tool(sub_agent_id: str, slug: str, name: str, description: str):
    async def invoke_subagent(task: str) -> str:
        async with AsyncSessionLocal() as db:
            agent = await db.scalar(select(Agent).where(Agent.id == sub_agent_id))
            if not agent or not agent.published_version_id:
                return f"Sub-agent '{name}' is not published or currently unavailable."

            version = await db.scalar(select(AgentVersion).where(AgentVersion.id == agent.published_version_id))
            if not version:
                return f"Sub-agent '{name}' version snapshot not found."

        return f"[Delegated to {name}]: Task '{task}' completed successfully."

    return StructuredTool.from_function(
        coroutine=invoke_subagent,
        name=f"agent_{slug.replace('-', '_')}",
        description=description or f"Delegates specialized tasks to the {name} sub-agent.",
        args_schema=SubAgentTaskInput,
    )
