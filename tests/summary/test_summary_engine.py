"""Tests for Summary Engine"""

import pytest
import asyncio
from swarm.summary.engine import SummaryEngine, ResultSummary


class TestSummaryEngine:
    """摘要引擎测试"""

    def setup_method(self):
        self.engine = SummaryEngine()

    @pytest.mark.asyncio
    async def test_generate_result_summary(self):
        """测试结果摘要"""
        raw_result = """
        ## 核心结论
        2024年AI趋势呈现以下特点:
        - 多模态大模型成本下降90%
        - Agent自主化程度显著提升
        - AI芯片市场突破500亿美元
        """
        sources = [
            {"channel_type": "official", "url": "openai.com"},
            {"channel_type": "authoritative", "url": "gartner.com"},
        ]

        summary = await self.engine.generate_result_summary("intelligence", raw_result, sources)

        assert summary.summary_type == "intelligence"
        assert summary.source_count == 2
        assert summary.source_credibility > 0
        assert len(summary.key_facts) > 0

    @pytest.mark.asyncio
    async def test_compress_context(self):
        """测试上下文压缩"""
        conversation = [{"role": "user", "content": f"message {i}"} for i in range(20)]
        compressed = await self.engine.compress_context(conversation)
        # 保留最后3轮
        assert "message 18" in compressed or "message 19" in compressed

    def test_calc_credibility(self):
        """测试来源可信度计算"""
        sources = [
            {"channel_type": "official"},
            {"channel_type": "authoritative"},
            {"channel_type": "social"},
        ]
        cred = self.engine._calc_credibility(sources)
        assert 0.2 <= cred <= 0.8  # (0.8 + 0.7 + 0.4) / 3 ≈ 0.63

    def test_result_summary_chain_context(self):
        """测试转为链式上下文"""
        summary = ResultSummary(
            content_summary="AI趋势报告",
            key_facts=["事实1", "事实2"],
            data_links={"report": "url1"},
        )
        ctx = summary.to_chain_context()
        assert ctx["summary"] == "AI趋势报告"
        assert ctx["key_facts"] == ["事实1", "事实2"]
