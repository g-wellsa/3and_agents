"""
Worker Runner — 启动 Worker 进程 (完整版)

用法:
    python -m backend.src.worker.runner --id worker-1 --redis-url redis://localhost:6379
"""

from __future__ import annotations

import asyncio
import argparse
import logging
import sys
import os
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../..'))

from swarm.message_bus.bus import MessageBus, StreamTopic
from swarm.worker.executor import WorkerExecutor
from swarm.memory.engine import MemoryEngine

logger = logging.getLogger(__name__)


async def run_worker(
    worker_id: str,
    redis_url: str = "redis://localhost:6379",
    skills: list[str] = None,
    verbose: bool = False,
):
    """启动 Worker 进程"""
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # 连接消息总线
    bus = MessageBus(redis_url=redis_url)
    await bus.connect()
    logger.info(f"MessageBus connected: {redis_url}")

    # 记忆引擎 (用于 Worker 结果沉淀)
    memory_engine = MemoryEngine(redis_client=bus.redis_client)

    # Worker 执行器
    executor = WorkerExecutor(
        worker_id=worker_id,
        message_bus=bus,
        memory_engine=memory_engine,
    )

    # 注册消费者组
    await bus.create_consumer_group(StreamTopic.SUBTASK, "subtask-workers")

    # 发送启动心跳
    await bus.publish(
        StreamTopic.HEARTBEAT,
        {"worker_id": worker_id, "status": "started", "skills": skills or []},
        source=worker_id,
    )

    logger.info(f"Worker {worker_id} started, skills: {skills or 'default'}")

    try:
        while True:
            # 消费子任务
            messages = await bus.consume(
                StreamTopic.SUBTASK,
                "subtask-workers",
                worker_id,
                block_ms=2000,
            )

            for msg in messages:
                payload = msg.payload
                subtask_id = payload.get("subtask_id", "")
                demand = payload.get("demand", "")
                skill = payload.get("skill", "")

                logger.info(f"Worker {worker_id} received: {subtask_id} (skill={skill})")

                # 执行任务
                result = await executor.execute({
                    "subtask_id": subtask_id,
                    "demand": demand,
                    "skill": skill,
                })

                # 发布结果到 tasks.complete
                await bus.publish(
                    StreamTopic.COMPLETE,
                    {
                        "subtask_id": subtask_id,
                        "worker_id": worker_id,
                        "result_summary": result.get("result_summary", ""),
                        "confidence": result.get("confidence", 0.7),
                        "quality_score": result.get("quality_score", 70),
                        "deliverables": result.get("deliverables", []),
                        "completed_at": __import__("time").time(),
                    },
                    source=worker_id,
                    trace_id=subtask_id,
                )

                # 发布进度更新
                await bus.publish(
                    StreamTopic.PROGRESS,
                    {
                        "subtask_id": subtask_id,
                        "status": "completed",
                        "worker_id": worker_id,
                    },
                    source=worker_id,
                )

                logger.info(f"Worker {worker_id} completed: {subtask_id}")

            # 发送心跳
            await bus.publish(
                StreamTopic.HEARTBEAT,
                {"worker_id": worker_id, "status": "alive"},
                source=worker_id,
            )

    except asyncio.CancelledError:
        logger.info(f"Worker {worker_id} cancelled")
    except KeyboardInterrupt:
        logger.info(f"Worker {worker_id} shutdown signal")
    finally:
        await bus.publish(
            StreamTopic.HEARTBEAT,
            {"worker_id": worker_id, "status": "stopped"},
            source=worker_id,
        )
        await bus.close()
        logger.info(f"Worker {worker_id} stopped")


def main():
    parser = argparse.ArgumentParser(description="三和 3And Worker Process")
    parser.add_argument("--id", required=True, help="Worker ID")
    parser.add_argument("--redis-url", default="redis://localhost:6379")
    parser.add_argument("--skills", nargs="*", default=None)
    parser.add_argument("--verbose", action="store_true")

    args = parser.parse_args()

    asyncio.run(run_worker(
        worker_id=args.id,
        redis_url=args.redis_url,
        skills=args.skills,
        verbose=args.verbose,
    ))


if __name__ == "__main__":
    main()
