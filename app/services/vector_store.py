import os
import logging
import shutil
from typing import List, Dict, Any, Optional
from pathlib import Path
from datetime import datetime

import chromadb
from chromadb.utils import embedding_functions
from langchain.schema import Document

from app.config import settings

logger = logging.getLogger(__name__)

# Persistent metadata store (in-memory + file backed)
_doc_registry: Dict[str, Dict] = {}


class VectorStoreService:
    def __init__(self):
        self.client = chromadb.PersistentClient(path=settings.chroma_db_path)
        self.embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=settings.embedding_model
        )
        self._load_registry()

    def _load_registry(self):
        global _doc_registry
        registry_path = Path(settings.chroma_db_path) / "registry.json"
        if registry_path.exists():
            import json
            try:
                with open(registry_path) as f:
                    _doc_registry = json.load(f)
            except Exception:
                _doc_registry = {}

    def _save_registry(self):
        import json
        registry_path = Path(settings.chroma_db_path) / "registry.json"
        with open(registry_path, "w") as f:
            json.dump(_doc_registry, f, indent=2)

    def _get_or_create_collection(self, collection_name: str):
        return self.client.get_or_create_collection(
            name=collection_name,
            embedding_function=self.embedding_fn,
            metadata={"hnsw:space": "cosine"},
        )

    def add_documents(
        self,
        chunks: List[Document],
        doc_id: str,
        filename: str,
        data_type: str,
        collection_name: str,
        file_size: int,
    ) -> int:
        collection = self._get_or_create_collection(collection_name)

        ids = [f"{doc_id}_chunk_{i}" for i in range(len(chunks))]
        texts = [chunk.page_content for chunk in chunks]
        metadatas = []
        for chunk in chunks:
            meta = {**chunk.metadata, "doc_id": doc_id, "filename": filename, "data_type": data_type}
            metadatas.append(meta)

        collection.add(ids=ids, documents=texts, metadatas=metadatas)

        _doc_registry[doc_id] = {
            "id": doc_id,
            "filename": filename,
            "data_type": data_type,
            "collection_name": collection_name,
            "chunk_count": len(chunks),
            "status": "ready",
            "uploaded_at": datetime.utcnow().isoformat(),
            "size_bytes": file_size,
            "file_type": Path(filename).suffix.lower().lstrip("."),
        }
        self._save_registry()
        logger.info(f"Added {len(chunks)} chunks for doc {doc_id} to collection '{collection_name}'")
        return len(chunks)

    def search(
        self,
        query: str,
        collection_name: Optional[str] = None,
        n_results: int = 5,
    ) -> List[Dict[str, Any]]:
        results = []

        if collection_name and collection_name != "all":
            collections = [collection_name]
        else:
            collections = [c.name for c in self.client.list_collections()]

        for col_name in collections:
            try:
                collection = self.client.get_collection(
                    name=col_name, embedding_function=self.embedding_fn
                )
                if collection.count() == 0:
                    continue
                res = collection.query(
                    query_texts=[query],
                    n_results=min(n_results, collection.count()),
                    include=["documents", "metadatas", "distances"],
                )
                for doc, meta, dist in zip(
                    res["documents"][0], res["metadatas"][0], res["distances"][0]
                ):
                    results.append({
                        "content": doc,
                        "metadata": meta,
                        "score": round(1 - dist, 4),  # cosine similarity
                        "source": meta.get("filename", col_name),
                        "collection": col_name,
                    })
            except Exception as e:
                logger.warning(f"Search error in collection '{col_name}': {e}")

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:n_results]

    def delete_document(self, doc_id: str) -> bool:
        if doc_id not in _doc_registry:
            return False
        reg = _doc_registry[doc_id]
        col_name = reg["collection_name"]
        try:
            collection = self.client.get_collection(
                name=col_name, embedding_function=self.embedding_fn
            )
            chunk_ids = [f"{doc_id}_chunk_{i}" for i in range(reg["chunk_count"])]
            collection.delete(ids=chunk_ids)
            if collection.count() == 0:
                self.client.delete_collection(col_name)
        except Exception as e:
            logger.error(f"Delete error: {e}")
        del _doc_registry[doc_id]
        self._save_registry()
        return True

    def list_documents(self) -> List[Dict]:
        return list(_doc_registry.values())

    def find_doc_id_by_filename(self, filename: str, collection_name: str) -> Optional[str]:
        for doc_id, info in _doc_registry.items():
            if info["filename"] == filename and info["collection_name"] == collection_name:
                return doc_id
        return None

    def delete_doc_by_filename(self, filename: str, collection_name: str) -> bool:
        doc_id = self.find_doc_id_by_filename(filename, collection_name)
        if doc_id:
            return self.delete_document(doc_id)
        return False

    def get_stats(self) -> Dict[str, Any]:
        collections_info = []
        total_chunks = 0
        for col in self.client.list_collections():
            try:
                c = self.client.get_collection(name=col.name, embedding_function=self.embedding_fn)
                count = c.count()
                total_chunks += count
                doc_count = len([d for d in _doc_registry.values() if d["collection_name"] == col.name])
                collections_info.append({
                    "name": col.name,
                    "chunks": count,
                    "documents": doc_count,
                })
            except Exception:
                pass

        db_path = Path(settings.chroma_db_path)
        size_mb = sum(f.stat().st_size for f in db_path.rglob("*") if f.is_file()) / (1024 * 1024)

        return {
            "total_documents": len(_doc_registry),
            "total_chunks": total_chunks,
            "collections": collections_info,
            "storage_size_mb": round(size_mb, 2),
        }

    def collection_exists(self, name: str) -> bool:
        try:
            self.client.get_collection(name)
            return True
        except Exception:
            return False


vector_store = VectorStoreService()
