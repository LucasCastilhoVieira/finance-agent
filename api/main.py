import asyncio
import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from app.controllers.agent_controller import router as agent_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.core.tracing import configure_tracing
from app.dependencies import get_rag_service

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    setup_logging()
    configure_tracing(settings)
    indexing = None
    if settings.RAG_INDEX_ON_STARTUP:

        indexing = asyncio.create_task(get_rag_service().reindex_all())
    yield
    if indexing and not indexing.done():
        indexing.cancel()


app = FastAPI(title="Finance Agent API", lifespan=lifespan)
app.include_router(agent_router)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000)
