"""
三和 3And — 集成测试
测试端到端流程: 路由 → 任务创建 → 派发 → 验收
"""

import pytest
import asyncio
import os
import tempfile
import sys

# 添加项目根目录到路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from swarm.route_engine.router import TaskRouter, TaskTypeConfig
from swarm.taskpool.pool import TaskPool, TaskRecord
from swarm.summary.engine import SummaryEngine, ResultSummary
from swarm.utils.file_browser import FileBrowser
from swarm.utils.rag_stub import RAGEngineStub
from swarm.toolkit.truncation import truncate_tool_output
from backend.src.agents.origin_x.middlewares import AcceptanceMiddleware


class TestIntegrationPipeline:
    """集成流水线测试"""

    @pytest.fixture
    def pipeline(self):
        """构建测试流水线"""
        # 路由器
        router = TaskRouter()
        router.register(TaskTypeConfig(
            name="intelligence",
            phrases=["市场调研"],
            keywords=["调研", "情报"],
            agent="vanguard-s",
            route_type="direct",
        ))

        # TaskPool
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        pool = TaskPool(db_path=db_path)
        pool.connect()

        # Summary Engine
        summary_engine = SummaryEngine()

        # File Browser
        tmpdir = tempfile.mkdtemp()
        fb = FileBrowser(base_dir=tmpdir, public_base_url="https://example.com/outputs")

        # Acceptance
        acceptance = AcceptanceMiddleware()

        yield {
            "router": router,
            "pool": pool,
            "summary": summary_engine,
            "fb": fb,
            "acceptance": acceptance,
            "tmpdir": tmpdir,
            "db_path": db_path,
        }

        pool.close()

    @pytest.mark.asyncio
    async def test_full_pipeline_intelligence(self, pipeline):
        """测试情报任务完整流水线"""
        # 1. 路由
        route = pipeline["router"].route("帮我做市场调研报告")
        assert route.matched_type == "intelligence"
        assert route.dispatch_to == "vanguard-s"

        # 2. 创建任务
        task = TaskRecord(
            id="int-test-001",
            name="市场调研",
            task_type="intelligence",
            creator="test-user",
            dispatch_to=route.dispatch_to,
        )
        pipeline["pool"].create_task(task)

        # 3. 模拟 Guardian 完成
        pipeline["pool"].update_task(
            "int-test-001",
            status="completed",
            result_summary="AI芯片市场突破500亿美元",
            confidence=0.86,
            quality_score=90,
        )

        # 4. 验收
        result = await pipeline["acceptance"].evaluate({
            "task_id": "int-test-001",
            "confidence": 0.86,
            "quality_score": 90,
        })
        assert result["passed"] is True

        # 5. 生成摘要
        summary = await pipeline["summary"].generate_result_summary(
            "intelligence",
            "AI芯片市场突破500亿美元，多模态成本下降90%",
            [{"channel_type": "official"}],
        )
        assert summary.source_credibility == 0.80

    def test_full_pipeline_web_dev(self, pipeline):
        """测试网页开发流水线"""
        # 1. 路由
        router = TaskRouter()
        router.register(TaskTypeConfig(
            name="web_development",
            phrases=["生成网页"],
            keywords=["网页", "HTML"],
            agent="ironclad",
            route_type="direct",
        ))
        route = router.route("帮我生成一个产品网页")
        assert route.dispatch_to == "ironclad"

        # 2. 创建文件
        task_dir = pipeline["fb"].get_task_dir("web-test-001")
        with open(os.path.join(task_dir, "index.html"), "w") as f:
            f.write("<html><body>Hello</body></html>")

        # 3. 列出交付物
        deliverables = pipeline["fb"].list_task_files("web-test-001")
        assert len(deliverables) == 1
        assert deliverables[0].delivery_type == "webpage"
        assert "https://example.com/outputs/web-test-001/index.html" in deliverables[0].preview_url


class TestToolTruncationIntegration:
    """工具截断集成测试"""

    def test_long_file_read(self):
        """读取大文件截断"""
        content = "line\n" * 10000  # ~50000 chars
        truncated = truncate_tool_output("read_file", content, max_tokens=2000)
        assert "⚠️ [截断]" in truncated
        assert len(truncated) < len(content)

    def test_bash_output_truncation(self):
        """bash 长输出截断"""
        output = "output line\n" * 5000
        truncated = truncate_tool_output("bash", output, max_tokens=1000)
        assert "⚠️ [截断]" in truncated
        assert len(truncated) < len(output)
