from typing import List, Optional, Literal, Dict, Any
from pydantic import BaseModel, Field

class NodePosition(BaseModel):
    x: float
    y: float

class GraphNode(BaseModel):
    id: str
    type: Literal["trigger", "knowledge", "condition", "action", "ai_response", "reply"]
    name: str = Field(..., max_length=100)
    position: NodePosition
    config: Dict[str, Any] = Field(default_factory=dict)

class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    sourceHandle: Optional[str] = None  # "yes" | "no" for condition nodes
    label: Optional[str] = None

class WorkflowGraph(BaseModel):
    version: int = 1
    enabled: bool = False
    nodes: List[GraphNode] = Field(default_factory=list)
    edges: List[GraphEdge] = Field(default_factory=list)

# Backward-compatible alias
WorkflowConfig = WorkflowGraph
