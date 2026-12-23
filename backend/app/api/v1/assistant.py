from fastapi import APIRouter, Depends

from app.ai.animal_care_rag import KnowledgeBase, get_knowledge_base
from app.core.dependencies import get_current_user
from app.core.exceptions import AppError
from app.core.rate_limit import assistant_limiter
from app.integrations.groq_client import GroqChatClient, get_chat_client
from app.models.user import User
from app.schemas.assistant import ChatRequest, ChatResponse, SourcesResponse
from app.services import assistant_service

router = APIRouter(prefix="/assistant", tags=["Animal-care assistant"])


@router.post("/chat", response_model=ChatResponse)
def chat(
    data: ChatRequest,
    user: User = Depends(get_current_user),
    kb: KnowledgeBase | None = Depends(get_knowledge_base),
    llm: GroqChatClient | None = Depends(get_chat_client),
):
    """Ask a general animal-care question. The answer cites knowledge-base passages as [1], [2]...
    which match `sources[].ref`. Show `safety_notes` prominently, and when `urgent` is true offer
    a button to report an emergency. Not veterinary advice: no diagnosis, medicines or doses."""
    limiter, key = assistant_limiter(), f"user:{user.id}"
    wait = limiter.retry_after(key)
    if wait:
        raise AppError(429, "too_many_questions", f"Question limit reached. Try again in {wait // 60 + 1} minutes.")
    limiter.hit(key)
    return assistant_service.answer(data.question, kb, llm, data.animal_type)


@router.get("/sources", response_model=SourcesResponse)
def sources(_: User = Depends(get_current_user), kb: KnowledgeBase | None = Depends(get_knowledge_base)):
    """Documents in the knowledge base (for an 'About the assistant' screen)."""
    return assistant_service.list_sources(kb)
