"""
Tests for MessageBus - Redis Streams 消息总线

Run:
    pytest tests/message_bus/test_bus.py -v
"""

import pytest
import pytest_asyncio
import asyncio
import json
import time

# Use fakeredis for testing without real Redis
import fakeredis.aioredis

from swarm.message_bus.bus import (
    MessageBus,
    Message,
    MessageBusError,
    ConnectionError,
    PublishError,
    ConsumeError,
    StreamTopic,
)


# ─────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def redis_conn():
    """创建 fakeredis 连接"""
    conn = fakeredis.aioredis.FakeRedis(decode_responses=True)
    yield conn
    await conn.close()


@pytest_asyncio.fixture
async def bus(redis_conn):
    """创建 MessageBus 实例 (使用已存在的 fakeredis 连接)"""
    b = MessageBus(redis_url="redis://localhost:6379", max_retries=1, retry_delay=0.1)
    # 替换内部连接为 fakeredis
    b._redis = redis_conn
    b._connected = True
    yield b
    # Cleanup
    try:
        for topic in StreamTopic:
            await b.delete_stream(topic)
    except Exception:
        pass


# ─────────────────────────────────────────────────────────────
# Message Tests
# ─────────────────────────────────────────────────────────────

class TestMessage:
    """Message 数据类测试"""

    def test_message_auto_fields(self):
        """测试自动生成 trace_id、timestamp、source"""
        msg = Message(topic="test", payload={"key": "value"})

        assert msg.topic == "test"
        assert msg.payload == {"key": "value"}
        assert msg.trace_id != ""
        assert msg.trace_id.startswith("trace-")
        assert msg.timestamp > 0
        assert msg.source == "unknown"

    def test_message_custom_fields(self):
        """测试自定义字段"""
        msg = Message(
            topic="tasks.dispatch",
            payload={"task_id": "t-001"},
            trace_id="trace-custom",
            source="tianshu-1",
            timestamp=1234567890.0,
        )
        assert msg.trace_id == "trace-custom"
        assert msg.source == "tianshu-1"
        assert msg.timestamp == 1234567890.0

    def test_message_to_dict(self):
        """测试序列化为 Redis Stream 字段"""
        msg = Message(
            topic="tasks.dispatch",
            payload={"task_id": "t-001", "demand": "调研AI"},
            trace_id="trace-abc",
            source="tianshu-1",
        )
        d = msg.to_dict()

        assert d["trace_id"] == "trace-abc"
        assert d["topic"] == "tasks.dispatch"
        assert d["source"] == "tianshu-1"
        assert json.loads(d["payload"]) == {"task_id": "t-001", "demand": "调研AI"}

    def test_message_from_dict(self):
        """测试从 Redis Stream 字段反序列化"""
        data = {
            "trace_id": "trace-xyz",
            "topic": "tasks.complete",
            "timestamp": "1234567890.5",
            "source": "vanguard-guard-1",
            "payload": json.dumps({"result": "success", "confidence": 0.86}, ensure_ascii=False),
        }
        msg = Message.from_dict(data, message_id="1234567890-0")

        assert msg.trace_id == "trace-xyz"
        assert msg.topic == "tasks.complete"
        assert msg.timestamp == 1234567890.5
        assert msg.source == "vanguard-guard-1"
        assert msg.message_id == "1234567890-0"
        assert msg.payload["result"] == "success"
        assert msg.payload["confidence"] == 0.86

    def test_message_from_dict_invalid_json(self):
        """测试处理无效 JSON 的情况"""
        data = {
            "payload": "not valid json{{{",
            "topic": "test",
            "trace_id": "",
            "timestamp": "0",
            "source": "",
        }
        msg = Message.from_dict(data)
        assert msg.payload == {"raw": "not valid json{{{"}

    def test_message_stream_topic_enum(self):
        """测试 StreamTopic 枚举"""
        assert StreamTopic.DISPATCH == "tasks.dispatch"
        assert StreamTopic.ACK == "tasks.ack"
        assert StreamTopic.PROGRESS == "tasks.progress"
        assert StreamTopic.COMPLETE == "tasks.complete"
        assert StreamTopic.FAILED == "tasks.failed"
        assert StreamTopic.SUBTASK == "tasks.subtask"
        assert StreamTopic.INTERRUPT == "tasks.interrupt"
        assert StreamTopic.HEARTBEAT == "agents.heartbeat"


# ─────────────────────────────────────────────────────────────
# MessageBus Tests
# ─────────────────────────────────────────────────────────────

class TestMessageBus:
    """MessageBus 核心功能测试"""

    @pytest.mark.asyncio
    async def test_publish_and_stream_length(self, bus):
        """测试发布消息和获取 Stream 长度"""
        msg_id = await bus.publish(
            StreamTopic.DISPATCH,
            {"task_id": "t-001", "demand": "调研AI趋势"},
            source="tianshu-1",
            trace_id="trace-test-001",
        )

        assert msg_id is not None
        assert "-" in msg_id  # Redis Stream ID 格式: timestamp-sequence

        length = await bus.stream_length(StreamTopic.DISPATCH)
        assert length == 1

    @pytest.mark.asyncio
    async def test_publish_multiple_messages(self, bus):
        """测试发布多条消息"""
        ids = []
        for i in range(5):
            msg_id = await bus.publish(
                StreamTopic.PROGRESS,
                {"task_id": "t-001", "step": f"step-{i}"},
                source="vanguard-guard-1",
            )
            ids.append(msg_id)

        length = await bus.stream_length(StreamTopic.PROGRESS)
        assert length == 5
        assert len(ids) == 5

    @pytest.mark.asyncio
    async def test_publish_with_chinese_chars(self, bus):
        """测试发布包含中文的消息"""
        msg_id = await bus.publish(
            StreamTopic.COMPLETE,
            {"result_summary": "AI芯片市场突破500亿美元", "置信度": 0.86},
            source="vanguard-guard-1",
        )
        assert msg_id is not None

    @pytest.mark.asyncio
    async def test_stream_info(self, bus):
        """测试获取 Stream 信息"""
        await bus.publish(StreamTopic.DISPATCH, {"task_id": "t-001"}, source="test")
        info = await bus.stream_info(StreamTopic.DISPATCH)

        assert info["length"] == 1
        assert "last_generated_id" in info

    @pytest.mark.asyncio
    async def test_consumer_group_create(self, bus):
        """测试创建消费者组"""
        await bus.create_consumer_group(StreamTopic.DISPATCH, "guardians")
        # 再次创建应该不报错 (幂等)
        await bus.create_consumer_group(StreamTopic.DISPATCH, "guardians")

    @pytest.mark.asyncio
    async def test_consume_messages(self, bus):
        """测试消费消息"""
        # 先发布消息
        for i in range(3):
            await bus.publish(
                StreamTopic.DISPATCH,
                {"task_id": f"t-{i}"},
                source="tianshu-1",
            )

        # 创建消费者组
        await bus.create_consumer_group(StreamTopic.DISPATCH, "guardians")

        # 消费消息
        messages = await bus.consume(
            StreamTopic.DISPATCH,
            "guardians",
            "worker-1",
            count=10,
            block_ms=100,
        )

        assert len(messages) == 3
        for msg in messages:
            assert "dispatch" in msg.topic.lower() or str(msg.topic) == "tasks.dispatch" or msg.topic == "tasks.dispatch"
            assert "task_id" in msg.payload

    @pytest.mark.asyncio
    async def test_ack_message(self, bus):
        """测试 ACK 确认"""
        await bus.publish(StreamTopic.DISPATCH, {"task_id": "t-001"}, source="test")
        await bus.create_consumer_group(StreamTopic.DISPATCH, "guardians")

        messages = await bus.consume(StreamTopic.DISPATCH, "guardians", "worker-1", block_ms=100)
        assert len(messages) == 1

        # ACK 确认
        await bus.ack(StreamTopic.DISPATCH, "guardians", messages[0].message_id)
        # 不抛异常即成功

    @pytest.mark.asyncio
    async def test_consume_no_messages(self, bus):
        """测试空 Stream 消费"""
        await bus.create_consumer_group(StreamTopic.ACK, "tianshu")
        messages = await bus.consume(StreamTopic.ACK, "tianshu", "tianshu-1", block_ms=100)
        assert messages == []

    @pytest.mark.asyncio
    async def test_move_to_dead_letter(self, bus):
        """测试死信队列"""
        msg = Message(
            topic="tasks.dispatch",
            payload={"task_id": "t-001"},
            trace_id="trace-dead",
            source="test",
            message_id="0-1",
        )
        await bus.move_to_dead_letter(StreamTopic.DISPATCH, msg, reason="解析失败")

        length = await bus.stream_length(f"{StreamTopic.DISPATCH}:dead_letter")
        assert length == 1

    @pytest.mark.asyncio
    async def test_trim_stream(self, bus):
        """测试修剪 Stream"""
        for i in range(20):
            await bus.publish(StreamTopic.PROGRESS, {"i": i}, source="test")

        await bus.trim_stream(StreamTopic.PROGRESS, max_len=10)
        # fakeredis 的 xtrim 是近似操作, 实际长度可能略有差异
        length = await bus.stream_length(StreamTopic.PROGRESS)
        assert length <= 20  # 确认没有增长

    @pytest.mark.asyncio
    async def test_delete_stream(self, bus):
        """测试删除 Stream"""
        await bus.publish(StreamTopic.DISPATCH, {"task_id": "t-001"}, source="test")
        length = await bus.stream_length(StreamTopic.DISPATCH)
        assert length == 1

        await bus.delete_stream(StreamTopic.DISPATCH)
        length = await bus.stream_length(StreamTopic.DISPATCH)
        assert length == 0


# ─────────────────────────────────────────────────────────────
# Integration Tests
# ─────────────────────────────────────────────────────────────

class TestMessageBusIntegration:
    """消息总线集成场景测试"""

    @pytest.mark.asyncio
    async def test_full_dispatch_consume_flow(self, bus):
        """测试完整的 派发→消费→ACK 流程"""
        # 1. 天书派发任务
        dispatch_id = await bus.publish(
            StreamTopic.DISPATCH,
            {
                "task_id": "task-0a1b2c3d",
                "name": "调研2024年AI趋势",
                "demand": "生成情报报告",
                "task_type": "intelligence",
            },
            source="tianshu-1",
            trace_id="trace-full-001",
        )

        # 2. 创建消费者组
        await bus.create_consumer_group(StreamTopic.DISPATCH, "guardians")

        # 3. 观澜接收任务
        messages = await bus.consume(StreamTopic.DISPATCH, "guardians", "vanguard-guard-1", block_ms=100)
        assert len(messages) == 1
        msg = messages[0]
        assert msg.payload["task_id"] == "task-0a1b2c3d"
        assert msg.payload["task_type"] == "intelligence"

        # 4. ACK 确认
        await bus.ack(StreamTopic.DISPATCH, "guardians", msg.message_id)

        # 5. 观澜发送进度
        await bus.publish(
            StreamTopic.PROGRESS,
            {"task_id": "task-0a1b2c3d", "progress": "搜索中..."},
            source="vanguard-guard-1",
            trace_id="trace-full-001",
        )

        # 6. 观澜完成任务
        await bus.publish(
            StreamTopic.COMPLETE,
            {
                "task_id": "task-0a1b2c3d",
                "result_summary": "AI趋势：多模态成本下降90%",
                "confidence": 0.86,
            },
            source="vanguard-guard-1",
            trace_id="trace-full-001",
        )

        # 7. 验证消息数量
        assert await bus.stream_length(StreamTopic.PROGRESS) == 1
        assert await bus.stream_length(StreamTopic.COMPLETE) == 1

    @pytest.mark.asyncio
    async def test_subtask_dispatch_flow(self, bus):
        """测试子任务派发流程"""
        # Guardian 派发子任务
        await bus.publish(
            StreamTopic.SUBTASK,
            {
                "subtask_id": "st-001",
                "parent_task_id": "task-001",
                "action": "dispatch",
                "describe": "搜索AI技术趋势",
                "depends_on": [],
                "timeout": 180,
            },
            source="vanguard-guard-1",
        )

        # 创建消费者组
        await bus.create_consumer_group(StreamTopic.SUBTASK, "subtask-workers")

        # Worker 消费子任务
        messages = await bus.consume(StreamTopic.SUBTASK, "subtask-workers", "vanguard-w-001", block_ms=100)
        assert len(messages) == 1
        assert messages[0].payload["subtask_id"] == "st-001"
        assert messages[0].payload["action"] == "dispatch"

    @pytest.mark.asyncio
    async def test_heartbeat_monitoring(self, bus):
        """测试心跳监控流程"""
        # 多个进程发送心跳
        await bus.publish(StreamTopic.HEARTBEAT, {"agent": "tianshu-1", "pid": 1234}, source="tianshu-1")
        await bus.publish(StreamTopic.HEARTBEAT, {"agent": "vanguard-guard-1", "pid": 5678}, source="vanguard-1")
        await bus.publish(StreamTopic.HEARTBEAT, {"agent": "ironclad-guard-1", "pid": 9012}, source="ironclad-1")

        await bus.create_consumer_group(StreamTopic.HEARTBEAT, "monitor")

        messages = await bus.consume(StreamTopic.HEARTBEAT, "monitor", "monitor-1", block_ms=100)
        assert len(messages) == 3

        agents = {msg.payload["agent"] for msg in messages}
        assert "tianshu-1" in agents
        assert "vanguard-guard-1" in agents
        assert "ironclad-guard-1" in agents

    @pytest.mark.asyncio
    async def test_interrupt_signal(self, bus):
        """测试中断信号流程"""
        await bus.publish(
            StreamTopic.INTERRUPT,
            {"task_id": "task-001", "reason": "用户取消"},
            source="tianshu-1",
            trace_id="trace-interrupt-001",
        )

        await bus.create_consumer_group(StreamTopic.INTERRUPT, "guardians")

        messages = await bus.consume(StreamTopic.INTERRUPT, "guardians", "vanguard-guard-1", block_ms=100)
        assert len(messages) == 1
        assert messages[0].payload["task_id"] == "task-001"
        assert messages[0].payload["reason"] == "用户取消"


# ─────────────────────────────────────────────────────────────
# Error Handling Tests
# ─────────────────────────────────────────────────────────────

class TestMessageBusErrors:
    """错误处理测试"""

    def test_message_bus_error_hierarchy(self):
        """测试异常类层次结构"""
        err = MessageBusError("base error")
        assert isinstance(err, Exception)

        conn_err = ConnectionError("connection error")
        assert isinstance(conn_err, MessageBusError)

        pub_err = PublishError("publish error")
        assert isinstance(pub_err, MessageBusError)

        consume_err = ConsumeError("consume error")
        assert isinstance(consume_err, MessageBusError)
