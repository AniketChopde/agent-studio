from typing import List, Optional, Literal, Dict, Any, Union
from pydantic import BaseModel, Field
from app.schemas.workflow import WorkflowConfig, WorkflowGraph

class ModelCfg(BaseModel):
    provider: Literal["gemini", "azure_openai"] = "gemini"
    tier: Literal["fast", "pro"] = "fast"
    temperature: float = Field(0.2, ge=0.0, le=2.0)

class KnowledgeCfg(BaseModel):
    enabled: bool = False
    top_k: int = Field(5, ge=1, le=20)

class ToolParamSchema(BaseModel):
    type: Literal["object"] = "object"
    properties: Dict[str, Any] = Field(default_factory=dict)
    required: List[str] = Field(default_factory=list)

class ToolCfg(BaseModel):
    id: str
    kind: Literal["http", "mcp", "builtin"]
    name: str = Field(..., pattern=r"^[a-z][a-z0-9_]{0,63}$")
    description: str = Field(..., min_length=5, max_length=1000)
    params_schema: Optional[ToolParamSchema] = None
    request: Optional[Dict[str, Any]] = None  # method, url, headers, body
    server_url: Optional[str] = None          # for mcp
    require_approval: bool = False

class LimitsCfg(BaseModel):
    max_steps: int = Field(12, ge=1, le=50)
    timeout_s: int = Field(60, ge=5, le=300)
    max_output_chars: int = Field(4000, ge=100, le=50000)

class SubAgentRef(BaseModel):
    sub_agent_id: str
    version_no: Optional[int] = None  # None for draft, pinned int for publish

class AgentConfig(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    slug: str = Field(..., pattern=r"^[a-z0-9-]+$", min_length=2, max_length=64)
    instructions: str = Field(..., min_length=1)
    welcome_message: Optional[str] = "Hello! How can I help you today?"
    starters: List[str] = Field(default_factory=list)
    model: ModelCfg = Field(default_factory=ModelCfg)
    knowledge: KnowledgeCfg = Field(default_factory=KnowledgeCfg)
    tools: List[ToolCfg] = Field(default_factory=list)
    flows: List[str] = Field(default_factory=list)
    sub_agents: List[SubAgentRef] = Field(default_factory=list)
    limits: LimitsCfg = Field(default_factory=LimitsCfg)
    workflow: Optional[Union[WorkflowGraph, WorkflowConfig, Dict[str, Any]]] = None
