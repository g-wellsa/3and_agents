"""
DAGScheduler — 子任务依赖编排 (D19)
Guardian 内 DAG 解析，depends_on 声明依赖
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from typing import Optional

logger = logging.getLogger(__name__)

# 依赖等待超时 (秒)
DEPENDENCY_WAIT_TIMEOUT = 3600


class DAGScheduler:
    """
    守护实例内的子任务 DAG 调度器
    Guardian 内存维护依赖图，不持久化
    """

    def __init__(
        self,
        subtasks: list[dict],
        semaphore: Optional[asyncio.Semaphore] = None,
    ):
        self._semaphore_arg = semaphore
        self.semaphore: Optional[asyncio.Semaphore] = None
        self.tasks = {st["subtask_id"]: st for st in subtasks}
        self.results: dict[str, dict] = {}
        self.depends_on: dict[str, list[str]] = {
            st["subtask_id"]: st.get("depends_on", [])
            for st in subtasks
        }
        self.completed: set[str] = set()
        self.running: set[str] = set()
        self._events: dict[str, asyncio.Event] = {}
        self._task_refs: dict[str, asyncio.Task] = {}

        # 循环依赖检测
        self._check_cycles()

    def _check_cycles(self):
        """检测循环依赖，发现则拒绝"""
        visited = set()
        in_stack = set()

        def dfs(node):
            if node in in_stack:
                raise ValueError(f"Circular dependency detected: {node}")
            if node in visited:
                return
            in_stack.add(node)
            for dep in self.depends_on.get(node, []):
                dfs(dep)
            in_stack.remove(node)
            visited.add(node)

        for task_id in self.tasks:
            dfs(task_id)

    async def run_all(self) -> dict[str, dict]:
        """执行所有子任务，按依赖关系动态解锁"""
        if self.semaphore is None:
            self.semaphore = self._semaphore_arg or asyncio.Semaphore(5)
        # 延迟创建 Events (必须在运行中的 event loop 中创建)
        if not self._events:
            self._events = {tid: asyncio.Event() for tid in self.tasks}
        # 第一轮: 派发所有无依赖的任务
        for task_id, deps in self.depends_on.items():
            if not deps:
                self._dispatch(task_id)

        # 等待所有任务完成
        if self._events:
            await asyncio.gather(*[
                self._events[tid].wait()
                for tid in self.tasks
            ])

        return self.results

    def _dispatch(self, task_id: str):
        """派发单个子任务"""
        self.running.add(task_id)
        task = asyncio.create_task(self._run_with_deps(task_id, self.tasks[task_id]))
        self._task_refs[task_id] = task
        task.add_done_callback(lambda t, tid=task_id: self._on_task_done(t, tid))

    def _on_task_done(self, task: asyncio.Task, task_id: str):
        """任务完成回调 — 防止静默失败"""
        if task.cancelled():
            logger.warning(f"Subtask {task_id} was cancelled")
        elif task.exception():
            exc = task.exception()
            logger.error(f"Subtask {task_id} failed with exception: {exc}")
            # 标记失败但设置 event 防止死锁
            if task_id not in self.completed:
                self.results[task_id] = {
                    "subtask_id": task_id,
                    "status": "failed",
                    "error": str(exc),
                }
                self.completed.add(task_id)
                self.running.discard(task_id)
                self._events[task_id].set()
                self._unlock_dependents(task_id)

    async def _run_with_deps(self, task_id: str, task: dict):
        """等待依赖完成后，执行子任务"""
        deps = self.depends_on.get(task_id, [])

        # 等待所有依赖完成 (带超时防死锁)
        for dep_id in deps:
            if dep_id not in self.completed:
                try:
                    await asyncio.wait_for(
                        self._events[dep_id].wait(),
                        timeout=DEPENDENCY_WAIT_TIMEOUT,
                    )
                except asyncio.TimeoutError:
                    logger.error(f"Subtask {task_id}: dependency {dep_id} timed out at {DEPENDENCY_WAIT_TIMEOUT}s")
                    self.results[task_id] = {
                        "subtask_id": task_id,
                        "status": "failed",
                        "error": f"Dependency {dep_id} timed out",
                    }
                    self.completed.add(task_id)
                    self.running.discard(task_id)
                    self._events[task_id].set()
                    self._unlock_dependents(task_id)
                    return

        # 通过 Semaphore 执行
        async with self.semaphore:
            result = await self._execute_task(task_id, task)

        # 标记完成
        self.completed.add(task_id)
        self.running.discard(task_id)
        self.results[task_id] = result
        self._events[task_id].set()

        # 解锁依赖此任务的后续任务
        self._unlock_dependents(task_id)

    def _unlock_dependents(self, completed_task_id: str):
        """检查哪些任务依赖当前完成的任务，满足则派发"""
        for task_id, deps in self.depends_on.items():
            if task_id in self.completed or task_id in self.running:
                continue
            if all(dep in self.completed for dep in deps):
                self._dispatch(task_id)

    async def _execute_task(self, task_id: str, task: dict) -> dict:
        """
        实际执行子任务 (通过 Redis Streams 派发)
        v1: 模拟执行
        v2: 实际派发 Worker
        """
        logger.info(f"Executing subtask {task_id}: {task.get('describe', '')}")
        # v1: 模拟
        await asyncio.sleep(0.1)
        return {
            "subtask_id": task_id,
            "status": "completed",
            "result": "demo result",
        }
