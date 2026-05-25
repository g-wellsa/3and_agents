"""Tests for RAG Engine Stub"""

import pytest
import asyncio
from swarm.utils.rag_stub import RAGEngineStub, RAGQuery


class TestRAGEngineStub:
    """RAG 空实现测试"""

    def setup_method(self):
        self.rag = RAGEngineStub()

    @pytest.mark.asyncio
    async def test_query_returns_empty(self):
        """查询返回空结果"""
        result = await self.rag.query(RAGQuery(query="test"))
        assert result.query == "test"
        assert result.chunks == []
        assert result.answer is None

    @pytest.mark.asyncio
    async def test_ingest_returns_zero(self):
        """入库返回 0"""
        count = await self.rag.ingest("default", [{"content": "test"}])
        assert count == 0

    @pytest.mark.asyncio
    async def test_delete_returns_zero(self):
        """删除返回 0"""
        count = await self.rag.delete("default", ["doc-1"])
        assert count == 0

    @pytest.mark.asyncio
    async def test_list_collections_returns_empty(self):
        """列出空集合"""
        collections = await self.rag.list_collections()
        assert collections == []
