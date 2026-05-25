"""
Summary Engine — 三级摘要架构 (D-Summary)
1. 上下文摘要 (Context): 对话 Token > 80% 时滑动窗口压缩
2. 结果摘要 (Result): Guardian 完成任务后 LLM 生成结构化摘要 JSON
3. 记忆摘要 (Memory): 异步 ConsolidateMemory 提取新事实
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class ResultSummary:
    """结果摘要 — 链式传递只传此 JSON"""
    summary_type: str = ""
    content_summary: str = ""
    key_facts: list[str] = None
    data_links: dict = None
    source_count: int = 0
    source_credibility: float = 0.0

    def __post_init__(self):
        if self.key_facts is None:
            self.key_facts = []
        if self.data_links is None:
            self.data_links = {}

    def to_chain_context(self) -> dict:
        """转为链式上下文 (Phase 9 Lazy Loading)"""
        return {
            "summary": self.content_summary,
            "key_facts": self.key_facts,
            "data_sources": self.data_links,
        }


class SummaryEngine:
    """
    摘要引擎

    v1: 基于模板生成摘要
    v2: 使用 LLM 生成智能摘要
    """

    def __init__(self, llm_client=None):
        self.llm_client = llm_client

    async def generate_result_summary(
        self,
        task_type: str,
        raw_result: str,
        sources: Optional[list[dict]] = None,
    ) -> ResultSummary:
        """
        结果摘要生成
        Guardian 完成任务后调用
        """
        summary = ResultSummary(
            summary_type=task_type,
            content_summary=raw_result[:500] if raw_result else "",
            source_count=len(sources) if sources else 0,
        )

        if sources:
            summary.source_credibility = self._calc_credibility(sources)

        # 提取关键事实 (v1: 简单截取, v2: LLM 提取)
        if raw_result:
            lines = raw_result.split("\n")
            summary.key_facts = [l.strip() for l in lines if l.strip().startswith("-") or l.strip().startswith("*")][:5]

        return summary

    async def compress_context(self, conversation: list[dict], token_limit: int = 4000) -> str:
        """
        上下文摘要压缩 (滑动窗口)
        Token > 80% 时触发，保留最近 3 轮，历史折叠
        """
        # v1: 简单保留最后几轮
        keep_turns = 3
        recent = conversation[-keep_turns * 2:] if len(conversation) > keep_turns * 2 else conversation
        return "\n".join(str(m) for m in recent)

    def _calc_credibility(self, sources: list[dict]) -> float:
        """计算来源可信度加权平均"""
        weights = {
            "official": 0.80,
            "authoritative": 0.70,
            "industry": 0.60,
            "social": 0.40,
            "anonymous": 0.20,
        }
        if not sources:
            return 0.0

        total = 0
        count = 0
        for s in sources:
            channel = s.get("channel_type", "anonymous")
            total += weights.get(channel, 0.20)
            count += 1
        return total / count if count > 0 else 0.0
