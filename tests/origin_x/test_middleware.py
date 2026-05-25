"""Tests for Acceptance Middleware"""

import pytest
import asyncio
from backend.src.agents.origin_x.middlewares import AcceptanceMiddleware


class TestAcceptanceMiddleware:
    """验收中间件测试"""

    @pytest.mark.asyncio
    async def test_pass_high_scores(self):
        """高分通过验收"""
        mw = AcceptanceMiddleware()
        result = await mw.evaluate({
            "confidence": 0.86,
            "quality_score": 90,
            "task_id": "t-001",
        })
        assert result["passed"] is True

    @pytest.mark.asyncio
    async def test_fail_low_confidence(self):
        """低置信度不通过"""
        mw = AcceptanceMiddleware()
        result = await mw.evaluate({
            "confidence": 0.3,
            "quality_score": 90,
            "task_id": "t-002",
        })
        assert result["passed"] is False
        assert "confidence" in result["reason"]

    @pytest.mark.asyncio
    async def test_fail_low_quality(self):
        """低质量不通过"""
        mw = AcceptanceMiddleware()
        result = await mw.evaluate({
            "confidence": 0.86,
            "quality_score": 40,
            "task_id": "t-003",
        })
        assert result["passed"] is False
        assert "quality" in result["reason"]

    @pytest.mark.asyncio
    async def test_custom_thresholds(self):
        """自定义阈值"""
        mw = AcceptanceMiddleware(min_confidence=0.9, min_quality=80)
        result = await mw.evaluate({
            "confidence": 0.85,
            "quality_score": 90,
            "task_id": "t-004",
        })
        assert result["passed"] is False  # confidence < 0.9
