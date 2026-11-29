import asyncio
import logging
from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.db.models import KnowledgeSource, KnowledgeChunk
from app.ingestion.parsers import parse_file
from app.ingestion.chunker import chunk_text
from app.ingestion.vector_store import AgentVectorStore

logger = logging.getLogger("agent_studio.ingestion")

_agent_locks = {}

def get_agent_lock(agent_id: str) -> asyncio.Lock:
    if agent_id not in _agent_locks:
        _agent_locks[agent_id] = asyncio.Lock()
    return _agent_locks[agent_id]

async def process_knowledge_source(source_id: str, file_bytes: bytes):
    async with AsyncSessionLocal() as db:
        stmt = select(KnowledgeSource).where(KnowledgeSource.id == source_id)
        res = await db.execute(stmt)
        source = res.scalar_one_or_none()
        if not source:
            return

        lock = get_agent_lock(source.agent_id)
        async with lock:
            try:
                source.status = "processing"
                await db.commit()

                # 1. Parse
                pages = parse_file(file_bytes, source.filename)

                # 2. Chunk
                chunks_data = chunk_text(pages)
                if not chunks_data:
                    raise ValueError("No text could be extracted or chunked from document.")

                # 3. Save chunks in DB
                chunk_records = []
                for c in chunks_data:
                    record = KnowledgeChunk(
                        source_id=source.id,
                        agent_id=source.agent_id,
                        ordinal=c["ordinal"],
                        text=c["text"],
                        meta=c["meta"],
                    )
                    db.add(record)
                    chunk_records.append(record)
                await db.commit()

                # Refresh chunk records to get their IDs
                for r in chunk_records:
                    await db.refresh(r)

                # 4. Embed & Index in FAISS in small batches
                store = AgentVectorStore(source.agent_id)
                batch_size = 16
                for i in range(0, len(chunk_records), batch_size):
                    batch = chunk_records[i : i + batch_size]
                    texts = [b.text for b in batch]
                    ids = [b.id for b in batch]
                    await store.add_texts(texts, ids)

                source.status = "ready"
                source.chunk_count = len(chunk_records)
                source.error = None
                await db.commit()
                logger.info(f"Source {source.filename} ({source.id}) indexed successfully with {len(chunk_records)} chunks.")

            except Exception as e:
                logger.error(f"Failed to ingest source {source.id}: {e}", exc_info=True)
                source.status = "failed"
                source.error = str(e)
                await db.commit()
