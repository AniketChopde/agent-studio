import logging
from typing import List, Dict, Any
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field
from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.db.models import KnowledgeChunk, KnowledgeSource
from app.ingestion.vector_store import AgentVectorStore

logger = logging.getLogger("agent_studio.knowledge_tool")

class KnowledgeSearchInput(BaseModel):
    query: str = Field(..., description="The search query to look up factual information in the agent's documents.")

def create_knowledge_tool(agent_id: str, top_k: int = 5):
    async def search_knowledge(query: str) -> str:
        try:
            store = AgentVectorStore(agent_id)
            matches = await store.search(query, top_k=top_k)
            if not matches:
                return "No relevant documents or information found."

            chunk_ids = [m["chunk_id"] for m in matches]
            async with AsyncSessionLocal() as db:
                stmt = (
                    select(KnowledgeChunk, KnowledgeSource.filename)
                    .join(KnowledgeSource, KnowledgeChunk.source_id == KnowledgeSource.id)
                    .where(KnowledgeChunk.id.in_(chunk_ids))
                )
                res = await db.execute(stmt)
                rows = res.all()

            if not rows:
                return "No matching content retrieved."

            # Preserve the ranked similarity order from vector search
            chunk_map = {str(chunk.id): (chunk, filename) for chunk, filename in rows}
            snippets = []
            for m in matches:
                cid = str(m["chunk_id"])
                if cid in chunk_map:
                    chunk, filename = chunk_map[cid]
                    page = chunk.meta.get("page", 1) if chunk.meta else 1
                    snippets.append(f"[{filename} p.{page}]:\n{chunk.text}")

            return "\n\n---\n\n".join(snippets)

        except Exception as e:
            logger.error(f"Error executing search_knowledge for agent {agent_id}: {e}", exc_info=True)
            return f"Error searching knowledge: {e}"

    return StructuredTool.from_function(
        coroutine=search_knowledge,
        name="search_knowledge",
        description="Searches through the agent's uploaded documents and knowledge base for factual information. Returns relevant snippets with page citations.",
        args_schema=KnowledgeSearchInput,
    )
