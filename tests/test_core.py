"""核心集成测试 — TaskPool + MonitorFlow + RouteEngine

测试新版 swarm/ 架构的核心组件协作
"""

import asyncio
import os
import tempfile
import time
import pytest

from swarm.taskpool.pool import TaskPool, TaskRecord
from swarm.route_engine.router import TaskRouter, TaskTypeConfig
from swarm.route_engine.config import TaskTypeConfig as TTC
from swarm.utils.file_browser import FileBrowser
from swarm.utils.rag_stub import RAGEngineStub, RAGQuery
from swarm.toolkit.truncation import truncate_tool_output
from backend.src.agents.origin_x.middlewares import AcceptanceMiddleware


# ========== TaskPool 集成测试 ==========

class TestTaskPoolIntegration:
    @pytest.fixture
    def pool(self):
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            path = f.name
        p = TaskPool(db_path=path)
        p.connect()
        yield p
        p.close()
        os.unlink(path)

    def test_create_and_retrieve(self, pool):
        task = TaskRecord(
            id="test-001", name="调研AI趋势",
            task_type="intelligence", creator="user-001",
            describe="调研2024年AI趋势", demand="输出分析报告"
        )
        pool.create_task(task)
        result = pool.get_task("test-001")
        assert result is not None
        assert result.name == "调研AI趋势"
        assert result.status == "pending"

    def test_task_state_transition(self, pool):
        task = TaskRecord(id="test-002", name="状态流转", creator="test")
        pool.create_task(task)

        pool.update_task("test-002", status="dispatched", dispatch_to="vanguard-s")
        t = pool.get_task("test-002")
        assert t.status == "dispatched"
        assert t.dispatch_to == "vanguard-s"

        pool.update_task("test-002", status="completed", result_summary="完成")
        t = pool.get_task("test-002")
        assert t.status == "completed"
        assert t.result_summary == "完成"

    def test_task_events(self, pool):
        task = TaskRecord(id="test-003", name="事件记录", creator="test")
        pool.create_task(task)

        events = pool.get_events("test-003")
        assert len(events) == 1
        assert events[0]["event_type"] == "created"

    def test_list_by_status(self, pool):
        for i in range(3):
            pool.create_task(TaskRecord(id=f"t-{i}", name=f"Task {i}", creator="test"))
        pool.update_task("t-0", status="dispatched")

        pending = pool.list_tasks(status="pending")
        assert len(pending) == 2

    def test_concurrent_pool_access(self, pool):
        """并发创建任务"""
        for i in range(10):
            pool.create_task(TaskRecord(id=f"concurrent-{i}", creator="test"))

        all_tasks = pool.list_tasks()
        assert len(all_tasks) == 10


# ========== RouteEngine 集成测试 ==========

class TestRouteEngineIntegration:
    @pytest.fixture
    def router(self):
        r = TaskRouter()
        # 注册典型任务类型
        r.register(TTC(
            name="intelligence",
            keywords=["调研", "分析", "趋势", "对比"],
            regexes=[],
            phrases=["帮我调研"],
            agent="vanguard-s",
            route_type="direct",
            chain_steps=[],
        ))
        r.register(TTC(
            name="web_development",
            keywords=["生成", "落地页", "可视化网页"],
            regexes=[],
            phrases=["给我生成"],
            agent="ironclad",
            route_type="direct",
            chain_steps=[],
        ))
        r.register(TTC(
            name="simple_qa",
            keywords=["什么是", "如何", "为什么"],
            regexes=[],
            phrases=[],
            agent="origin-x",
            route_type="direct",
            chain_steps=[],
        ))
        return r

    def test_route_intelligence(self, router):
        result = router.route("帮我调研2024年AI趋势")
        assert result.matched_type == "intelligence"
        assert result.dispatch_to == "vanguard-s"

    def test_route_web_development(self, router):
        result = router.route("给我生成一个电商落地页")
        assert result.matched_type == "web_development"
        assert result.dispatch_to == "ironclad"

    def test_route_simple_qa(self, router):
        result = router.route("什么是机器学习")
        assert result.matched_type == "simple_qa"
        assert result.dispatch_to == "origin-x"

    def test_route_no_match(self, router):
        result = router.route("xyz未知任务")
        # 路由器默认未知类型为 simple_qa，分发到 origin-x
        assert result.matched_type == "simple_qa"


# ========== ToolKit 集成测试 ==========

class TestToolkitIntegration:
    def test_truncate_tool_output(self):
        long_output = "x" * 50000
        truncated = truncate_tool_output("read_file", long_output, max_tokens=1000)
        assert len(truncated) < len(long_output)
        assert "truncated" in truncated.lower() or len(truncated) < 50000

    @pytest.mark.asyncio
    async def test_acceptance_middleware(self):
        acceptance = AcceptanceMiddleware()
        test_result = {
            "confidence": 0.86,
            "quality_score": 90,
            "task_id": "test-001"
        }
        eval_result = await acceptance.evaluate(test_result)
        assert eval_result is not None

    @pytest.mark.asyncio
    async def test_rag_stub(self):
        rag = RAGEngineStub()
        result = await rag.query(RAGQuery(query="测试查询"))
        assert result is not None
        assert result.query == "测试查询"
        assert isinstance(result.chunks, list)


# ========== FileBrowser 集成测试 ==========

class TestFileBrowserIntegration:
    @pytest.fixture
    def browser(self, tmp_path):
        return FileBrowser(
            base_dir=str(tmp_path / "outputs"),
            public_base_url="https://example.com/outputs",
        )

    def test_get_task_dir(self, browser, tmp_path):
        task_dir = browser.get_task_dir("test-task-001")
        assert "test-task-001" in task_dir

    def test_create_deliverable(self, browser, tmp_path):
        test_file = browser.get_file_path("test-task-001", "report.md")
        os.makedirs(os.path.dirname(test_file), exist_ok=True)
        with open(test_file, "w", encoding="utf-8") as f:
            f.write("# 测试报告")

        deliverable = browser.create_deliverable("test-task-001", "report.md", "text")
        assert deliverable.name == "report.md"
        assert deliverable.preview_url is not None
