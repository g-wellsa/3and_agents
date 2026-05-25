"""
Origin-X Factory — 创建天书 Agent (13层中间件链完整版)

基于 DeerFlow make_lead_agent 二次开发，整合：
- 13 层中间件链 (含 FactQuery + Acceptance)
- 任务路由识别 (TaskRouter)
- 异步消息总线 (MessageBus)
- 记忆引擎 (MemoryEngine)
"""

import logging
import uuid
from typing import Optional

from backend.src.agents.origin_x.middlewares import (
    MiddlewareChain,
    create_default_chain,
    AcceptanceMiddleware,
    MemoryMiddleware,
)
from backend.src.agents.origin_x.middlewares.fact_query import FactQueryMiddleware
from backend.src.agents.origin_x.router import OriginXRouter

logger = logging.getLogger(__name__)


class OriginXAgent:
    """
    Origin-X (天书) Agent
    决策中心、记忆写入中心、验收中心
    """

    def __init__(
        self,
        message_bus=None,
        task_pool=None,
        memory_engine=None,
        summary_engine=None,
        task_router=None,
        rag_engine=None,
        middleware_chain: Optional[MiddlewareChain] = None,
        llm_client=None,
    ):
        self.message_bus = message_bus
        self.task_pool = task_pool
        self.memory_engine = memory_engine
        self.summary_engine = summary_engine
        self.task_router = task_router
        self.rag_engine = rag_engine
        self.llm_client = llm_client

        # 中间件链
        if middleware_chain:
            self.chain = middleware_chain
        else:
            self.chain = create_default_chain(
                task_pool=task_pool,
                memory_engine=memory_engine,
                llm_client=llm_client,
            )
            # 注入 FactQueryMiddleware (Memory 之后, order=8.5)
            fq = FactQueryMiddleware(
                task_pool=task_pool,
                redis_client=message_bus.redis_client if message_bus else None,
            )
            self.chain.register(fq)
            self.chain.build()

        self.acceptance = AcceptanceMiddleware()

    async def process_request(self, user_id: str, request: str, demand: str = "") -> dict:
        """
        处理用户请求 — 完整中间件链流程

        1. 构建中间件状态
        2. 执行 13 层中间件链
        3. 任务类型识别与路由
        4. 创建任务 (TaskPool)
        5. 派发任务 (MessageBus)
        6. 返回结果
        """
        # 1. 构建状态
        state = {
            "user_id": user_id,
            "user_input": request,
            "demand": demand,
            "task_type": "",
            "thread_data": {},
            "uploads": [],
            "tool_calls": [],
            "deferred_tool_calls": [],
            "memory_fragments": {},
            "agent_result": None,
            "sandbox": {},
            "title": "",
        }

        # 2. 执行中间件链
        state = await self.chain.execute(state)

        # 检查是否被中断
        if state.get("_error"):
            return {"status": "error", "error": state["_error"]}
        if state.get("clarification"):
            return {"status": "clarification", "message": state["clarification"]}
        if state.get("acceptance_failed"):
            return {"status": "rejected", "eval": state.get("acceptance")}

        # 3. 任务类型识别与路由
        if self.task_router:
            route_result = self.task_router.route(request, demand)
            state["task_type"] = route_result.matched_type
            state["route_type"] = route_result.route_type
            state["dispatch_to"] = route_result.dispatch_to
        else:
            state["task_type"] = "simple_qa"
            state["route_type"] = "direct"
            state["dispatch_to"] = "origin-x"

        # 4. 创建任务记录
        if self.task_pool:
            from swarm.taskpool.pool import TaskRecord
            task_id = f"task-{uuid.uuid4().hex[:12]}"
            task = TaskRecord(
                id=task_id,
                name=request[:50],
                describe=request,
                demand=demand,
                task_type=state["task_type"],
                creator=user_id,
                dispatch_to=state["dispatch_to"],
            )
            self.task_pool.create_task(task)
            state["task_id"] = task_id

        # 5. 派发任务
        if state.get("route_type") != "direct" or state.get("dispatch_to") != "origin-x":
            await self._dispatch_task(state)

        return {
            "status": "dispatched",
            "task_id": state.get("task_id"),
            "task_type": state["task_type"],
            "route_type": state["route_type"],
            "dispatch_to": state["dispatch_to"],
        }

    async def _dispatch_task(self, state: dict):
        """派发任务到消息总线"""
        if not self.message_bus:
            logger.warning("No message bus, task not dispatched")
            return

        from swarm.message_bus.bus import StreamTopic

        await self.message_bus.publish(
            StreamTopic.DISPATCH,
            {
                "task_id": state.get("task_id"),
                "task_type": state["task_type"],
                "demand": state.get("demand") or state.get("user_input"),
                "user_id": state["user_id"],
            },
            source="origin-x",
        )
        logger.info(f"Task {state.get('task_id')} dispatched to {state['dispatch_to']}")

    async def accept_result(self, result: dict) -> dict:
        """验收子 Agent 结果"""
        return await self.acceptance.evaluate(result)


def make_origin_x_agent(
    message_bus=None,
    task_pool=None,
    memory_engine=None,
    summary_engine=None,
    task_router=None,
    rag_engine=None,
    llm_client=None,
) -> OriginXAgent:
    """工厂函数 — 创建 Origin-X Agent"""
    return OriginXAgent(
        message_bus=message_bus,
        task_pool=task_pool,
        memory_engine=memory_engine,
        summary_engine=summary_engine,
        task_router=task_router,
        rag_engine=rag_engine,
        llm_client=llm_client,
    )
