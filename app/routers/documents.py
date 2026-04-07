import os
import uuid
import logging
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, BackgroundTasks
import aiofiles

from app.config import settings, SUPPORTED_EXTENSIONS
from app.services.document_processor import DocumentProcessor
from app.services.vector_store import vector_store
from app.models.schemas import (
    DocumentUploadResponse, DocumentListResponse, StatsResponse, DocumentInfo, DocumentStatus,
    FolderProcessRequest, FolderProcessResponse
)

router = APIRouter(prefix="/api/documents", tags=["documents"])
logger = logging.getLogger(__name__)
processor = DocumentProcessor()


def _sanitize_collection_name(name: str) -> str:
    import re
    name = re.sub(r"[^a-zA-Z0-9_-]", "_", name)
    name = name[:63]
    if len(name) < 3:
        name = name + "_col"
    return name.lower()


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    collection_name: Optional[str] = Form(None),
):
    ext = Path(file.filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Supported: {', '.join(SUPPORTED_EXTENSIONS.keys())}"
        )

    doc_id = str(uuid.uuid4())
    save_path = Path(settings.upload_dir) / f"{doc_id}{ext}"

    # Save file
    async with aiofiles.open(save_path, "wb") as f:
        content = await file.read()
        await f.write(content)

    file_size = save_path.stat().st_size

    # Determine collection name
    col_name = collection_name or _sanitize_collection_name(Path(file.filename).stem)

    # De-duplicate: delete existing document with same filename in this collection
    vector_store.delete_doc_by_filename(file.filename, col_name)

    # Process document
    try:
        chunks, data_type = processor.process(str(save_path))
        chunk_count = vector_store.add_documents(
            chunks=chunks,
            doc_id=doc_id,
            filename=file.filename,
            data_type=data_type,
            collection_name=col_name,
            file_size=file_size,
        )
    except Exception as e:
        save_path.unlink(missing_ok=True)
        logger.error(f"Processing error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to process document: {str(e)}")

    return DocumentUploadResponse(
        success=True,
        document_id=doc_id,
        filename=file.filename,
        chunk_count=chunk_count,
        data_type=data_type,
        message=f"Successfully processed into {chunk_count} chunks in collection '{col_name}'",
    )


@router.post("/process-folder", response_model=FolderProcessResponse)
async def process_folder(request: FolderProcessRequest):
    folder_path = Path(request.folder_path)
    if not folder_path.exists() or not folder_path.is_dir():
        raise HTTPException(
            status_code=400,
            detail=f"Path '{request.folder_path}' is not a valid directory."
        )

    # Determine base collection name
    base_col_name = request.collection_name or _sanitize_collection_name(folder_path.name)

    pattern = "**/*" if request.recursive else "*"
    all_files = [
        f for f in folder_path.glob(pattern)
        if f.is_file() and processor.is_supported(str(f))
    ]

    if not all_files:
        return FolderProcessResponse(
            success=False,
            processed_count=0,
            failed_count=0,
            message=f"No supported files found in {request.folder_path}",
            details=[]
        )

    processed_count = 0
    failed_count = 0
    details = []

    for file_path in all_files:
        try:
            doc_id = str(uuid.uuid4())
            file_size = file_path.stat().st_size

            # Use original filename relative to base folder
            filename = str(file_path.relative_to(folder_path.parent))

            # De-duplicate existing doc with same filename in this collection
            vector_store.delete_doc_by_filename(filename, base_col_name)

            chunks, data_type = processor.process(str(file_path))

            chunk_count = vector_store.add_documents(
                chunks=chunks,
                doc_id=doc_id,
                filename=filename,
                data_type=data_type,
                collection_name=base_col_name,
                file_size=file_size,
            )
            processed_count += 1
            details.append({"file": filename, "status": "success", "chunks": chunk_count})
        except Exception as e:
            failed_count += 1
            details.append({"file": str(file_path), "status": "error", "error": str(e)})
            logger.error(f"Error processing {file_path}: {e}")

    return FolderProcessResponse(
        success=processed_count > 0,
        processed_count=processed_count,
        failed_count=failed_count,
        message=f"Processed {processed_count} files into '{base_col_name}'. {failed_count} failures.",
        details=details
    )


@router.get("/list", response_model=DocumentListResponse)
async def list_documents():
    docs_raw = vector_store.list_documents()
    docs = []
    for d in docs_raw:
        docs.append(DocumentInfo(
            id=d["id"],
            filename=d["filename"],
            file_type=d.get("file_type", ""),
            data_type=d["data_type"],
            chunk_count=d["chunk_count"],
            status=DocumentStatus(d.get("status", "ready")),
            uploaded_at=d["uploaded_at"],
            size_bytes=d.get("size_bytes", 0),
            collection_name=d["collection_name"],
        ))
    return DocumentListResponse(documents=docs, total=len(docs))


@router.delete("/{doc_id}")
async def delete_document(doc_id: str):
    success = vector_store.delete_document(doc_id)
    if not success:
        raise HTTPException(status_code=404, detail="Document not found")
    # Remove uploaded file
    upload_dir = Path(settings.upload_dir)
    for f in upload_dir.glob(f"{doc_id}.*"):
        f.unlink(missing_ok=True)
    return {"success": True, "message": "Document deleted successfully"}


@router.get("/stats", response_model=StatsResponse)
async def get_stats():
    stats = vector_store.get_stats()
    return StatsResponse(**stats)


@router.get("/supported-types")
async def get_supported_types():
    by_category = {}
    for ext, cat in SUPPORTED_EXTENSIONS.items():
        by_category.setdefault(cat, []).append(ext)
    return {"supported_types": by_category}
