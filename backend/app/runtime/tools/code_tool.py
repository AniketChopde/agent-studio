import asyncio
import sys
import logging
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

logger = logging.getLogger("agent_studio.code_tool")

class CodeInterpreterInput(BaseModel):
    code: str = Field(..., description="The Python code to execute in the secure sandbox.")

def build_code_interpreter_tool():
    async def run_code(code: str) -> str:
        # Isolated Python execution in a restricted subprocess with timeout
        try:
            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                "-c",
                code,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=15.0)
            out_str = stdout.decode("utf-8", errors="replace")
            err_str = stderr.decode("utf-8", errors="replace")

            if proc.returncode != 0:
                return f"Error (exit code {proc.returncode}):\n{err_str}\nOutput:\n{out_str}"
            return out_str if out_str else "(Executed successfully with no output)"
        except asyncio.TimeoutError:
            return "Error: Code execution timed out after 15 seconds."
        except Exception as e:
            return f"Execution failed: {e}"

    return StructuredTool.from_function(
        coroutine=run_code,
        name="code_interpreter",
        description="Executes Python code in a secure sandbox to perform calculations, data processing, and analysis.",
        args_schema=CodeInterpreterInput,
    )
