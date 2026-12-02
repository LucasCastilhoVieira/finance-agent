from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )


    GROQ_API_KEYS: str
    LLM_MODEL: str = "llama-3.3-70b-versatile"
    LLM_TEMPERATURE: float = 0.3
    LLM_MAX_TOKENS: int = 1024


    AGENT_MAX_STEPS: int = 6
    MEMORY_MAX_MESSAGES: int = 12
    MEMORY_MAX_SESSIONS: int = 500
    MEMORY_TTL_SECONDS: int = 3600


    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    CHUNK_SIZE: int = 500
    CHUNK_OVERLAP: int = 50
    TOP_K: int = 5
    KNOWLEDGE_DIR: Path = BASE_DIR / "knowledge"
    CHROMA_DIR: Path = BASE_DIR / "chroma_db"
    RAG_INDEX_ON_STARTUP: bool = True


    LANGSMITH_API_KEY: str = ""
    LANGSMITH_PROJECT: str = "finance-agent"
    LANGCHAIN_TRACING_V2: str = "false"
    LANGCHAIN_ENDPOINT: str = "https://api.smith.langchain.com"


    MCP_PYTHON_PATH: str = "python3"
    MCP_SERVER_PATH: str = str(BASE_DIR.parent / "mcp_server")


    API_SHARED_SECRET: str = ""

    @property
    def groq_keys(self) -> list[str]:
        return [k.strip() for k in self.GROQ_API_KEYS.split(",") if k.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
