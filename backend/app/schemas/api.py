from typing import List, Optional, Any, Dict
from pydantic import BaseModel, Field
from datetime import datetime
from app.schemas.agent_config import AgentConfig

# Auth
class LoginRequest(BaseModel):
    email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

# Agent API
class AgentCreateRequest(BaseModel):
    name: str
    slug: str
    description: Optional[str] = None
    instructions: str = "You are a helpful assistant."

class AgentUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    draft_config: Optional[AgentConfig] = None

class AgentResponse(BaseModel):
    id: str
    slug: str
    name: str
    description: Optional[str]
    draft_config: AgentConfig
    published_version_id: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# Publish & Versions
class PublishRequest(BaseModel):
    note: Optional[str] = None

class AgentVersionResponse(BaseModel):
    id: str
    agent_id: str
    version_no: int
    config: Dict[str, Any]
    note: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True

# Chat
class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None

class ApprovalDecisionRequest(BaseModel):
    approved: bool
    reason: Optional[str] = None
