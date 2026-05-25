"""
FactQueryMiddleware — 事实查询中间件
防止 LLM 编造进度/配置。用户提问时自动拦截，查询 SQLite/Redis 注入真实数据。
"""

from __future__ import annotations

import json
import logging
import re
from typing import Optional

from . import BaseMiddleware

logger = logging.getLogger(__name__)


class FactQueryMiddleware(BaseMiddleware):
    """
    事实查询中间件

    当用户提问涉及任务进度、Agent 状态、配置信息、交付文件时，
    自动从 SQLite/Redis 查询真实数据，注入 SystemMessage。

    约束: LLM 必须基于注入的事实数据回答，不得编造。
    """
    name = "fact_query"
    order = 8  # Memory 之后 (替换 ViewImage 位置，在 Todo/Title 之间也行)

    INTENT_MAP = {
        "task_status": ["进度", "到哪了", "状态", "完成没", "做完", "执行情况", "进展"],
        "agent_status": ["观澜", "执戈", "在线", "离线", "状态", "活着", "在不在"],
        "config": ["配置", "模型", "工具", "参数", "设置", "环境"],
        "deliverables": ["文件", "报告", "链接", "产出", "结果", "下载"],
    }

    def __init__(self, task_pool=None, redis_client=None):
        self.task_pool = task_pool
        self.redis_client = redis_client

    async def process(self, ctx: dict) -> dict:
        """
        检测意图 → 查询事实 → 注入 SystemMessage
        """
        user_input = ctx.get("user_input", "")
        intent = self._detect_intent(user_input)

        if not intent:
            return ctx

        facts = await self._query_facts(intent, user_input)

        if facts:
            # 注入事实数据到上下文
            ctx.setdefault("metadata", {})
            ctx["metadata"]["fact_query"] = {
                "intent": intent,
                "data": facts,
            }

            # 构建 SystemMessage 注入
            fact_message = self._build_system_message(facts, intent)
            ctx.setdefault("thread_data", {})
            ctx["thread_data"].setdefault("system_injections", [])
            ctx["thread_data"]["system_injections"].append(fact_message)

            logger.info(f"FactQuery injected: intent={intent}, facts_count={len(facts)}")

        return ctx

    def _detect_intent(self, text: str) -> Optional[str]:
        """意图检测 — 关键词匹配"""
        scores = {}
        for intent, keywords in self.INTENT_MAP.items():
            score = sum(1 for kw in keywords if kw in text)
            if score > 0:
                scores[intent] = score

        if not scores:
            return None

        return max(scores, key=scores.get)

    async def _query_facts(self, intent: str, user_input: str) -> list[dict]:
        """根据意图查询真实数据"""
        facts = []

        if intent == "task_status":
            facts = await self._query_task_status(user_input)
        elif intent == "agent_status":
            facts = await self._query_agent_status()
        elif intent == "config":
            facts = await self._query_config()
        elif intent == "deliverables":
            facts = await self._query_deliverables(user_input)

        return facts

    async def _query_task_status(self, user_input: str) -> list[dict]:
        """查询任务状态"""
        facts = []

        if self.task_pool:
            # 查询所有运行中的任务
            running = self.task_pool.list_tasks(status="pending")
            running += self.task_pool.list_tasks(status="running")

            for task in running:
                facts.append({
                    "task_id": task.id,
                    "name": task.name,
                    "status": task.status,
                    "task_type": task.task_type,
                    "dispatch_to": task.dispatch_to,
                    "created_at": task.created_at,
                })

            # 查询最近完成的任务
            completed = self.task_pool.list_tasks(status="completed", limit=5)
            for task in completed:
                facts.append({
                    "task_id": task.id,
                    "name": task.name,
                    "status": task.status,
                    "result_summary": task.result_summary,
                    "completed_at": task.completed_at,
                })

        return facts

    async def _query_agent_status(self) -> list[dict]:
        """查询 Agent 状态"""
        facts = []

        if self.redis_client:
            # 查询心跳
            agents = ["vanguard-s", "ironclad", "origin-x"]
            for agent in agents:
                hb_key = f"heartbeat:{agent}"
                hb = await self.redis_client.get(hb_key)
                facts.append({
                    "agent": agent,
                    "heartbeat": hb,
                    "status": "online" if hb else "offline",
                })

            # 查询活跃任务
            active_key = "agents:active_tasks"
            active = await self.redis_client.get(active_key)
            if active:
                facts.append({
                    "active_tasks": json.loads(active) if isinstance(active, str) else active,
                })

        return facts

    async def _query_config(self) -> list[dict]:
        """查询配置信息"""
        facts = []

        if self.redis_client:
            # 查询硬件配置
            hw_key = "system:hardware"
            hw = await self.redis_client.get(hw_key)
            if hw:
                facts.append({"hardware": json.loads(hw)})

            # 查询监控配置
            monitor_key = "system:monitor_config"
            monitor = await self.redis_client.get(monitor_key)
            if monitor:
                facts.append({"monitor_config": json.loads(monitor)})

        return facts

    async def _query_deliverables(self, user_input: str) -> list[dict]:
        """查询交付物"""
        facts = []

        if self.task_pool:
            # 查询最近完成任务的交付物
            completed = self.task_pool.list_tasks(status="completed", limit=3)
            for task in completed:
                if task.deliverables:
                    try:
                        deliverables = json.loads(task.deliverables)
                        facts.append({
                            "task_id": task.id,
                            "task_name": task.name,
                            "deliverables": deliverables,
                        })
                    except json.JSONDecodeError:
                        pass

        return facts

    def _build_system_message(self, facts: list[dict], intent: str) -> str:
        """构建 SystemMessage 注入"""
        lines = [f"【事实数据 — {intent} — 必须基于以下真实数据回答，不得编造】"]

        for fact in facts:
            lines.append(json.dumps(fact, ensure_ascii=False, indent=2))

        return "\n".join(lines)