import os

from app.core.config import Settings


def configure_tracing(settings: Settings) -> None:
    if not settings.LANGSMITH_API_KEY:
        os.environ["LANGCHAIN_TRACING_V2"] = "false"
        return
    values = {
        "LANGCHAIN_TRACING_V2": settings.LANGCHAIN_TRACING_V2,
        "LANGCHAIN_ENDPOINT": settings.LANGCHAIN_ENDPOINT,
        "LANGCHAIN_API_KEY": settings.LANGSMITH_API_KEY,
        "LANGCHAIN_PROJECT": settings.LANGSMITH_PROJECT,

        "LANGSMITH_TRACING": settings.LANGCHAIN_TRACING_V2,
        "LANGSMITH_ENDPOINT": settings.LANGCHAIN_ENDPOINT,
        "LANGSMITH_API_KEY": settings.LANGSMITH_API_KEY,
        "LANGSMITH_PROJECT": settings.LANGSMITH_PROJECT,
    }
    os.environ.update(values)
