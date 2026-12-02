from fastapi import APIRouter, Depends

from app.core.security import require_api_key
from app.dependencies import get_agent_usecase, get_rag_service
from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(prefix="/agent", tags=["agent"], dependencies=[Depends(require_api_key)])


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest) -> ChatResponse:

    return await get_agent_usecase().execute(
        body.prompt,
        body.session_id,
        langsmith_extra={"metadata": {"session_id": body.session_id}},
    )


@router.post("/reindex")
async def reindex() -> dict[str, int]:
    return await get_rag_service().reindex_all()
