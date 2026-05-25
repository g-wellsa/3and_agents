"""
RAG Engine Stub — v1 空实现
v2 实现时不需要改调用方代码 (抽象类契约)
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional
import logging

logger = logging.getLogger(__name__)


@dataclass
class RAGQuery:
    """RAG 查询请求"""
    query: str
    collection: str = "default"
    top_k: int = 3
    filter_tags: Optional[list[str]] = None


@dataclass
class RAGChunk:
    """检索到的文档片段"""
    content: str
    source: str
    metadata: dict
    score: float


@dataclass
class RAGResult:
    """RAG 查询结果"""
    query: str
    chunks: list[RAGChunk]
    answer: Optional[str] = None
    used_chunks: int = 0


class RAGEngine(ABC):
    """RAG 引擎抽象接口 — v2 实现"""

    @abstractmethod
    async def query(self, q: RAGQuery) -> RAGResult:
        ...

    @abstractmethod
    async def ingest(self, collection: str, documents: list[dict]) -> int:
        ...

    @abstractmethod
    async def delete(self, collection: str, doc_ids: list[str]) -> int:
        ...

    @abstractmethod
    async def list_collections(self) -> list[str]:
        ...


class RAGEngineStub(RAGEngine):
    """v1 空实现 — 确保调用链不报错"""

    async def query(self, q: RAGQuery) -> RAGResult:
        logger.debug(f"RAG stub query: {q.query} (v2 not implemented)")
        return RAGResult(query=q.query, chunks=[])

    async def ingest(self, collection: str, documents: list[dict]) -> int:
        logger.debug(f"RAG stub ingest: {len(documents)} docs to {collection}")
        return 0

    async def delete(self, collection: str, doc_ids: list[str]) -> int:
        logger.debug(f"RAG stub delete: {len(doc_ids)} docs from {collection}")
        return 0

    async def list_collections(self) -> list[str]:
        return []
