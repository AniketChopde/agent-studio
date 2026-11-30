import json
import logging
from typing import List, Dict, Any
from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.db.models import Tool
from app.core.crypto import decrypt_secret
from app.runtime.tools.http_tool import build_http_tool
from app.runtime.tools.code_tool import build_code_interpreter_tool
from app.runtime.tools.knowledge_tool import create_knowledge_tool
from app.runtime.tools.scrape_tool import build_web_fetch_tool
from app.runtime.tools.sales_tools import build_sales_tools
from app.runtime.tools.domain_tools import build_appointment_tools, build_ticket_tools
from app.runtime.tools.search_tool import build_internet_search_tools
from app.runtime.tools.safe_wrapper import wrap_tool_safely

logger = logging.getLogger("agent_studio.registry")

async def load_tools_for_agent(agent_id: str, knowledge_enabled: bool = False, top_k: int = 5, max_output_chars: int = 4000) -> List[Any]:
    tools = []

    # 1. Knowledge RAG tool
    if knowledge_enabled:
        tools.append(create_knowledge_tool(agent_id, top_k=top_k))

    # 2. Database configured tools
    async with AsyncSessionLocal() as db:
        stmt = select(Tool).where(Tool.agent_id == agent_id)
        res = await db.execute(stmt)
        tool_rows = res.scalars().all()

        for t in tool_rows:
            try:
                secret_map = {}
                if t.secrets_enc:
                    decrypted_json = decrypt_secret(t.secrets_enc)
                    if decrypted_json:
                        secret_map = json.loads(decrypted_json)

                if t.kind == "http":
                    http_t = build_http_tool(
                        tool_id=t.id,
                        name=t.name,
                        description=t.config.get("description", t.name),
                        config=t.config,
                        secret_map=secret_map,
                    )
                    tools.append(http_t)

                elif t.kind == "builtin" and t.name == "code_interpreter":
                    tools.append(build_code_interpreter_tool())

                elif t.kind == "builtin" and t.name == "web_fetch_page":
                    tools.append(build_web_fetch_tool())

                elif t.kind == "builtin" and t.name == "sales_suite":
                    tools.extend(build_sales_tools())

                elif t.kind == "builtin" and t.name == "appointment_booking":
                    tools.extend(build_appointment_tools(agent_id=agent_id))

                elif t.kind == "builtin" and t.name == "ticket_resolution":
                    tools.extend(build_ticket_tools(agent_id=agent_id))

                elif t.kind == "builtin" and t.name == "internet_search":
                    tools.extend(build_internet_search_tools())

                elif t.kind == "builtin" and t.name == "voice_support":
                    # Voice support enables STT->LLM->TTS in the chat UI; no extra LLM tool needed
                    pass

                elif t.kind == "builtin":
                    sales_map = {st.name: st for st in build_sales_tools()}
                    if t.name in sales_map:
                        tools.append(sales_map[t.name])

            except Exception as e:
                logger.error(f"Failed to load tool {t.name} ({t.id}): {e}", exc_info=True)

    return [wrap_tool_safely(t, max_output_chars=max_output_chars) for t in tools]
