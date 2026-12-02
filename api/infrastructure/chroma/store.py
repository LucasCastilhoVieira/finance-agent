import logging
from dataclasses import dataclass
from functools import lru_cache

import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SearchHit:
    content: str
    metadata: dict
    distance: float


@lru_cache
def _client() -> chromadb.ClientAPI:
    return chromadb.PersistentClient(path=str(get_settings().CHROMA_DIR))


@lru_cache
def _embedding_fn() -> SentenceTransformerEmbeddingFunction:
    return SentenceTransformerEmbeddingFunction(model_name=get_settings().EMBEDDING_MODEL)


class VectorStore:

    def __init__(self, name: str):
        self._name = name

    @property
    def _collection(self):
        return _client().get_or_create_collection(
            name=self._name,
            embedding_function=_embedding_fn(),
            metadata={"hnsw:space": "cosine"},
        )

    def replace_all(self, ids: list[str], documents: list[str], metadatas: list[dict]) -> None:
        collection = self._collection
        existing = collection.get(include=[])["ids"]
        if existing:
            collection.delete(ids=existing)
        if ids:
            collection.add(ids=ids, documents=documents, metadatas=metadatas)

    def search(self, query: str, top_k: int) -> list[SearchHit]:
        collection = self._collection
        if collection.count() == 0:
            return []
        result = collection.query(query_texts=[query], n_results=min(top_k, collection.count()))
        return [
            SearchHit(content=doc, metadata=meta or {}, distance=dist)
            for doc, meta, dist in zip(
                result["documents"][0], result["metadatas"][0], result["distances"][0]
            )
        ]
