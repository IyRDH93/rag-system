import os
from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    lm_studio_base_url: str = "http://localhost:1234"
    chroma_db_path: str = "./vector_db"
    upload_dir: str = "./data/uploads"
    chunk_size: int = 1000
    chunk_overlap: int = 200
    embedding_model: str = "all-MiniLM-L6-v2"
    default_llm_model: str = "local-model"
    max_context_docs: int = 5
    app_title: str = "RAG System"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()

# Ensure directories exist
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
Path(settings.chroma_db_path).mkdir(parents=True, exist_ok=True)

SUPPORTED_EXTENSIONS = {
    # Structured
    ".csv": "structured",
    ".xlsx": "structured",
    ".xls": "structured",
    ".json": "structured",
    # Semi-structured
    ".xml": "semi-structured",
    ".html": "semi-structured",
    ".htm": "semi-structured",
    ".md": "semi-structured",
    ".yaml": "semi-structured",
    ".yml": "semi-structured",
    # Unstructured
    ".pdf": "unstructured",
    ".docx": "unstructured",
    ".doc": "unstructured",
    ".txt": "unstructured",
    ".rtf": "unstructured",
}
