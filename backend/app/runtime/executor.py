import asyncio
import time
import logging
import uuid
from typing import AsyncGenerator, Any
from langchain_core.messages import HumanMessage, AIMessage
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.models import Conversation, Message, Run, RunStep
from app.schemas.agent_config import AgentConfig
from app.schemas.events import SSEEvent
from app.runtime.factory import agent_factory
from app.runtime.history import last_n_turns
from app.core.config import settings

logger = logging.getLogger("agent_studio.executor")


def normalize_content_to_str(content: Any) -> str:
    """Safely convert message content (which may be str, list of chunks, or dicts) into a plain string."""
    if not content:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                if item.get("type") == "text" and "text" in item:
                    parts.append(item["text"])
                elif "text" in item:
                    parts.append(str(item["text"]))
            elif hasattr(item, "text"):
                parts.append(str(item.text))
        return "".join(parts)
    return str(content)

async def execute_chat_turn(
    db: AsyncSession,
    agent_id: str,
    config: AgentConfig,
    cache_key: str,
    user_message: str,
    conversation_id: str = None,
    channel: str = "test",
) -> AsyncGenerator[str, None]:
    start_time = time.time()
    
    # 0. Input length cap
    MAX_INPUT_CHARS = 8000
    if len(user_message) > MAX_INPUT_CHARS:
        yield SSEEvent.error(
            code="INPUT_TOO_LONG",
            message=f"Message exceeds maximum allowed length of {MAX_INPUT_CHARS} characters.",
        )
        return

    # 1. Resolve or create conversation
    if conversation_id:
        stmt = select(Conversation).where(Conversation.id == conversation_id, Conversation.agent_id == agent_id)
        result = await db.execute(stmt)
        conv = result.scalar_one_or_none()
        if not conv:
            conv = Conversation(id=conversation_id, agent_id=agent_id, channel=channel)
            db.add(conv)
            await db.commit()
    else:
        conversation_id = str(uuid.uuid4())
        conv = Conversation(id=conversation_id, agent_id=agent_id, channel=channel)
        db.add(conv)
        await db.commit()

    # 2. Record human message
    human_msg = Message(
        conversation_id=conversation_id,
        role="human",
        content=user_message,
    )
    db.add(human_msg)

    # 3. Create Run
    run_id = str(uuid.uuid4())
    run = Run(
        id=run_id,
        conversation_id=conversation_id,
        status="running",
    )
    db.add(run)
    await db.commit()

    # Emit run_started event
    yield SSEEvent.run_started(run_id=run_id, conversation_id=conversation_id)

    full_response_text = ""
    input_tokens = len(user_message.split())
    output_tokens = 0
    seq = 0

    try:
        step_map = {}
        if config.workflow:
            node_items = getattr(config.workflow, "nodes", None) or getattr(config.workflow, "steps", None) or []
            for s in node_items:
                step_map[s.id] = s

        agent = await agent_factory.get_agent(config, cache_key=cache_key, agent_id=agent_id)
        thread_config = {
            "configurable": {"thread_id": conversation_id},
            "recursion_limit": config.limits.max_steps * 2 + 2,
        }

        # Stream LangGraph events (retry with exponential backoff on transient 429/5xx/disconnects before tokens)
        backoff_delays = [0.5, 1.5]
        async with asyncio.timeout(config.limits.timeout_s):
            for attempt in range(3):
                try:
                    async for event in agent.astream_events(
                        {"messages": [HumanMessage(content=user_message)]},
                        config=thread_config,
                        version="v2",
                    ):
                        kind = event.get("event")

                        # Workflow node tracking
                        if kind == "on_chain_start":
                            node_name = event.get("name")
                            if node_name in step_map:
                                s = step_map[node_name]
                                yield SSEEvent.node_start(node_id=node_name, node_type=s.type, name=s.name)

                        elif kind == "on_chain_end":
                            node_name = event.get("name")
                            if node_name in step_map:
                                yield SSEEvent.node_end(node_id=node_name, status="success", duration_ms=100)

                        # Streaming LLM tokens
                        if kind == "on_chat_model_stream":
                            chunk = event.get("data", {}).get("chunk")
                            if chunk and hasattr(chunk, "content") and chunk.content:
                                text = normalize_content_to_str(chunk.content)
                                if text:
                                    full_response_text += text
                                    yield SSEEvent.token(text)

                        elif kind == "on_chat_model_end":
                            if not full_response_text:
                                output = event.get("data", {}).get("output")
                                if output and hasattr(output, "content") and output.content:
                                    text = normalize_content_to_str(output.content)
                                    if text:
                                        full_response_text = text
                                        yield SSEEvent.token(text)

                        # Tool execution events
                        elif kind == "on_tool_start":
                            seq += 1
                            tool_name = event.get("name", "unknown")
                            tool_args = event.get("data", {}).get("input")
                            step_id = str(uuid.uuid4())
                            yield SSEEvent.tool_start(step_id=step_id, name=tool_name, args=tool_args)

                        elif kind == "on_tool_end":
                            seq += 1
                            tool_name = event.get("name", "unknown")
                            output = str(event.get("data", {}).get("output", ""))[:500]
                            step_id = str(uuid.uuid4())
                            yield SSEEvent.tool_end(step_id=step_id, name=tool_name, result_preview=output, duration_ms=100)
                    break
                except Exception as stream_err:
                    err_text = str(stream_err)
                    is_transient = any(
                        marker in err_text
                        for marker in ("Server disconnected", "429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "502", "504", "timed out")
                    ) or type(stream_err).__name__ in ("RemoteProtocolError", "ReadTimeout", "ConnectTimeout", "TimeoutError")
                    if attempt < 2 and is_transient and not full_response_text:
                        delay = backoff_delays[attempt]
                        logger.warning(f"Transient upstream error ({err_text}); retrying in {delay}s (attempt {attempt + 1}/2)...")
                        agent_factory.invalidate(cache_key)
                        await asyncio.sleep(delay)
                        agent = await agent_factory.get_agent(config, cache_key=cache_key, agent_id=agent_id)
                        continue
                    raise

        duration_ms = int((time.time() - start_time) * 1000)
        output_tokens = len(full_response_text.split())

        # Save AI Message
        ai_msg_id = str(uuid.uuid4())
        ai_msg = Message(
            id=ai_msg_id,
            conversation_id=conversation_id,
            role="ai",
            content=full_response_text,
        )
        db.add(ai_msg)

        # Update run
        run.status = "succeeded"
        run.latency_ms = duration_ms
        run.input_tokens = input_tokens
        run.output_tokens = output_tokens

        # Record LLM run_step for Trace panel
        step = RunStep(
            run_id=run_id,
            seq=seq + 1,
            type="llm",
            name=f"{config.model.provider}:{config.model.tier}",
            input={"message": user_message},
            output={"content": full_response_text[:1000]},
            duration_ms=duration_ms,
        )
        db.add(step)
        await db.commit()

        yield SSEEvent.done(
            message_id=ai_msg_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=duration_ms,
            citations=[],
        )

    except Exception as e:
        logger.error(f"Error in chat turn: {e}", exc_info=True)
        duration_ms = int((time.time() - start_time) * 1000)
        err_str = str(e)
        if isinstance(e, asyncio.TimeoutError):
            code = "TIMEOUT"
            friendly_msg = f"The request timed out after {config.limits.timeout_s}s. Please try again."
        elif "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
            code = "RATE_LIMITED"
            friendly_msg = "The AI model is temporarily rate-limited. Please wait a few seconds and retry."
        elif "503" in err_str or "UNAVAILABLE" in err_str or "Server disconnected" in err_str:
            code = "UPSTREAM_UNAVAILABLE"
            friendly_msg = "The AI service is temporarily experiencing high demand. Please retry shortly."
        else:
            code = "EXECUTION_ERROR"
            friendly_msg = err_str

        run.status = "failed"
        run.error = f"{code}: {err_str}"
        run.latency_ms = duration_ms
        await db.commit()
        yield SSEEvent.error(code=code, message=friendly_msg)
