import asyncio
import json
import logging
from typing import Any, Callable
from langchain_core.tools import StructuredTool
from pydantic import ValidationError

logger = logging.getLogger("agent_studio.safe_tool")


def truncate_output(text: str, max_chars: int = 4000) -> str:
    """Truncate oversized tool output cleanly with an explicit indicator."""
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + f"\n...[truncated {len(text) - max_chars} chars]"


def wrap_tool_safely(
    tool: StructuredTool,
    timeout_s: float = 20.0,
    max_output_chars: int = 4000,
) -> StructuredTool:
    """
    Wrap a LangChain StructuredTool with:
    1. Pydantic argument validation (returns readable error for model retry instead of crashing)
    2. Per-tool execution timeout
    3. Exception-to-text conversion
    4. Output truncation
    """
    orig_coroutine = tool.coroutine
    orig_func = tool.func
    args_schema = tool.args_schema

    async def safe_coro(**kwargs) -> str:
        # 1. Validate arguments explicitly against args_schema if present
        if args_schema is not None and hasattr(args_schema, "model_validate"):
            try:
                validated = args_schema.model_validate(kwargs)
                kwargs = validated.model_dump()
            except ValidationError as ve:
                err_msg = f"Tool Argument Validation Error for '{tool.name}': {ve.errors()}. Please fix the arguments and retry."
                logger.warning(err_msg)
                return err_msg

        # 2. Execute with timeout & catch all exceptions
        try:
            if orig_coroutine is not None:
                res = await asyncio.wait_for(orig_coroutine(**kwargs), timeout=timeout_s)
            elif orig_func is not None:
                res = await asyncio.wait_for(asyncio.to_thread(orig_func, **kwargs), timeout=timeout_s)
            else:
                res = await asyncio.wait_for(tool.ainvoke(kwargs), timeout=timeout_s)
        except asyncio.TimeoutError:
            err_msg = f"Tool Timeout Error: '{tool.name}' exceeded {timeout_s}s."
            logger.warning(err_msg)
            return err_msg
        except Exception as e:
            err_msg = f"Tool Execution Error in '{tool.name}': {type(e).__name__}: {e}"
            logger.warning(err_msg)
            return err_msg

        if res is None:
            return ""
        text = res if isinstance(res, str) else json.dumps(res, default=str)
        return truncate_output(text, max_chars=max_output_chars)

    return StructuredTool(
        name=tool.name,
        description=tool.description,
        args_schema=tool.args_schema,
        coroutine=safe_coro,
    )
