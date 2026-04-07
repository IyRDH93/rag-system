import json
import logging
from typing import List, Optional, AsyncGenerator
import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_current_model: str = settings.default_llm_model


class LMStudioService:
    """LM Studio local inference via its OpenAI-compatible API (port 1234)."""

    def __init__(self):
        self.base_url = settings.lm_studio_base_url.rstrip("/")
        self.timeout = 120.0

    # ------------------------------------------------------------------ #
    # Connection / model discovery
    # ------------------------------------------------------------------ #

    async def is_connected(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self.base_url}/v1/models")
                return resp.status_code == 200
        except Exception as e:
            logger.warning(f"LM Studio connection failed ({self.base_url}): {e}")
            return False

    async def list_models(self) -> List[dict]:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(f"{self.base_url}/v1/models")
                resp.raise_for_status()
                data = resp.json()
                # OpenAI format: {"data": [{"id": "...", "object": "model", ...}]}
                models = data.get("data", [])
                return [
                    {
                        "name": m.get("id", ""),
                        "size": None,
                        "modified_at": None,
                        "digest": None,
                    }
                    for m in models
                ]
        except Exception as e:
            logger.error(f"Failed to list LM Studio models: {e}")
            return []

    def get_current_model(self) -> str:
        return _current_model

    def set_model(self, model_name: str):
        global _current_model
        _current_model = model_name
        logger.info(f"LM Studio model set to: {model_name}")

    # ------------------------------------------------------------------ #
    # Generation (non-streaming)
    # ------------------------------------------------------------------ #

    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        logger.info(f"Generating answer with model: {model or _current_model}")
        logger.debug(f"Full Prompt:\n{prompt}")
        model = model or _current_model
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/v1/chat/completions", json=payload
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("error"):
                raise RuntimeError(f"LM Studio: {data['error']}")
            return data["choices"][0]["message"]["content"]

    # ------------------------------------------------------------------ #
    # Generation (streaming)
    # ------------------------------------------------------------------ #

    async def generate_stream(
        self,
        prompt: str,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> AsyncGenerator[str, None]:
        logger.info(f"Generating stream with model: {model or _current_model}")
        logger.debug(f"Full Prompt:\n{prompt}")
        model = model or _current_model
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream(
                "POST", f"{self.base_url}/v1/chat/completions", json=payload
            ) as resp:
                if resp.status_code != 200:
                    body = await resp.aread()
                    try:
                        err_data = json.loads(body)
                        err = (
                            err_data.get("error", {}).get("message")
                            or err_data.get("error")
                            or body.decode()
                        )
                    except Exception:
                        err = body.decode()
                    raise RuntimeError(f"LM Studio error ({resp.status_code}): {err}")

                async for line in resp.aiter_lines():
                    line = line.strip()
                    if not line or line == "data: [DONE]":
                        continue
                    if not line.startswith("data: "):
                        continue
                    try:
                        data = json.loads(line[6:])
                        if data.get("error"):
                            raise RuntimeError(f"LM Studio: {data['error']}")
                        delta = data["choices"][0].get("delta", {})
                        token = delta.get("content", "")
                        if token:
                            yield token
                        finish = data["choices"][0].get("finish_reason")
                        if finish:
                            break
                    except json.JSONDecodeError:
                        continue

    # ------------------------------------------------------------------ #
    # Prompt builder
    # ------------------------------------------------------------------ #

    def build_rag_prompt(self, question: str, context_chunks: List[dict]) -> str:
        context_parts = []
        for i, chunk in enumerate(context_chunks, 1):
            source = chunk.get("source", "Unknown")
            content = chunk.get("content", "")
            context_parts.append(f"[Source {i}: {source}]\n{content}")

        context = "\n\n---\n\n".join(context_parts)

        return (
            "You are a helpful assistant that answers questions based on the provided context.\n"
            "Use only the information in the context to answer the question. "
            "If the context doesn't contain enough information, say so clearly.\n"
            "Always cite the source (e.g., [Source 1]) when using information from the context.\n\n"
            f"Context:\n{context}\n\n"
            f"Question: {question}\n\n"
            "Answer:"
        )


# single shared instance
lm_studio = LMStudioService()
