import logging
from typing import Optional, AsyncGenerator
import json

from app.services.vector_store import vector_store
from app.services.llm_service import lm_studio
from app.config import settings

logger = logging.getLogger(__name__)


class RAGService:
    async def query(
        self,
        question: str,
        collection_name: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        top_k_docs: int = 5,
    ) -> dict:
        chunks = vector_store.search(
            query=question,
            collection_name=collection_name,
            n_results=top_k_docs,
        )

        logger.info(f"Retrieved {len(chunks)} chunks for question: {question}")
        for i, c in enumerate(chunks):
            logger.info(f"Chunk {i+1} from {c['source']} (Score: {c['score']}): {c['content'][:100]}...")

        if not chunks:
            return {
                "answer": "No relevant documents found. Please upload some documents first.",
                "sources": [],
                "model_used": model or lm_studio.get_current_model(),
                "collection_searched": collection_name or "all",
            }

        prompt = lm_studio.build_rag_prompt(question, chunks)

        answer = await lm_studio.generate(
            prompt=prompt,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        # Group by source to avoid duplicates in the UI
        unique_sources = {}
        for c in chunks:
            src = c["source"]
            if src not in unique_sources:
                unique_sources[src] = {
                    "content": c["content"][:500] + "..." if len(c["content"]) > 500 else c["content"],
                    "source": src,
                    "score": c["score"],
                    "metadata": c.get("metadata", {}),
                }

        sources = list(unique_sources.values())

        return {
            "answer": answer,
            "sources": sources,
            "model_used": model or lm_studio.get_current_model(),
            "collection_searched": collection_name or "all",
        }

    async def query_stream(
        self,
        question: str,
        collection_name: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        top_k_docs: int = 5,
    ) -> AsyncGenerator[str, None]:
        chunks = vector_store.search(
            query=question,
            collection_name=collection_name,
            n_results=top_k_docs,
        )

        logger.info(f"Stream: Retrieved {len(chunks)} chunks for: {question}")
        for i, c in enumerate(chunks):
            logger.info(f"Stream: Chunk {i+1} from {c['source']} (Score: {c['score']}): {c['content'][:100]}...")

        # Group by source for UI
        unique_sources = {}
        for c in chunks:
            src = c["source"]
            if src not in unique_sources:
                unique_sources[src] = {
                    "content": c["content"][:300] + "..." if len(c["content"]) > 300 else c["content"],
                    "source": src,
                    "score": c["score"],
                }

        sources = list(unique_sources.values())

        yield f"data: {json.dumps({'type': 'sources', 'sources': sources})}\n\n"

        if not chunks:
            yield f"data: {json.dumps({'type': 'token', 'content': 'No relevant documents found.'})}\n\n"
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
            return

        prompt = lm_studio.build_rag_prompt(question, chunks)

        try:
            async for token in lm_studio.generate_stream(
                prompt=prompt,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
            ):
                yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"
        except Exception as e:
            logger.error(f"LM Studio stream error: {e}")
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
            return

        yield f"data: {json.dumps({'type': 'done', 'model': model or lm_studio.get_current_model()})}\n\n"


rag_service = RAGService()
