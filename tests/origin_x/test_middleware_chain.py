"""Tests for Middleware Chain and all 13 middlewares"""

import pytest
import asyncio
from backend.src.agents.origin_x.middlewares import (
    MiddlewareChain,
    ThreadDataMiddleware,
    UploadsMiddleware,
    SandboxMiddleware,
    DanglingToolCallMiddleware,
    SummarizationMiddleware,
    TodoMiddleware,
    TitleMiddleware,
    MemoryMiddleware,
    ViewImageMiddleware,
    DeferredToolFilterMiddleware,
    SubagentLimitMiddleware,
    AcceptanceMiddleware,
    ClarificationMiddleware,
    create_default_chain,
)


class TestMiddlewareChain:
    """中间件链测试"""

    def test_create_default_chain(self):
        """创建默认链"""
        chain = create_default_chain()
        assert len(chain._middlewares) == 13
        # 验证顺序
        names = [m.name for m in chain._middlewares]
        assert names[0] == "thread_data"
        assert names[-1] == "clarification"

    @pytest.mark.asyncio
    async def test_chain_executes_all(self):
        """链正常执行所有中间件"""
        chain = create_default_chain()
        state = {
            "user_id": "test-user",
            "user_input": "帮我调研AI趋势",
            "demand": "",
            "thread_data": {},
            "uploads": [],
            "tool_calls": [],
            "agent_result": None,
        }
        result = await chain.execute(state)
        assert result is not None
        assert result.get("title"), "TitleMiddleware should set title"

    @pytest.mark.asyncio
    async def test_chain_interrupt_on_error(self):
        """SubagentLimit 超限中断"""
        chain = create_default_chain()
        state = {
            "user_id": "test",
            "user_input": "test",
            "thread_data": {"subagent_depth": 3, "subagent_calls": 10},
            "uploads": [],
            "tool_calls": [],
            "agent_result": None,
        }
        result = await chain.execute(state)
        assert result.get("_error") is not None or result.get("clarification")


class TestThreadDataMiddleware:
    """线程数据中间件"""

    @pytest.mark.asyncio
    async def test_load_thread_data(self):
        """无 Redis 时不报错"""
        mw = ThreadDataMiddleware()
        state = {"user_id": "test", "thread_data": {}}
        result = await mw.process(state)
        assert result is not None


class TestUploadsMiddleware:
    """上传文件中间件"""

    @pytest.mark.asyncio
    async def test_parse_uploads(self):
        """解析上传文件"""
        mw = UploadsMiddleware()
        state = {
            "thread_data": {
                "pending_uploads": [
                    {"filename": "report.pdf", "size": 1024, "path": "/tmp/report.pdf"},
                    {"filename": "image.png", "size": 2048, "path": "/tmp/image.png"},
                ]
            }
        }
        result = await mw.process(state)
        assert len(result["uploads"]) == 2
        assert result["uploads"][0]["type"] == "pdf"
        assert result["uploads"][1]["type"] == "png"


class TestSandboxMiddleware:
    """沙箱中间件"""

    @pytest.mark.asyncio
    async def test_create_workdir(self):
        """创建工作目录"""
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            mw = SandboxMiddleware(work_dir=tmpdir)
            state = {}
            result = await mw.process(state)
            assert "sandbox" in result
            assert result["sandbox"]["work_dir"]


class TestTitleMiddleware:
    """标题中间件"""

    @pytest.mark.asyncio
    async def test_generate_title(self):
        """从用户输入生成标题"""
        mw = TitleMiddleware()
        state = {"user_input": "帮我调研2026年AI趋势", "thread_data": {}}
        result = await mw.process(state)
        assert result["title"] == "帮我调研2026年AI趋势"

    @pytest.mark.asyncio
    async def test_short_title(self):
        """短输入"""
        mw = TitleMiddleware()
        state = {"user_input": "hi", "thread_data": {}}
        result = await mw.process(state)
        assert result["title"] == "hi"

    @pytest.mark.asyncio
    async def test_empty_title(self):
        """空输入使用默认标题"""
        mw = TitleMiddleware()
        state = {"user_input": "", "thread_data": {}}
        result = await mw.process(state)
        assert result["title"] == "未命名对话"


class TestTodoMiddleware:
    """TODO 中间件"""

    @pytest.mark.asyncio
    async def test_extract_todos(self):
        """提取 TODO 项"""
        mw = TodoMiddleware()
        state = {
            "user_input": "做以下事情:\n- TODO 调研AI市场\n- 待办 写报告",
            "thread_data": {"todo_list": []},
        }
        result = await mw.process(state)
        todos = result["thread_data"]["todo_list"]
        assert len(todos) == 2


class TestSubagentLimitMiddleware:
    """子Agent限制中间件"""

    @pytest.mark.asyncio
    async def test_depth_limit(self):
        """递归深度超限中断"""
        mw = SubagentLimitMiddleware()
        state = {"thread_data": {"subagent_depth": 3, "subagent_calls": 0}}
        result = await mw.process(state)
        assert result is None  # 中断

    @pytest.mark.asyncio
    async def test_calls_limit(self):
        """调用次数超限中断"""
        mw = SubagentLimitMiddleware()
        state = {"thread_data": {"subagent_depth": 0, "subagent_calls": 6}}
        result = await mw.process(state)
        assert result is None  # 中断

    @pytest.mark.asyncio
    async def test_within_limits(self):
        """在限制范围内正常通过"""
        mw = SubagentLimitMiddleware()
        state = {"thread_data": {"subagent_depth": 1, "subagent_calls": 2}}
        result = await mw.process(state)
        assert result is not None
        assert result["thread_data"]["subagent_calls"] == 3


class TestClarificationMiddleware:
    """澄清中间件"""

    @pytest.mark.asyncio
    async def test_short_input_clarification(self):
        """输入太短触发澄清"""
        mw = ClarificationMiddleware()
        state = {"user_input": "hi", "thread_data": {}}
        result = await mw.process(state)
        assert result is None  # 中断
        assert state.get("clarification")

    @pytest.mark.asyncio
    async def test_normal_input_passes(self):
        """正常输入通过"""
        mw = ClarificationMiddleware()
        state = {"user_input": "帮我调研2026年AI市场趋势", "thread_data": {}}
        result = await mw.process(state)
        assert result is not None


class TestDeferredToolFilterMiddleware:
    """延迟工具过滤中间件"""

    @pytest.mark.asyncio
    async def test_filter_deferred(self):
        """分离延迟工具调用"""
        mw = DeferredToolFilterMiddleware()
        state = {
            "tool_calls": [
                {"tool_name": "read_file", "args": {}},
                {"tool_name": "write_file", "args": {}},
                {"tool_name": "search_web", "args": {}},
                {"tool_name": "deploy_app", "args": {}},
            ]
        }
        result = await mw.process(state)
        immediate_names = [c["tool_name"] for c in result["tool_calls"]]
        deferred_names = [c["tool_name"] for c in result["deferred_tool_calls"]]
        assert "read_file" in immediate_names
        assert "search_web" in immediate_names
        assert "write_file" in deferred_names
        assert "deploy_app" in deferred_names
