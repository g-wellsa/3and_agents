"""Tests for MonitorFlow — 独立进程监控"""

import asyncio
import time
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from swarm.monitor.monitor import MonitorFlow
from swarm.monitor.reloader import ConfigHotReloader


class TestMonitorFlow:
    """MonitorFlow 单元测试"""

    @pytest.fixture
    def mock_bus(self):
        """模拟 MessageBus"""
        bus = MagicMock()
        bus.publish = AsyncMock()
        bus.consume = AsyncMock(return_value=[])
        bus.create_consumer_group = AsyncMock()
        bus.ack = AsyncMock()
        return bus

    @pytest.fixture
    def monitor(self, mock_bus):
        return MonitorFlow(
            message_bus=mock_bus,
            heartbeat_interval=5,
            ack_timeout=2,
            max_concurrent=10,
        )

    def test_init_defaults(self, monitor):
        assert monitor.heartbeat_interval == 5
        assert monitor.ack_timeout == 2
        assert monitor.max_concurrent == 10
        assert monitor._running is False
        assert monitor._last_heartbeats == {}

    @pytest.mark.asyncio
    async def test_check_heartbeats_empty(self, monitor):
        """无心跳消息时不触发超时"""
        await monitor._check_heartbeats()
        assert len(monitor._last_heartbeats) == 0

    @pytest.mark.asyncio
    async def test_check_heartbeats_records(self, monitor, mock_bus):
        """记录心跳时间戳"""
        mock_msg = MagicMock()
        mock_msg.payload = {"agent": "vanguard-s"}
        mock_msg.source = "unknown"
        mock_msg.message_id = "msg-001"
        mock_bus.consume = AsyncMock(return_value=[mock_msg])

        await monitor._check_heartbeats()
        assert "vanguard-s" in monitor._last_heartbeats

    @pytest.mark.asyncio
    async def test_timeout_publishes_interrupt(self, monitor, mock_bus):
        """心跳超时时发布 interrupt 事件"""
        # 模拟过期的心跳
        monitor._last_heartbeats["vanguard-s"] = time.time() - 100

        await monitor._check_heartbeats()

        # 验证 publish 被调用 — payload 是第2个位置参数
        assert mock_bus.publish.called
        call_args = mock_bus.publish.call_args
        payload = call_args[0][1]  # publish(topic, payload, ...) — 第2个位置参数
        assert payload["agent"] == "vanguard-s"
        assert payload["reason"] == "heartbeat_timeout"

    @pytest.mark.asyncio
    async def test_ack_messages(self, monitor, mock_bus):
        """消费消息后确认"""
        mock_msg = MagicMock()
        mock_msg.payload = {"agent": "ironclad"}
        mock_msg.source = "ironclad"
        mock_msg.message_id = "msg-002"
        mock_bus.consume = AsyncMock(return_value=[mock_msg])

        await monitor._check_heartbeats()
        mock_bus.ack.assert_called_once()

    def test_update_config(self, monitor):
        """配置热重载"""
        monitor.update_config(heartbeat_interval=30, ack_timeout=10, max_concurrent=5)
        assert monitor.heartbeat_interval == 30
        assert monitor.ack_timeout == 10
        assert monitor.max_concurrent == 5

    @pytest.mark.asyncio
    async def test_start_stop(self, monitor):
        """启动和停止"""
        async def quick_check():
            # 快速退出
            monitor._running = False

        with patch.object(monitor, '_check_heartbeats', new=quick_check):
            monitor._running = True
            await monitor._check_heartbeats()
            monitor._running = False

        await monitor.stop()
        assert monitor._running is False


class TestConfigHotReloader:
    """配置热重载测试"""

    @pytest.mark.asyncio
    async def test_register_and_broadcast(self):
        """注册回调并广播"""
        reloader = ConfigHotReloader()
        received = []

        def callback(cfg):
            received.append(cfg)

        reloader.register(callback)
        await reloader.broadcast({"max_concurrent": 5})

        assert len(received) == 1
        assert received[0]["max_concurrent"] == 5

    @pytest.mark.asyncio
    async def test_multiple_listeners(self):
        """多个监听者"""
        reloader = ConfigHotReloader()
        results = []
        reloader.register(lambda cfg: results.append(("a", cfg)))
        reloader.register(lambda cfg: results.append(("b", cfg)))

        await reloader.broadcast({"key": "value"})
        assert len(results) == 2
