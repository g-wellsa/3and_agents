#!/usr/bin/env python3
"""
三和 3And — Demo 启动脚本
启动所有组件：天书 → 消息总线 → Guardian → Worker → Monitor
"""

from __future__ import annotations

import asyncio
import signal
import sys
import os
import logging

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from swarm.message_bus.bus import MessageBus, StreamTopic
from swarm.taskpool.pool import TaskPool
from swarm.taskpool.hardware import HardwareAdaptive
from swarm.memory.engine import MemoryEngine, MemoryConsolidator
from swarm.summary.engine import SummaryEngine
from swarm.route_engine.router import TaskRouter, TaskTypeConfig
from swarm.route_engine.config import TaskTypeConfig as TTC
from swarm.utils.config import load_config
from swarm.utils.file_browser import FileBrowser
from swarm.utils.rag_stub import RAGEngineStub
from backend.src.agents.origin_x.factory import make_origin_x_agent
from backend.src.agents.origin_x.middlewares import AcceptanceMiddleware
from swarm.guardians.guardian import GuardianProcess, GuardianConfig
from swarm.monitor.monitor import MonitorFlow

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("sanhe-demo")


class SanheDemo:
    """三和 3And Demo 运行器"""

    def __init__(self):
        self.config = load_config("config.yaml")
        self.bus: MessageBus | None = None
        self.task_pool: TaskPool | None = None
        self.hardware: HardwareAdaptive | None = None
        self.memory_engine: MemoryEngine | None = None
        self.summary_engine: SummaryEngine | None = None
        self.task_router: TaskRouter | None = None
        self.file_browser: FileBrowser | None = None
        self.rag_engine: RAGEngineStub | None = None
        self.origin_x = None
        self.guardians: list[GuardianProcess] = []
        self.monitor: MonitorFlow | None = None
        self._running = False

    async def start(self):
        """启动所有组件"""
        logger.info("=" * 60)
        logger.info("三和 3And Demo 启动中...")
        logger.info("=" * 60)

        # 1. 硬件检测
        self.hardware = HardwareAdaptive()
        tier = self.hardware.detect()
        logger.info(f"硬件档位: {tier.value}")

        # 2. 消息总线
        redis_url = self.config.get("redis", {}).get("url", "redis://localhost:6379")
        self.bus = MessageBus(redis_url=redis_url)
        await self.bus.connect()

        # 3. TaskPool
        self.task_pool = TaskPool(
            db_path=self.config.get("database", {}).get("path", "data/taskpool.db")
        )
        self.task_pool.connect()

        # 4. 记忆引擎
        self.memory_engine = MemoryEngine(redis_client=self.bus.redis_client)

        # 5. 摘要引擎
        self.summary_engine = SummaryEngine()

        # 6. 任务路由器
        self.task_router = TaskRouter()
        self._register_task_types()

        # 7. 文件浏览器
        fb_cfg = self.config.get("file_browser", {})
        self.file_browser = FileBrowser(
            base_dir=fb_cfg.get("base_dir", "data/outputs"),
            public_base_url=fb_cfg.get("public_url", "https://filebrowser.example.com/outputs"),
        )

        # 8. RAG Stub
        self.rag_engine = RAGEngineStub()

        # 9. 天书 Agent
        self.origin_x = make_origin_x_agent(
            message_bus=self.bus,
            task_pool=self.task_pool,
            memory_engine=self.memory_engine,
            summary_engine=self.summary_engine,
            task_router=self.task_router,
            rag_engine=self.rag_engine,
        )

        # 10. Guardian 进程
        agent_cfg = self.config.get("agents", {})
        guardian_defaults = {
            "vanguard-s": {"skills": ["deep-research", "consulting-analysis"], "memory_scope": "vanguard"},
            "ironclad": {"skills": ["code_development", "web_development"], "memory_scope": "ironclad"},
        }
        for agent_id in ["vanguard-s", "ironclad"]:
            if agent_id in agent_cfg:
                defaults = guardian_defaults.get(agent_id, {})
                ac = agent_cfg[agent_id]
                max_workers = ac.get("max_workers", 5)
                guardian = GuardianProcess(
                    config=GuardianConfig(
                        agent_id=agent_id,
                        skills=ac.get("skills", defaults.get("skills", [])),
                        max_workers=max_workers,
                        memory_scope=ac.get("memory_scope", defaults.get("memory_scope", agent_id)),
                    ),
                    message_bus=self.bus,
                    memory_engine=self.memory_engine,
                    summary_engine=self.summary_engine,
                )
                self.guardians.append(guardian)
                logger.info(f"Guardian registered: {agent_id} (workers={max_workers})")

        # 11. Monitor
        monitor_cfg = self.config.get("monitor", {})
        self.monitor = MonitorFlow(
            message_bus=self.bus,
            heartbeat_interval=monitor_cfg.get("heartbeat_interval", 60),
            ack_timeout=monitor_cfg.get("ack_timeout", 30),
            max_concurrent=self.hardware.config.max_concurrent,
        )

        logger.info("=" * 60)
        logger.info("所有组件初始化完成!")
        logger.info("=" * 60)

        self._running = True

        # 启动 Guardian 和 Monitor 为后台任务
        tasks = []
        for guardian in self.guardians:
            tasks.append(asyncio.create_task(self._guardian_loop(guardian)))
        tasks.append(asyncio.create_task(self._monitor_loop()))

        # 等待信号
        stop_event = asyncio.Event()

        def signal_handler():
            logger.info("收到停止信号...")
            stop_event.set()

        loop = asyncio.get_event_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, signal_handler)
            except NotImplementedError:
                pass

        logger.info("Demo 运行中... (Ctrl+C 停止)")
        await stop_event.wait()

        # 停止
        await self.stop()

    async def stop(self):
        """停止所有组件"""
        logger.info("停止所有组件...")
        self._running = False
        for guardian in self.guardians:
            await guardian.stop()
        if self.monitor:
            await self.monitor.stop()
        if self.bus:
            await self.bus.close()
        if self.task_pool:
            self.task_pool.close()
        logger.info("所有组件已停止")

    def _register_task_types(self):
        """注册任务类型到路由器"""
        task_types = self.config.get("task_types", {})
        for name, cfg in task_types.items():
            self.task_router.register(TaskTypeConfig(
                name=name,
                keywords=cfg.get("keywords", []),
                regexes=cfg.get("regexes", []),
                phrases=cfg.get("phrases", []),
                agent=cfg.get("agent", ""),
                route_type=cfg.get("route_type", "direct"),
                chain_steps=cfg.get("chain_steps", []),
            ))

    async def _guardian_loop(self, guardian: GuardianProcess):
        """Guardian 运行循环"""
        try:
            await guardian.start()
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"Guardian {guardian.guard_id} error: {e}")

    async def _monitor_loop(self):
        """Monitor 运行循环"""
        try:
            await self.monitor.start()
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"Monitor error: {e}")


async def demo_test():
    """快速 Demo 测试 — 不启动常驻进程，只做单次路由 + 任务创建"""
    logging.basicConfig(level=logging.INFO)
    logger.info("Running quick demo test...")

    # 加载配置
    config = load_config("config.yaml")

    # 硬件检测
    hardware = HardwareAdaptive()
    tier = hardware.detect()
    logger.info(f"硬件: {tier.value} (并发={hardware.config.max_concurrent})")

    # 路由器
    router = TaskRouter()
    task_types = config.get("task_types", {})
    for name, cfg in task_types.items():
        router.register(TaskTypeConfig(
            name=name,
            keywords=cfg.get("keywords", []),
            regexes=cfg.get("regexes", []),
            phrases=cfg.get("phrases", []),
            agent=cfg.get("agent", ""),
            route_type=cfg.get("route_type", "direct"),
            chain_steps=cfg.get("chain_steps", []),
        ))

    # 测试路由
    test_cases = [
        "帮我调研2024年AI趋势",
        "给我生成一个电商落地页",
        "什么是机器学习",
        "调研AI市场并生成可视化网页",
    ]

    logger.info("\n=== 路由测试 ===")
    for request in test_cases:
        result = router.route(request)
        logger.info(f"请求: '{request}'")
        logger.info(f"  → 类型: {result.matched_type}, 路由: {result.route_type}, 分发: {result.dispatch_to}")

    # TaskPool 测试
    pool = TaskPool(db_path="data/taskpool.db")
    pool.connect()

    from swarm.taskpool.pool import TaskRecord
    import uuid
    demo_task_id = f"demo-test-{uuid.uuid4().hex[:8]}"
    task = TaskRecord(
        id=demo_task_id,
        name="测试任务",
        describe="Demo 测试任务",
        demand="验证系统功能",
        task_type="simple_qa",
        creator="demo",
    )
    pool.create_task(task)
    logger.info(f"\n任务创建成功: {pool.get_task(demo_task_id).name}")

    # 文件浏览器测试
    fb = FileBrowser()
    task_dir = fb.get_task_dir("demo-task-001")
    logger.info(f"任务目录: {task_dir}")

    # 创建测试文件
    test_file = fb.get_file_path("demo-task-001", "demo.md")
    with open(test_file, "w", encoding="utf-8") as f:
        f.write("# Demo 测试报告\n\n这是 Demo 生成的文件。")

    deliverable = fb.create_deliverable("demo-task-001", "demo.md", "text")
    logger.info(f"交付文件: {deliverable.name} → {deliverable.preview_url}")

    # RAG Stub 测试
    rag = RAGEngineStub()
    from swarm.utils.rag_stub import RAGQuery
    result = await rag.query(RAGQuery(query="测试查询"))
    logger.info(f"RAG 查询: {result.query} → {len(result.chunks)} 条结果")

    # 验收中间件测试
    acceptance = AcceptanceMiddleware()
    test_result = {"confidence": 0.86, "quality_score": 90, "task_id": "demo-task-001"}
    eval_result = await acceptance.evaluate(test_result)
    logger.info(f"验收结果: {eval_result}")

    # 工具截断测试
    from swarm.toolkit.truncation import truncate_tool_output
    long_output = "x" * 50000
    truncated = truncate_tool_output("read_file", long_output, max_tokens=1000)
    logger.info(f"工具截断: {len(long_output)} chars → {len(truncated)} chars")

    # 清理
    pool.close()
    logger.info("\n=== Demo 测试通过! ===")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        asyncio.run(demo_test())
    else:
        demo = SanheDemo()
        try:
            asyncio.run(demo.start())
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
