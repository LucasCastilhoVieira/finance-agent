import asyncio
import hashlib
import json
import logging
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import Settings
from infrastructure.chroma.store import SearchHit, VectorStore
from infrastructure.mcp.client import MCPClient

logger = logging.getLogger(__name__)

SOURCES = ("knowledge", "spreadsheet", "all")
_SUPPORTED_SUFFIXES = {".md", ".txt"}
EXPORT_TOOL = "export_records"


class RagService:
    def __init__(self, settings: Settings, mcp: MCPClient):
        self._settings = settings
        self._mcp = mcp
        self._knowledge = VectorStore("knowledge")
        self._spreadsheet = VectorStore("spreadsheet")
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE, chunk_overlap=settings.CHUNK_OVERLAP
        )
        self._index_lock = asyncio.Lock()


    async def reindex_all(self) -> dict[str, int]:
        async with self._index_lock:
            counts = {"knowledge": 0, "spreadsheet": 0}
            try:
                counts["knowledge"] = await asyncio.to_thread(self._index_knowledge)
            except Exception:
                logger.exception("Knowledge indexing failed")
            try:
                counts["spreadsheet"] = await self._index_spreadsheet()
            except Exception:
                logger.exception("Spreadsheet indexing failed")
            logger.info("RAG index rebuilt: %s", counts)
            return counts

    def _index_knowledge(self) -> int:
        ids, documents, metadatas = [], [], []
        directory: Path = self._settings.KNOWLEDGE_DIR
        files = sorted(
            p for p in directory.glob("**/*") if p.is_file() and p.suffix.lower() in _SUPPORTED_SUFFIXES
        ) if directory.exists() else []
        for path in files:
            text = path.read_text(encoding="utf-8")
            source = str(path.relative_to(directory))
            for position, chunk in enumerate(self._splitter.split_text(text)):
                ids.append(hashlib.sha1(f"{source}:{position}".encode()).hexdigest())
                documents.append(chunk)
                metadatas.append({"source": source, "chunk": position})
        self._knowledge.replace_all(ids, documents, metadatas)
        return len(ids)

    async def _index_spreadsheet(self) -> int:
        async with self._mcp.session() as session:
            payload = await session.call_tool(EXPORT_TOOL, {})
        records = json.loads(payload)["records"]
        ids = [r["id"] for r in records]
        documents = [r["text"] for r in records]
        metadatas = [{"month": r["month"], "section": r["section"]} for r in records]
        await asyncio.to_thread(self._spreadsheet.replace_all, ids, documents, metadatas)
        return len(ids)


    async def search(self, query: str, source: str = "all") -> str:
        if source not in SOURCES:
            source = "all"
        top_k = self._settings.TOP_K
        hits: list[tuple[str, SearchHit]] = []
        if source in ("knowledge", "all"):
            hits += [("knowledge", h) for h in await asyncio.to_thread(self._knowledge.search, query, top_k)]
        if source in ("spreadsheet", "all"):
            hits += [("spreadsheet", h) for h in await asyncio.to_thread(self._spreadsheet.search, query, top_k)]
        hits.sort(key=lambda item: item[1].distance)
        if not hits:
            return "No relevant results found."
        return "\n".join(f"[{origin}] {hit.content}" for origin, hit in hits[:top_k])
