"""
中间件完整实现 — 13 层 (D02)

执行顺序:
ThreadData → Uploads → Sandbox → DanglingToolCall → Summarization → Todo →
Title → Memory(全局检索) → FactQuery → ViewImage → DeferredToolFilter →
SubagentLimit → Acceptance(验收) → Clarification(最后)
"""

from __future__ import annotations

import logging
import re
import time
import json
from dataclasses import dataclass, field
from typing import Any, Optional
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# 中间件基类
# ─────────────────────────────────────────────────────────────

class BaseMiddleware(ABC):
    """中间件基类 — 所有中间件必须实现 process 方法"""
    name = "base"
    order = 0

    async def process(self, state: dict) -> dict:
        """处理状态 (子类实现)"""
        return state


# ─────────────────────────────────────────────────────────────
# 中间件链
# ─────────────────────────────────────────────────────────────

class MiddlewareChain:
    """中间件链 — 按 order 排序执行"""

    def __init__(self):
        self._middlewares: list[BaseMiddleware] = []
        self._built = False

    def register(self, middleware: BaseMiddleware):
        """注册中间件"""
        self._middlewares.append(middleware)
        self._built = False

    def build(self):
        """按 order 排序"""
        self._middlewares.sort(key=lambda m: m.order)
        self._built = True
        logger.info(f"MiddlewareChain built: {[m.name for m in self._middlewares]}")

    async def execute(self, state: dict) -> dict:
        """执行中间件链，任一返回 None 则中断"""
        if not self._built:
            self.build()

        for mw in self._middlewares:
            try:
                result = await mw.process(state)
                if result is None:
                    logger.info(f"MiddlewareChain interrupted by {mw.name}")
                    return state
                state = result
            except Exception as e:
                logger.error(f"Middleware {mw.name} error: {e}")
                state.setdefault("_errors", []).append(f"{mw.name}: {e}")
                if mw.name in ("sandbox", "acceptance"):
                    return state

        return state


# ─────────────────────────────────────────────────────────────
# 13 层中间件
# ─────────────────────────────────────────────────────────────

class ThreadDataMiddleware(BaseMiddleware):
    """加载线程上下文数据"""
    name = "thread_data"
    order = 1

    def __init__(self, task_pool=None, redis_client=None):
        self.task_pool = task_pool
        self.redis = redis_client

    async def process(self, state: dict) -> dict:
        try:
            if self.redis:
                thread_key = f"thread:{state.get('user_id', '')}"
                data = await self.redis.get(thread_key)
                if data:
                    state["thread_data"] = json.loads(data) if isinstance(data, str) else data

            if self.task_pool:
                recent = self.task_pool.list_tasks(limit=5)
                state["thread_data"] = state.get("thread_data", {})
                state["thread_data"]["recent_tasks"] = [
                    {"id": t.id, "name": t.name, "status": t.status, "type": t.task_type}
                    for t in recent
                ]
        except Exception as e:
            state.setdefault("_errors", []).append(f"ThreadData: {e}")
        return state


class UploadsMiddleware(BaseMiddleware):
    """处理用户上传文件"""
    name = "uploads"
    order = 2

    async def process(self, state: dict) -> dict:
        uploads = state.get("thread_data", {}).get("pending_uploads", [])
        state["uploads"] = [
            {
                "name": u.get("filename", "unknown"),
                "type": u.get("filename", "").rsplit(".", 1)[-1].lower() if "." in u.get("filename", "") else "unknown",
                "size": u.get("size", 0),
                "path": u.get("path", ""),
            }
            for u in uploads
        ]
        return state


class SandboxMiddleware(BaseMiddleware):
    """沙箱环境配置"""
    name = "sandbox"
    order = 3

    def __init__(self, work_dir: str = "workspace"):
        self.work_dir = work_dir

    async def process(self, state: dict) -> dict:
        import os
        os.makedirs(self.work_dir, exist_ok=True)
        state["sandbox"] = {
            "work_dir": os.path.abspath(self.work_dir),
            "python_version": f"{__import__('sys').version_info.major}.{__import__('sys').version_info.minor}",
        }
        return state


class DanglingToolCallMiddleware(BaseMiddleware):
    """清理悬挂工具调用"""
    name = "dangling_tool_call"
    order = 4

    TIMEOUT = 300

    async def process(self, state: dict) -> dict:
        pending = state.get("thread_data", {}).get("pending_tool_calls", [])
        now = time.time()
        resolved, still = [], []
        for call in pending:
            if now - call.get("timestamp", now) > self.TIMEOUT:
                call["status"] = "timeout"
                resolved.append(call)
            elif call.get("result") is not None:
                call["status"] = "completed"
                resolved.append(call)
            else:
                still.append(call)

        state["thread_data"].setdefault("pending_tool_calls", [])[:] = still
        state["tool_calls"] = resolved
        return state


class SummarizationMiddleware(BaseMiddleware):
    """上下文摘要压缩 (Token > 80% 触发)"""
    name = "summarization"
    order = 5

    TOKEN_LIMIT = 32000
    WARNING_RATIO = 0.8
    KEEP_TURNS = 3

    def __init__(self, llm_client=None):
        self.llm = llm_client

    async def process(self, state: dict) -> dict:
        history = state.get("thread_data", {}).get("conversation_history", [])
        if not history:
            return state

        estimated = sum(len(str(m.get("content", ""))) // 4 for m in history)
        ratio = estimated / self.TOKEN_LIMIT
        state["token_estimate"] = estimated
        state["token_ratio"] = round(ratio, 2)

        if ratio >= self.WARNING_RATIO:
            recent = history[-self.KEEP_TURNS * 2:]
            folded = history[:-self.KEEP_TURNS * 2]
            state["thread_data"]["recent_conversation"] = recent
            state["thread_data"]["conversation_summary"] = " | ".join(
                str(m.get("content", ""))[:100] for m in folded[-6:]
            )
            state["thread_data"]["summarized"] = True
        return state


class TodoMiddleware(BaseMiddleware):
    """TODO 列表管理"""
    name = "todo"
    order = 6

    async def process(self, state: dict) -> dict:
        existing = state.get("thread_data", {}).get("todo_list", [])
        user_input = state.get("user_input", "")
        for line in user_input.split("\n"):
            line = line.strip()
            if re.match(r'^[-*]\s*(?:TODO|todo|待办|任务)', line):
                text = re.sub(r'^[-*]\s*(?:TODO|todo|待办|任务)[:\s]*', '', line)
                if not any(t.get("text") == text for t in existing):
                    existing.append({"text": text, "status": "pending", "created_at": time.time()})
        state["thread_data"]["todo_list"] = existing
        return state


class TitleMiddleware(BaseMiddleware):
    """自动生成对话标题"""
    name = "title"
    order = 7

    async def process(self, state: dict) -> dict:
        if state.get("thread_data", {}).get("title"):
            state["title"] = state["thread_data"]["title"]
            return state

        first = state.get("user_input", "")[:100].strip()
        title = re.sub(r'[^\u4e00-\u9fa5a-zA-Z0-9\s\-\_]', '', first)[:50]
        state["title"] = title or "未命名对话"
        state["thread_data"]["title"] = state["title"]
        return state


class MemoryMiddleware(BaseMiddleware):
    """全局记忆检索 (D12) — 按需检索，不全量加载"""
    name = "memory"
    order = 8

    def __init__(self, memory_engine=None, scope: str = "all", top_k: int = 3):
        self.engine = memory_engine
        self.scope = scope
        self.top_k = top_k

    async def process(self, state: dict) -> dict:
        if not self.engine:
            return state
        try:
            keywords = re.findall(r'[\u4e00-\u9fa5]{2,}|[a-zA-Z]{3,}', state.get("user_input", ""))[:10]
            result = await self.engine.retrieve(
                task_type=state.get("task_type", ""),
                keywords=keywords,
                memory_scope=self.scope,
                top_k=self.top_k,
            )
            state["memory_fragments"] = result
        except Exception as e:
            state.setdefault("_errors", []).append(f"Memory: {e}")
        return state


class ViewImageMiddleware(BaseMiddleware):
    """图片处理"""
    name = "view_image"
    order = 9

    async def process(self, state: dict) -> dict:
        images = [u for u in state.get("uploads", []) if u.get("type") in ("jpg", "jpeg", "png", "gif", "webp")]
        if images:
            state["pending_images"] = images
        return state


class DeferredToolFilterMiddleware(BaseMiddleware):
    """延迟工具调用过滤"""
    name = "deferred_tool_filter"
    order = 10

    PATTERNS = [
        r"(?:write|save|create|generate|build|compile|deploy|publish)",
        r"(?:api_call|http_request|fetch_url|scrape)",
    ]

    async def process(self, state: dict) -> dict:
        immediate, deferred = [], []
        for call in state.get("tool_calls", []):
            name = call.get("tool_name", "")
            if any(re.search(p, name, re.IGNORECASE) for p in self.PATTERNS):
                deferred.append(call)
            else:
                immediate.append(call)
        state["tool_calls"] = immediate
        state["deferred_tool_calls"] = deferred
        return state


class SubagentLimitMiddleware(BaseMiddleware):
    """子 Agent 调用限制 — 递归深度 2, 次数 5"""
    name = "subagent_limit"
    order = 11

    MAX_DEPTH = 2
    MAX_CALLS = 5

    async def process(self, state: dict) -> dict:
        depth = state.get("thread_data", {}).get("subagent_depth", 0)
        calls = state.get("thread_data", {}).get("subagent_calls", 0)

        if depth > self.MAX_DEPTH:
            state["_error"] = f"子 Agent 递归深度超限 ({depth} > {self.MAX_DEPTH})"
            return None  # 中断
        if calls > self.MAX_CALLS:
            state["_error"] = f"子 Agent 调用次数超限 ({calls} > {self.MAX_CALLS})"
            return None

        state["thread_data"]["subagent_calls"] = calls + 1
        return state


class AcceptanceMiddleware(BaseMiddleware):
    """验收中间件 (D10/D11) — 按 task_type 定义维度与权重"""
    name = "acceptance"
    order = 12

    DIMENSIONS = {
        "intelligence": {"dims": ["准确性", "完整性", "时效性", "来源可信度"], "weights": [.30, .25, .25, .20], "min_q": 70, "min_c": 0.6},
        "code_dev": {"dims": ["功能完整性", "代码质量", "可维护性", "测试覆盖"], "weights": [.30, .30, .20, .20], "min_q": 60, "min_c": 0.5},
        "web_dev": {"dims": ["页面完整性", "响应式", "性能", "UI还原度"], "weights": [.30, .25, .20, .25], "min_q": 65, "min_c": 0.5},
        "image_process": {"dims": ["视觉效果", "分辨率", "需求匹配度"], "weights": [.40, .30, .30], "min_q": 65, "min_c": 0.5},
        "data": {"dims": ["数据准确性", "分析深度", "可视化质量"], "weights": [.35, .35, .30], "min_q": 70, "min_c": 0.6},
        "doc": {"dims": ["结构完整性", "内容准确性", "可读性"], "weights": [.35, .35, .30], "min_q": 60, "min_c": 0.5},
    }

    def __init__(self, min_confidence: float = None, min_quality: int = None):
        self._min_confidence = min_confidence
        self._min_quality = min_quality

    async def evaluate(self, result: dict) -> dict:
        confidence = result.get("confidence", 0)
        quality = result.get("quality_score", 0)
        tt = result.get("task_type", "")
        cfg = self.DIMENSIONS.get(tt, {"min_c": 0.5, "min_q": 60})

        min_c = self._min_confidence if self._min_confidence is not None else cfg["min_c"]
        min_q = self._min_quality if self._min_quality is not None else cfg["min_q"]

        passed = confidence >= min_c and quality >= min_q
        reason = ""
        if not passed:
            r = []
            if confidence < min_c:
                r.append(f"confidence不足 ({confidence:.2f} < {min_c:.2f})")
            if quality < min_q:
                r.append(f"quality不足 ({quality} < {min_q})")
            reason = "; ".join(r)

        return {
            "passed": passed,
            "confidence": confidence,
            "quality_score": quality,
            "reason": reason,
            "dimensions": cfg.get("dims", []),
        }

    async def process(self, state: dict) -> dict:
        result = state.get("agent_result")
        if not result:
            return state

        eval_result = await self.evaluate(result)
        state["acceptance"] = eval_result
        if not eval_result["passed"]:
            logger.warning(f"Acceptance FAILED: {eval_result['reason']}")
            state["acceptance_failed"] = True
        return state


class ClarificationMiddleware(BaseMiddleware):
    """澄清中间件 — 必须在最后，拦截澄清请求"""
    name = "clarification"
    order = 13

    PATTERNS = [
        r"(?:需要|请|能否|是否|确认|clarif|unclear|need more|missing)",
        r"(?:请提供|请确认|请问|需要你|还需要|我不确定)",
    ]

    async def process(self, state: dict) -> dict:
        if state.get("_error"):
            return state

        # 检查 agent 结果中的澄清
        agent_result = state.get("agent_result") or {}
        result_text = agent_result.get("result_summary", "")
        if any(re.search(p, result_text, re.IGNORECASE) for p in self.PATTERNS):
            state["clarification"] = result_text[:200]
            return None  # 中断

        # 检查用户输入是否太短
        if len(state.get("user_input", "").strip()) < 3:
            state["clarification"] = "请输入更具体的需求"
            return None

        return state


# ─────────────────────────────────────────────────────────────
# 便捷工厂
# ─────────────────────────────────────────────────────────────

def create_default_chain(
    task_pool=None, redis_client=None, memory_engine=None,
    llm_client=None, work_dir: str = "workspace",
) -> MiddlewareChain:
    """创建默认 13 层中间件链"""
    chain = MiddlewareChain()
    chain.register(ThreadDataMiddleware(task_pool, redis_client))
    chain.register(UploadsMiddleware())
    chain.register(SandboxMiddleware(work_dir))
    chain.register(DanglingToolCallMiddleware())
    chain.register(SummarizationMiddleware(llm_client))
    chain.register(TodoMiddleware())
    chain.register(TitleMiddleware())
    chain.register(MemoryMiddleware(memory_engine))
    chain.register(ViewImageMiddleware())
    chain.register(DeferredToolFilterMiddleware())
    chain.register(SubagentLimitMiddleware())
    chain.register(AcceptanceMiddleware())
    chain.register(ClarificationMiddleware())
    chain.build()
    return chain
