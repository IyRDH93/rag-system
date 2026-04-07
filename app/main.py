import logging
import warnings
import os

# Silence all telemetry and annoying macOS warnings IMMEDIATELY
os.environ["ANONYMIZED_TELEMETRY"] = "False"
os.environ["CHROMA_TELEMETRY_DISABLE"] = "True"
from urllib3.exceptions import NotOpenSSLWarning
warnings.filterwarnings("ignore", category=NotOpenSSLWarning)

print("\n🚀 Starting RAG System...")
print("📦 Loading AI models (this may take a minute on first run)...")

from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import documents, chat, settings as settings_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logging.getLogger("app").setLevel(logging.DEBUG)

app = FastAPI(
    title=settings.app_title,
    description="A local RAG system supporting structured, semi-structured, and unstructured data.",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(settings_router.router)

static_path = Path(__file__).parent.parent / "static"
app.mount("/static", StaticFiles(directory=str(static_path)), name="static")


@app.get("/", include_in_schema=False)
async def root():
    return FileResponse(str(static_path / "index.html"))


@app.get("/health")
async def health():
    return {"status": "ok", "version": "2.0.0"}
