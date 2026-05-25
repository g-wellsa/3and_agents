"""
三和 3And - Redis Streams 异步消息总线
解耦 Origin-X 与 Guardian，支持消费组、持久化、死信重试
"""

from __future__ import annotations

import json
import time
import uuid
import asyncio
import logging
from dataclasses import dataclass, field, asdict
from typing import Any, Callable, Awaitable, Optional
from enum import Enum

import redis.asyncio as aioredis

logger = logging.getLogger(__name__)


class MessageBusError(Exception):
    """消息总线基础异常"""
    pass


class ConnectionError(MessageBusError):
    """连接错误"""
    pass


class PublishError(MessageBusError):
    """发布消息失败"""
    pass


class ConsumeError(MessageBusError):
    """消费消息失败"""
    pass


# ─────────────────────────────────────────────────────────────
# Stream 主题定义 (D03)
# ─────────────────────────────────────────────────────────────

class StreamTopic(str, Enum):
    """所有 Redis Streams 主题"""
    DISPATCH = "tasks.dispatch"       # 天书 → Guardian: 派发主任务
    ACK = "tasks.ack"                 # Guardian → 天书: 接收确认
    PROGRESS = "tasks.progress"       # Guardian/Worker → 天书: 实时进度
    COMPLETE = "tasks.complete"       # Guardian → 天书: 任务完成
    FAILED = "tasks.failed"           # Guardian → 天书: 失败归档
    SUBTASK = "tasks.subtask"         # Guardian → Worker: 子任务派发
    INTERRUPT = "tasks.interrupt"     # 天书/用户 → Guardian: 强制中断
    HEARTBEAT = "agents.heartbeat"    # 所有进程 → Monitor: 心跳保活


# ─────────────────────────────────────────────────────────────
# 消息结构
# ─────────────────────────────────────────────────────────────

@dataclass
class Message:
    """消息总线消息"""
    topic: str
    payload: dict
    trace_id: str = ""
    source: str = ""
    message_id: str = ""       # Redis Stream 消息 ID (XADD 返回)
    timestamp: float = 0.0

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = time.time()
        if not self.trace_id:
            self.trace_id = f"trace-{uuid.uuid4().hex[:8]}"
        if not self.source:
            self.source = "unknown"

    def to_dict(self) -> dict:
        """序列化为 Redis Stream 字段"""
        return {
            "trace_id": self.trace_id,
            "topic": self.topic,
            "timestamp": str(self.timestamp),
            "source": self.source,
            "payload": json.dumps(self.payload, ensure_ascii=False),
        }

    @classmethod
    def from_dict(cls, data: dict, message_id: str = "") -> "Message":
        """从 Redis Stream 字段反序列化"""
        payload_str = data.get("payload", "{}")
        try:
            payload = json.loads(payload_str)
        except json.JSONDecodeError:
            payload = {"raw": payload_str}

        return cls(
            trace_id=data.get("trace_id", ""),
            topic=data.get("topic", ""),
            timestamp=float(data.get("timestamp", 0)),
            source=data.get("source", ""),
            message_id=message_id,
            payload=payload,
        )


# ─────────────────────────────────────────────────────────────
# MessageBus 客户端
# ─────────────────────────────────────────────────────────────

class MessageBus:
    """
    Redis Streams 消息总线客户端

    用法:
        bus = MessageBus(redis_url="redis://localhost:6379")
        await bus.connect()

        # 发布消息
        await bus.publish(StreamTopic.DISPATCH, {
            "task_id": "task-001",
            "demand": "调研AI趋势"
        }, source="tianshu-1")

        # 消费消息 (消费者组模式)
        await bus.create_consumer_group(StreamTopic.DISPATCH, "guardians")
        messages = await bus.consume(StreamTopic.DISPATCH, "guardians", "worker-1")

        # ACK 确认
        await bus.ack(StreamTopic.DISPATCH, "guardians", message_id)

        # 断开
        await bus.close()
    """

    def __init__(
        self,
        redis_url: str = "redis://localhost:6379",
        max_retries: int = 3,
        retry_delay: float = 1.0,
    ):
        self.redis_url = redis_url
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self._redis: Optional[aioredis.Redis] = None
        self._connected = False

    async def connect(self):
        """连接 Redis"""
        for attempt in range(self.max_retries):
            try:
                self._redis = aioredis.from_url(
                    self.redis_url,
                    decode_responses=True,
                    encoding="utf-8",
                )
                await self._redis.ping()
                self._connected = True
                logger.info(f"MessageBus connected to {self.redis_url}")
                return
            except Exception as e:
                logger.warning(f"Redis connect attempt {attempt + 1} failed: {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(self.retry_delay * (attempt + 1))
        raise ConnectionError(f"Failed to connect to Redis after {self.max_retries} attempts")

    async def close(self):
        """关闭连接"""
        if self._redis:
            await self._redis.close()
            self._connected = False
            logger.info("MessageBus disconnected")

    @property
    def redis_client(self) -> Optional[aioredis.Redis]:
        """公开的 Redis 客户端 (替代直接访问 self._redis)"""
        return self._redis

    @property
    def is_connected(self) -> bool:
        return self._connected and self._redis is not None

    async def _ensure_connected(self):
        if not self.is_connected:
            await self.connect()

    # ── 发布消息 ──

    async def publish(
        self,
        topic: StreamTopic | str,
        payload: dict,
        source: str = "unknown",
        trace_id: str = "",
    ) -> str:
        """
        发布消息到指定 Stream

        返回: Redis Stream 消息 ID
        """
        await self._ensure_connected()

        msg = Message(
            topic=str(topic),
            payload=payload,
            source=source,
            trace_id=trace_id,
        )

        for attempt in range(self.max_retries):
            try:
                message_id = await self._redis.xadd(
                    str(topic),
                    msg.to_dict(),
                )
                msg.message_id = message_id
                logger.debug(f"Published to {topic}: {message_id}")
                return message_id
            except Exception as e:
                logger.warning(f"Publish attempt {attempt + 1} failed: {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(self.retry_delay * (attempt + 1))

        raise PublishError(f"Failed to publish to {topic} after {self.max_retries} attempts")

    # ── 消费者组 ──

    async def create_consumer_group(self, topic: StreamTopic | str, group_name: str):
        """创建消费者组 (幂等)"""
        await self._ensure_connected()
        try:
            await self._redis.xgroup_create(
                str(topic),
                group_name,
                id="0",
                mkstream=True,
            )
            logger.info(f"Consumer group '{group_name}' created for {topic}")
        except Exception as e:
            if "BUSYGROUP" in str(e):
                logger.debug(f"Consumer group '{group_name}' already exists for {topic}")
            else:
                raise

    async def delete_consumer_group(self, topic: StreamTopic | str, group_name: str):
        """删除消费者组"""
        await self._ensure_connected()
        try:
            await self._redis.xgroup_destroy(str(topic), group_name)
        except Exception as e:
            logger.warning(f"Failed to delete consumer group: {e}")

    # ── 消费消息 ──

    async def consume(
        self,
        topic: StreamTopic | str,
        group_name: str,
        consumer_name: str,
        count: int = 10,
        block_ms: int = 1000,
    ) -> list[Message]:
        """
        消费消息 (消费者组模式)

        返回: 消息列表
        """
        await self._ensure_connected()

        try:
            response = await self._redis.xreadgroup(
                group_name,
                consumer_name,
                {str(topic): ">"},
                count=count,
                block=block_ms,
            )

            if not response:
                return []

            messages = []
            for _stream, entries in response:
                for entry_id, fields in entries:
                    msg = Message.from_dict(fields, message_id=entry_id)
                    messages.append(msg)

            return messages
        except Exception as e:
            raise ConsumeError(f"Failed to consume from {topic}: {e}") from e

    # ── ACK 确认 ──

    async def ack(self, topic: StreamTopic | str, group_name: str, message_id: str):
        """ACK 确认消息"""
        await self._ensure_connected()
        await self._redis.xack(str(topic), group_name, message_id)

    # ── 查看 Stream 信息 ──

    async def stream_info(self, topic: StreamTopic | str) -> dict:
        """获取 Stream 信息 (长度、消费者组等)"""
        await self._ensure_connected()
        info = await self._redis.xinfo_stream(str(topic))
        return {
            "length": info.get("length", 0),
            "groups": info.get("groups", 0),
            "last_generated_id": info.get("last-generated-id", ""),
        }

    async def stream_length(self, topic: StreamTopic | str) -> int:
        """获取 Stream 长度"""
        await self._ensure_connected()
        return await self._redis.xlen(str(topic))

    # ── 死信队列 ──

    async def move_to_dead_letter(
        self,
        topic: StreamTopic | str,
        message: Message,
        reason: str = "",
    ):
        """移动消息到死信队列"""
        dead_letter_topic = f"{topic}:dead_letter"
        payload = {
            "original_topic": message.topic,
            "original_message_id": message.message_id,
            "original_payload": message.payload,
            "reason": reason,
            "moved_at": time.time(),
        }
        await self.publish(dead_letter_topic, payload, source="dead_letter_handler")
        logger.warning(f"Message {message.message_id} moved to dead letter: {reason}")

    # ── 清理 ──

    async def trim_stream(self, topic: StreamTopic | str, max_len: int = 10000):
        """修剪 Stream 长度 (防止无限增长)"""
        await self._ensure_connected()
        await self._redis.xtrim(str(topic), max_len, approximate=True)

    async def delete_stream(self, topic: StreamTopic | str):
        """删除整个 Stream (测试用)"""
        await self._ensure_connected()
        await self._redis.delete(str(topic))
        try:
            await self._redis.xgroup_destroy(str(topic), "guardians")
        except Exception:
            pass
        try:
            await self._redis.xgroup_destroy(str(topic), "subtask-workers")
        except Exception:
            pass
        try:
            await self._redis.xgroup_destroy(str(topic), "tianshu")
        except Exception:
            pass
        try:
            await self._redis.xgroup_destroy(str(topic), "monitor")
        except Exception:
            pass
