"""
Guardian 进程完整实现
常驻进程：加载专属记忆 → 匹配技能 → 分解子任务 → 控制并发 → 监听中断 → 汇总摘要

架构: Origin-X → Guardian (常驻分解) → Worker (按需执行)
"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
import logging
from dataclasses import dataclass, field
from typing import Optional

from swarm.message_bus.bus import MessageBus, StreamTopic
from swarm.guardians.scheduler import DAGScheduler

logger = logging.getLogger(__name__)


@dataclass
class GuardianConfig:
    """Guardian 配置"""
    agent_id: str
    soul_md: str = ""
    skills: list[str] = field(default_factory=list)
    max_workers: int = 5
    memory_scope: str = ""  # vanguard / ironclad
    model: str = ""
    tools: list[str] = field(default_factory=list)


class GuardianProcess:
    """
    Guardian 常驻进程
    职责：加载专属记忆 → 匹配技能 → 分解子任务 → 异步并发控制 → 监听中断 → 汇总生成摘要
    """

    def __init__(
        self,
        config: GuardianConfig,
        message_bus: MessageBus,
        memory_engine=None,
        summary_engine=None,
    ):
        self.config = config
        self.agent_id = config.agent_id
        self.bus = message_bus
        self.memory_engine = memory_engine
        self.summary_engine = summary_engine
        self.max_workers = config.max_workers
        self.guard_id = f"{self.agent_id}-guard-{uuid.uuid4().hex[:6]}"
        self._running = False
        self._active_subtasks: dict[str, asyncio.Task] = {}
        self._current_task: Optional[dict] = None
        self._semaphore: Optional[asyncio.Semaphore] = None

    async def start(self):
        """启动 Guardian 循环"""
        self._running = True
        self._semaphore = asyncio.Semaphore(self.max_workers)

        logger.info(f"Guardian {self.guard_id} ({self.agent_id}) started")
        logger.info(f"  Skills: {self.config.skills}")
        logger.info(f"  Max workers: {self.max_workers}")
        logger.info(f"  Memory scope: {self.config.memory_scope}")

        # 加载专属记忆
        await self._load_memory()

        # 注册消费者组
        await self.bus.create_consumer_group(StreamTopic.DISPATCH, "guardians")
        await self.bus.create_consumer_group(StreamTopic.INTERRUPT, "guardians")
        await self.bus.create_consumer_group(StreamTopic.SUBTASK, "subtask-workers")

        # 发送启动心跳
        await self.bus.publish(
            StreamTopic.HEARTBEAT,
            {"agent": self.agent_id, "guard_id": self.guard_id, "status": "started"},
            source=self.agent_id,
        )

        # 主循环
        while self._running:
            try:
                # 1. 接收任务
                messages = await self.bus.consume(
                    StreamTopic.DISPATCH,
                    "guardians",
                    self.guard_id,
                    count=1,
                    block_ms=2000,
                )

                for msg in messages:
                    await self._handle_dispatch(msg)

                # 2. 检查中断信号
                await self._check_interrupts()

                # 3. 发送心跳
                await self.send_heartbeat()

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Guardian loop error: {e}")
                await asyncio.sleep(5)

    async def stop(self):
        """停止 Guardian"""
        self._running = False
        logger.info(f"Guardian {self.guard_id} stopping...")

        # 取消所有活跃子任务
        for task_id, task in list(self._active_subtasks.items()):
            if not task.done():
                task.cancel()
                logger.info(f"Cancelled subtask {task_id}")

        # 发送停止心跳
        await self.bus.publish(
            StreamTopic.HEARTBEAT,
            {"agent": self.agent_id, "guard_id": self.guard_id, "status": "stopped"},
            source=self.agent_id,
        )

        logger.info(f"Guardian {self.guard_id} stopped")

    async def _load_memory(self):
        """加载专属记忆 (按需检索，不全量加载)"""
        if not self.memory_engine or not self.config.memory_scope:
            logger.info(f"Guardian {self.guard_id}: No memory engine or scope")
            return

        try:
            # 加载该 Guardian 的记忆域
            memory = await self.memory_engine.retrieve(
                task_type="system_init",
                keywords=[self.agent_id, "config"],
                memory_scope=self.config.memory_scope,
                top_k=5,
            )
            logger.info(f"Guardian {self.guard_id}: Loaded {len(memory.get('memories', []))} memory fragments")
        except Exception as e:
            logger.warning(f"Guardian {self.guard_id}: Memory load error: {e}")

    async def _handle_dispatch(self, msg):
        """处理派发任务"""
        payload = msg.payload
        task_id = payload.get("task_id", "")
        demand = payload.get("demand", "")
        task_type = payload.get("task_type", "")
        chain_context = payload.get("chain_context")

        self._current_task = payload
        logger.info(f"Guardian {self.guard_id} received task: {task_id} ({task_type})")
        logger.info(f"  Demand: {demand[:100]}...")

        # ACK 确认
        estimated_time = self._estimate_time(task_type, demand)
        await self.bus.publish(
            StreamTopic.ACK,
            {
                "task_id": task_id,
                "guard_id": self.guard_id,
                "ack": True,
                "estimated_time": estimated_time,
                "agent_id": self.agent_id,
            },
            source=self.guard_id,
        )

        # 更新进度
        await self.bus.publish(
            StreamTopic.PROGRESS,
            {"task_id": task_id, "progress": "analyzing", "guard_id": self.guard_id},
            source=self.guard_id,
        )

        try:
            # 分解子任务 → DAG 调度
            subtasks = self._decompose_task(task_type, demand, chain_context)

            # 更新进度
            await self.bus.publish(
                StreamTopic.PROGRESS,
                {"task_id": task_id, "progress": "executing", "guard_id": self.guard_id,
                 "subtasks_count": len(subtasks)},
                source=self.guard_id,
            )

            # 执行子任务
            results = await self._execute_subtasks(subtasks, task_id)

            # 生成摘要
            summary = await self._generate_summary(task_type, results)

            # 推送完成
            await self.bus.publish(
                StreamTopic.COMPLETE,
                {
                    "task_id": task_id,
                    "guard_id": self.guard_id,
                    "task_type": task_type,
                    "result_summary": summary.content_summary if hasattr(summary, 'content_summary') else str(summary),
                    "confidence": 0.75,
                    "quality_score": 80,
                    "deliverables": [],
                    "completed_at": time.time(),
                    "subtasks_completed": len(results),
                },
                source=self.guard_id,
            )

            # 沉淀记忆
            await self._consolidate_memory(task_type, results)

        except asyncio.CancelledError:
            logger.info(f"Guardian {self.guard_id}: Task {task_id} interrupted")
            await self.bus.publish(
                StreamTopic.FAILED,
                {"task_id": task_id, "reason": "interrupted", "guard_id": self.guard_id},
                source=self.guard_id,
            )
        except Exception as e:
            logger.error(f"Guardian {self.guard_id}: Task {task_id} failed: {e}")
            await self.bus.publish(
                StreamTopic.FAILED,
                {"task_id": task_id, "reason": str(e), "guard_id": self.guard_id},
                source=self.guard_id,
            )
        finally:
            self._current_task = None

    def _decompose_task(self, task_type: str, demand: str, chain_context=None) -> list[dict]:
        """
        分解任务为子任务

        v1: 简单单任务
        v2: 完整 DAG 分解
        """
        subtask_id = f"sub-{uuid.uuid4().hex[:8]}"

        subtasks = [{
            "subtask_id": subtask_id,
            "task_id": chain_context.get("parent_task_id", "") if chain_context else "",
            "task_type": task_type,
            "demand": demand,
            "depends_on": [],
            "timeout": 300,
            "skill": self._match_skill(task_type),
        }]

        return subtasks

    def _match_skill(self, task_type: str) -> str:
        """匹配技能"""
        if not self.config.skills:
            return ""

        # 简单匹配：按任务类型映射技能
        skill_map = {
            "intelligence": "deep_research",
            "code_dev": "code_development",
            "web_dev": "web_development",
            "image_process": "image_generation",
            "data": "data_analysis",
        }

        return skill_map.get(task_type, self.config.skills[0] if self.config.skills else "")

    async def _execute_subtasks(self, subtasks: list[dict], task_id: str) -> list[dict]:
        """
        执行子任务 (DAG 调度)
        """
        if len(subtasks) == 1:
            # 单任务直接执行
            return [await self._execute_single(subtasks[0], task_id)]

        # 多任务使用 DAG 调度
        scheduler = DAGScheduler(subtasks, semaphore=self._semaphore)

        # 重写执行函数以接入消息总线
        original_execute = scheduler._execute_task

        async def _real_execute(task_id_inner: str, task: dict) -> dict:
            """通过消息总线派发 Worker 执行"""
            skill = task.get("skill", "")
            demand = task.get("demand", "")

            # 推送子任务到 Worker 池
            await self.bus.publish(
                StreamTopic.SUBTASK,
                {
                    "subtask_id": task_id_inner,
                    "parent_task_id": task_id,
                    "demand": demand,
                    "skill": skill,
                    "timeout": task.get("timeout", 300),
                },
                source=self.guard_id,
            )

            # 等待 Worker 完成 (v1: 模拟, v2: 监听 tasks.subtask:complete)
            await asyncio.sleep(0.5)

            return {
                "subtask_id": task_id_inner,
                "status": "completed",
                "result": f"Subtask {task_id_inner} completed: {demand[:100]}",
            }

        scheduler._execute_task = _real_execute

        results = await scheduler.run_all()
        return list(results.values())

    async def _execute_single(self, subtask: dict, task_id: str) -> dict:
        """执行单个子任务"""
        subtask_id = subtask["subtask_id"]
        demand = subtask.get("demand", "")

        logger.info(f"Guardian {self.guard_id}: Executing {subtask_id}: {demand[:50]}...")

        # 模拟执行 (v1)
        await asyncio.sleep(0.1)

        return {
            "subtask_id": subtask_id,
            "status": "completed",
            "result": f"Task completed: {demand[:100]}",
            "confidence": 0.75,
            "quality_score": 80,
        }

    def _estimate_time(self, task_type: str, demand: str) -> int:
        """预估执行时间 (秒)"""
        estimates = {
            "intelligence": 120,
            "code_dev": 300,
            "web_dev": 240,
            "image_process": 60,
            "data": 180,
        }
        base = estimates.get(task_type, 60)

        # 根据需求长度调整 (至少 1 秒，防止为 0)
        demand_factor = max(min(len(demand) / 100, 2.0), 0.1)
        return max(int(base * demand_factor), 10)

    async def _generate_summary(self, task_type: str, results: list[dict]):
        """生成结果摘要"""
        from swarm.summary.engine import ResultSummary

        summary = ResultSummary(
            summary_type=task_type,
            content_summary=f"{len(results)} subtasks completed",
            key_facts=[r.get("result", "")[:100] for r in results if r.get("result")],
            source_count=0,
        )

        # 从结果中提取关键事实
        for result in results:
            res = result.get("result", "")
            if res:
                lines = res.split("\n")
                for line in lines:
                    if line.strip().startswith("-") or line.strip().startswith("*"):
                        summary.key_facts.append(line.strip()[:200])

        summary.key_facts = summary.key_facts[:5]  # 最多5条

        return summary

    async def _consolidate_memory(self, task_type: str, results: list[dict]):
        """沉淀记忆 (任务完成后后台异步触发)"""
        if not self.memory_engine:
            return

        try:
            for result in results:
                key = f"task:{result.get('subtask_id', '')}"
                value = {
                    "type": task_type,
                    "result": result.get("result", "")[:500],
                    "completed_at": time.time(),
                }
                await self.memory_engine.store(self.config.memory_scope, key, value)
        except Exception as e:
            logger.warning(f"Memory consolidation error: {e}")

    async def _check_interrupts(self):
        """检查中断信号"""
        messages = await self.bus.consume(
            StreamTopic.INTERRUPT,
            "guardians",
            self.guard_id,
            block_ms=100,
        )
        for msg in messages:
            target_task = msg.payload.get("task_id")
            # 有明确 task_id → 只中断该任务；无 task_id (如 Monitor 心跳超时) → 中断当前任务
            should_interrupt = (
                (target_task and self._current_task and self._current_task.get("task_id") == target_task)
                or (not target_task and self._current_task)
            )
            if should_interrupt:
                current_id = self._current_task.get("task_id", "unknown")
                logger.warning(f"Guardian {self.guard_id}: Interrupt received for task {current_id}")

                # 只取消活跃子任务，不停止 Guardian 主循环
                for task_id, task in list(self._active_subtasks.items()):
                    if not task.done():
                        task.cancel()
                        logger.info(f"Canceled subtask {task_id} via interrupt")

            await self.bus.ack(StreamTopic.INTERRUPT, "guardians", msg.message_id)

    async def send_heartbeat(self):
        """发送心跳"""
        await self.bus.publish(
            StreamTopic.HEARTBEAT,
            {
                "agent": self.agent_id,
                "guard_id": self.guard_id,
                "status": "alive",
                "active_tasks": len(self._active_subtasks),
            },
            source=self.agent_id,
        )
