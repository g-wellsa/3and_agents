"""
TaskRouter — 任务类型识别与路由 (D17)
三级优先级：精确短语 > 正则 > 关键词，最长匹配优先
"""

from __future__ import annotations

import re
import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class RouteResult:
    """路由结果"""
    matched_type: str = ""
    route_type: str = ""  # direct | chain | parallel
    confidence: float = 0.0
    dispatch_to: Optional[str] = None
    chain_steps: list[dict] = field(default_factory=list)
    score: float = 0.0


class TaskTypeConfig:
    """任务类型定义 (从 config.yaml 解析)"""

    def __init__(
        self,
        name: str,
        keywords: list[str] = None,
        regexes: list[str] = None,
        phrases: list[str] = None,
        agent: str = "",
        route_type: str = "direct",
        chain_steps: list[dict] = None,
    ):
        self.name = name
        self.keywords = keywords or []
        self.regexes = [re.compile(r) for r in (regexes or [])]
        self.phrases = phrases or []
        self.agent = agent
        self.route_type = route_type
        self.chain_steps = chain_steps or []


class TaskRouter:
    """
    任务路由识别器 (D17)
    匹配算法三级优先级：精确短语 > 正则 > 关键词
    最长匹配优先，多个类型匹配取分数最高者
    """

    def __init__(self):
        self._task_types: dict[str, TaskTypeConfig] = {}

    def register(self, config: TaskTypeConfig):
        """注册任务类型"""
        self._task_types[config.name] = config

    def route(self, request: str, demand: str = "") -> RouteResult:
        """
        路由匹配
        返回: RouteResult
        """
        text = f"{request} {demand}".lower()
        candidates: list[tuple[float, RouteResult]] = []

        for name, cfg in self._task_types.items():
            score = self._score(text, name, cfg)
            if score > 0:
                result = RouteResult(
                    matched_type=name,
                    route_type=cfg.route_type,
                    confidence=min(score / 10.0, 1.0),
                    dispatch_to=cfg.agent,
                    chain_steps=cfg.chain_steps,
                    score=score,
                )
                candidates.append((score, result))

        if not candidates:
            # Fallback: 天书 LLM 自主决策
            return RouteResult(
                matched_type="simple_qa",
                route_type="direct",
                confidence=0.3,
                score=0.0,
            )

        # 取分数最高者
        candidates.sort(key=lambda x: x[0], reverse=True)
        best = candidates[0][1]
        return best

    def _score(self, text: str, type_name: str, cfg: TaskTypeConfig) -> float:
        """
        三级评分:
        - 精确短语匹配 (最高优先级): 10分/个 + 长度加成
        - 正则匹配: 5分/个
        - 关键词匹配: 1分/个
        """
        score = 0.0

        # 1. 精确短语匹配 (最高优先级 + 长度加成)
        for phrase in cfg.phrases:
            if phrase.lower() in text:
                score += 10.0 + len(phrase)  # 长短语加分更多

        # 2. 正则匹配
        for regex in cfg.regexes:
            if regex.search(text):
                score += 5.0

        # 3. 关键词匹配 (区分任务边界)
        for kw in cfg.keywords:
            # 区分边界: "裁剪图片" ≠ "分析图片数据"
            pattern = r'\b' + re.escape(kw.lower()) + r'\b'
            if re.search(pattern, text):
                score += 1.0
            elif kw.lower() in text:
                score += 0.5  # 模糊匹配降权

        return score
