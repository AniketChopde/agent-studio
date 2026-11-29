import logging
from typing import Dict, Any, List
from langchain_core.tools import StructuredTool

logger = logging.getLogger("agent_studio.mcp_tool")

def sanitize_schema_for_gemini(schema: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sanitizes JSON schemas to ensure Gemini function calling compatibility:
    - Dereferences or flattens anyOf / oneOf
    - Strips unsupported schema keys ($ref, $schema, additionalProperties)
    """
    clean = {}
    for k, v in schema.items():
        if k in ("$ref", "$schema", "additionalProperties"):
            continue
        if k == "anyOf" and isinstance(v, list) and len(v) > 0:
            # Flatten anyOf to the first non-null variant
            non_null = [item for item in v if item.get("type") != "null"]
            if non_null:
                clean.update(sanitize_schema_for_gemini(non_null[0]))
            continue
        if isinstance(v, dict):
            clean[k] = sanitize_schema_for_gemini(v)
        elif isinstance(v, list):
            clean[k] = [sanitize_schema_for_gemini(item) if isinstance(item, dict) else item for item in v]
        else:
            clean[k] = v
    return clean
