from functools import lru_cache

from app.core.config import get_settings
from app.services.memory import ConversationMemory
from app.services.rag_service import RagService
from app.usecases.agent_usecase import AgentUseCase
from infrastructure.groq.client import GroqClient
from infrastructure.mcp.client import MCPClient


@lru_cache
def get_rag_service() -> RagService:
    return RagService(get_settings(), MCPClient())


@lru_cache
def get_agent_usecase() -> AgentUseCase:
    settings = get_settings()
    memory = ConversationMemory(
        max_messages=settings.MEMORY_MAX_MESSAGES,
        max_sessions=settings.MEMORY_MAX_SESSIONS,
        ttl_seconds=settings.MEMORY_TTL_SECONDS,
    )
    return AgentUseCase(settings, GroqClient(), MCPClient(), memory, get_rag_service())
