import logging
from typing import List, Set, Any
from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.db.models import Agent, AgentVersion
from langchain_core.messages import HumanMessage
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
        from app.schemas.agent_config import AgentConfig
        from app.runtime.factory import agent_factory
        import uuid

        async with AsyncSessionLocal() as db:
            agent = await db.scalar(select(Agent).where(Agent.id == sub_agent_id))
            if not agent or not agent.published_version_id:
                return f"Sub-agent '{name}' is not published or currently unavailable."

            version = await db.scalar(select(AgentVersion).where(AgentVersion.id == agent.published_version_id))
            if not version:
                return f"Sub-agent '{name}' version snapshot not found."

            sub_config = AgentConfig(**version.config)
            cache_key = f"pub_{version.id}"

        compiled = await agent_factory.get_agent(sub_config, cache_key=cache_key, agent_id=sub_agent_id)
        res = await compiled.ainvoke(
            {"messages": [HumanMessage(content=task)]},
            config={"configurable": {"thread_id": f"sub_{uuid.uuid4().hex}"}},
        )
        msgs = res.get("messages", [])
        if msgs:
            last = msgs[-1]
            content = last.content if hasattr(last, "content") else str(last)
            if isinstance(content, list):
                content = "".join(
                    c.get("text", "") if isinstance(c, dict) else str(c) for c in content
                )
            return str(content)
        return f"Sub-agent '{name}' returned no output."

    return StructuredTool.from_function(
        coroutine=invoke_subagent,
        name=f"agent_{slug.replace('-', '_')}",
        description=description or f"Delegates specialized tasks to the {name} sub-agent.",
        args_schema=SubAgentTaskInput,
    )


async def load_subagent_tools(sub_refs: List[Any], parent_agent_id: str | None = None) -> List[StructuredTool]:
    """Load real executable tools for all attached published sub-agents (with cycle check)."""
    if not sub_refs:
        return []
    tools: List[StructuredTool] = []
    async with AsyncSessionLocal() as db:
        for ref in sub_refs:
            sub_id = ref.sub_agent_id if hasattr(ref, "sub_agent_id") else (ref.get("sub_agent_id") if isinstance(ref, dict) else str(ref))
            if not sub_id or sub_id == parent_agent_id:
                continue
            if parent_agent_id and not await check_acyclic(sub_id, {parent_agent_id}, depth=1):
                logger.warning(f"Skipping cyclic sub-agent reference: {parent_agent_id} -> {sub_id}")
                continue
            ag = await db.scalar(select(Agent).where(Agent.id == sub_id))
            if ag and ag.published_version_id:
                tools.append(
                    build_subagent_tool(
                        sub_agent_id=ag.id,
                        slug=ag.slug,
                        name=ag.name,
                        description=ag.description or f"Delegate tasks to {ag.name}",
                    )
                )
    return tools
