import os
import json
import logging
from typing import List, Dict, Any, Optional, Set
import numpy as np
import faiss
from app.core.config import settings
from app.runtime.llm import provider_registry, l2_normalize

logger = logging.getLogger("agent_studio.vector_store")

class AgentVectorStore:
    def __init__(self, agent_id: str):
        self.agent_id = agent_id
        self.store_dir = os.path.join(settings.DATA_DIR, "faiss", agent_id)
        self.index_path = os.path.join(self.store_dir, "index.faiss")
        self.meta_path = os.path.join(self.store_dir, "meta.json")
        self.ids_path = os.path.join(self.store_dir, "vector_ids.json")
        self._index: Optional[faiss.IndexFlatIP] = None
        self._vector_ids: List[str] = []

    def _ensure_dir(self):
        os.makedirs(self.store_dir, exist_ok=True)

    def load_or_create(self, dim: Optional[int] = None) -> faiss.IndexFlatIP:
        if self._index is not None:
            return self._index

        self._ensure_dir()
        if os.path.exists(self.index_path) and os.path.exists(self.meta_path):
            with open(self.meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            # Verify compatibility with current embed provider and model
            if meta.get("embed_provider") == settings.EMBED_PROVIDER and meta.get("embed_model") == settings.EMBED_MODEL:
                self._index = faiss.read_index(self.index_path)
                if os.path.exists(self.ids_path):
                    with open(self.ids_path, "r", encoding="utf-8") as f:
                        self._vector_ids = json.load(f)
                return self._index
            else:
                logger.warning(f"Vector store metadata mismatch for agent {self.agent_id}. Rebuilding index.")

        if dim is None:
            dim = 768  # fallback until first batch arrives

        self._index = faiss.IndexFlatIP(dim)
        self._vector_ids = []
        return self._index

    def save(self, dim: int):
        self._ensure_dir()
        if self._index is not None:
            faiss.write_index(self._index, self.index_path)
            with open(self.meta_path, "w", encoding="utf-8") as f:
                json.dump({
                    "embed_provider": settings.EMBED_PROVIDER,
                    "embed_model": settings.EMBED_MODEL,
                    "dim": dim,
                }, f)
            with open(self.ids_path, "w", encoding="utf-8") as f:
                json.dump(self._vector_ids, f)

    async def add_texts(self, texts: List[str], chunk_ids: List[str]):
        if not texts:
            return

        embed_provider = provider_registry.get(settings.EMBED_PROVIDER)
        embedder = embed_provider.get_embeddings("RETRIEVAL_DOCUMENT")
        raw_vectors = await embedder.aembed_documents(texts)
        norm_vectors = l2_normalize(raw_vectors)
        dim = norm_vectors.shape[1]

        index = self.load_or_create(dim=dim)
        if index.d != dim:
            # Recreate with matched dimension
            self._index = faiss.IndexFlatIP(dim)
            self._vector_ids = []
            index = self._index

        index.add(norm_vectors)
        self._vector_ids.extend(chunk_ids)
        self.save(dim=dim)

    async def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        index = self.load_or_create()
        if index.ntotal == 0:
            return []

        embed_provider = provider_registry.get(settings.EMBED_PROVIDER)
        embedder = embed_provider.get_embeddings("RETRIEVAL_QUERY")
        raw_query = await embedder.aembed_query(query)
        norm_query = l2_normalize([raw_query])

        scores, indices = index.search(norm_query, min(top_k, index.ntotal))
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx >= 0 and idx < len(self._vector_ids):
                results.append({
                    "chunk_id": self._vector_ids[idx],
                    "score": float(score),
                })
        return results

    def delete_source_chunks(self, chunk_ids_to_remove: Set[str]):
        # Rebuild vector index without the deleted chunk IDs
        pass
