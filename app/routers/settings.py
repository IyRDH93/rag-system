import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.llm_service import lm_studio
from app.models.schemas import SettingsResponse, ModelInfo
from app.config import settings

router = APIRouter(prefix="/api/settings", tags=["settings"])
logger = logging.getLogger(__name__)


class ModelSelectRequest(BaseModel):
    model_name: str


@router.get("/", response_model=SettingsResponse)
async def get_settings():
    connected = await lm_studio.is_connected()
    models_raw = await lm_studio.list_models() if connected else []

    models = [
        ModelInfo(
            name=m.get("name", ""),
            size=m.get("size"),
            modified_at=m.get("modified_at", ""),
            digest=m.get("digest"),
        )
        for m in models_raw
    ]

    return SettingsResponse(
        current_model=lm_studio.get_current_model(),
        available_models=models,
        ollama_connected=connected,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        max_context_docs=settings.max_context_docs,
    )


@router.put("/model")
async def set_model(request: ModelSelectRequest):
    lm_studio.set_model(request.model_name)
    return {"success": True, "current_model": request.model_name}


@router.get("/models")
async def list_models():
    connected = await lm_studio.is_connected()
    if not connected:
        raise HTTPException(status_code=503, detail="LM Studio is not connected")
    models = await lm_studio.list_models()
    return {"models": models, "current": lm_studio.get_current_model()}


@router.get("/health")
async def health_check():
    connected = await lm_studio.is_connected()
    return {
        "ollama_connected": connected,
        "current_model": lm_studio.get_current_model(),
        "status": "ok" if connected else "lm_studio_offline",
    }
