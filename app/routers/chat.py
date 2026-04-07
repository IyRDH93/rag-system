import logging
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.services.rag_service import rag_service
from app.services.llm_service import lm_studio
from app.models.schemas import ChatRequest, ChatResponse, SourceChunk

router = APIRouter(prefix="/api/chat", tags=["chat"])
logger = logging.getLogger(__name__)


@router.post("/query", response_model=ChatResponse)
async def query(request: ChatRequest):
    if not await lm_studio.is_connected():
        raise HTTPException(
            status_code=503,
            detail="LM Studio is not running. Please start the Local Server in LM Studio."
        )

    try:
        result = await rag_service.query(
            question=request.question,
            collection_name=request.collection_name,
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            top_k_docs=request.top_k_docs,
        )

        sources = [
            SourceChunk(
                content=s["content"],
                source=s["source"],
                score=s["score"],
                metadata=s.get("metadata", {}),
            )
            for s in result["sources"]
        ]

        return ChatResponse(
            answer=result["answer"],
            sources=sources,
            model_used=result["model_used"],
            collection_searched=result["collection_searched"],
        )
    except Exception as e:
        logger.error(f"Query error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/stream")
async def query_stream(request: ChatRequest):
    if not await lm_studio.is_connected():
        raise HTTPException(
            status_code=503,
            detail="LM Studio is not running. Please start the Local Server in LM Studio."
        )

    async def event_generator():
        async for chunk in rag_service.query_stream(
            question=request.question,
            collection_name=request.collection_name,
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            top_k_docs=request.top_k_docs,
        ):
            yield chunk

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        }
    )
