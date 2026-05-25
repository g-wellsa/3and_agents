"""
MonitorFlow — 独立进程监控 (心跳/超时/中断/降级)
第二道防线：执行层超时未触发，MonitorFlow 检测停滞则发布 tasks.interrupt
"""

from __future__ import annotations

import asyncio
import time
import logging
from typing import Optional

from swarm.message_bus.bus import MessageBus, StreamTopic

logger = logging.getLogger(__name__)


class MonitorFlow:
    """
    独立监控进程
    职责：心跳检测、超时/停滞检测、告警、降级
    """

    def __init__(
        self,
        message_bus: MessageBus,
        heartbeat_interval: int = 60,
        ack_timeout: int = 30,
        max_concurrent: int = 10,
    ):
        self.bus = message_bus
        self.heartbeat_interval = heartbeat_interval
        self.ack_timeout = ack_timeout
        self.max_concurrent = max_concurrent
        self._running = False
        self._last_heartbeats: dict[str, float] = {}  # agent_id → timestamp

    async def start(self):
        """启动监控循环"""
        self._running = True
        logger.info(f"MonitorFlow started (heartbeat={self.heartbeat_interval}s, ack_timeout={self.ack_timeout}s)")
        await self.bus.create_consumer_group(StreamTopic.HEARTBEAT, "monitor")

        while self._running:
            try:
                await self._check_heartbeats()
                await asyncio.sleep(self.heartbeat_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Monitor loop error: {e}")
                await asyncio.sleep(5)

    async def stop(self):
        """停止监控"""
        self._running = False
        logger.info("MonitorFlow stopped")

    async def _check_heartbeats(self):
        """检查心跳消息"""
        messages = await self.bus.consume(
            StreamTopic.HEARTBEAT,
            "monitor",
            "monitor-1",
            block_ms=1000,
        )

        for msg in messages:
            agent_id = msg.payload.get("agent", msg.source)
            self._last_heartbeats[agent_id] = time.time()
            await self.bus.ack(StreamTopic.HEARTBEAT, "monitor", msg.message_id)

        # 检查超时
        now = time.time()
        for agent_id, last_ts in list(self._last_heartbeats.items()):
            if now - last_ts > self.heartbeat_interval * 2:
                logger.warning(f"Agent {agent_id} heartbeat TIMEOUT ({now - last_ts:.0f}s)")
                await self._handle_timeout(agent_id)

    async def _handle_timeout(self, agent_id: str):
        """处理代理超时 — 发布中断信号"""
        await self.bus.publish(
            StreamTopic.INTERRUPT,
            {"agent": agent_id, "reason": "heartbeat_timeout"},
            source="monitor",
        )

    def update_config(self, heartbeat_interval: int, ack_timeout: int, max_concurrent: int):
        """热重载配置"""
        self.heartbeat_interval = heartbeat_interval
        self.ack_timeout = ack_timeout
        self.max_concurrent = max_concurrent
        logger.info(f"MonitorFlow config updated: hb={heartbeat_interval}s, ack={ack_timeout}s")
