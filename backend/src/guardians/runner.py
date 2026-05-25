"""
Guardian Runner — 启动 Guardian 进程 (完整版)

用法:
    python -m backend.src.guardians.runner --agent-id vanguard-s --redis-url redis://localhost:6379
"""

import asyncio
import argparse
import logging
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../..'))

from swarm.message_bus.bus import MessageBus
from swarm.guardians.guardian import GuardianProcess, GuardianConfig
from swarm.memory.engine import MemoryEngine
from swarm.summary.engine import SummaryEngine

logger = logging.getLogger(__name__)

# Guardian 默认配置
GUARDIAN_DEFAULTS = {
    "vanguard-s": {
        "skills": ["deep-research", "consulting-analysis", "multi-search-engine"],
        "max_workers": 5,
        "memory_scope": "vanguard",
    },
    "ironclad": {
        "skills": ["code_development", "image_processing", "web_development",
                   "audio_processing", "data_processing", "doc_processing"],
        "max_workers": 3,
        "memory_scope": "ironclad",
    },
}


async def run_guardian(
    agent_id: str,
    redis_url: str = "redis://localhost:6379",
    max_workers: int = None,
    skills: list = None,
    verbose: bool = False,
):
    """启动 Guardian 进程"""
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # 连接消息总线
    bus = MessageBus(redis_url=redis_url)
    await bus.connect()
    logger.info(f"MessageBus connected: {redis_url}")

    # 记忆引擎
    memory_engine = MemoryEngine(redis_client=bus.redis_client)

    # 摘要引擎
    summary_engine = SummaryEngine()

    # 构建配置
    defaults = GUARDIAN_DEFAULTS.get(agent_id, {})
    config = GuardianConfig(
        agent_id=agent_id,
        skills=skills or defaults.get("skills", []),
        max_workers=max_workers or defaults.get("max_workers", 5),
        memory_scope=defaults.get("memory_scope", agent_id),
    )

    # 创建 Guardian
    guardian = GuardianProcess(
        config=config,
        message_bus=bus,
        memory_engine=memory_engine,
        summary_engine=summary_engine,
    )

    logger.info(f"Guardian starting: {agent_id} (workers={config.max_workers})")

    try:
        await guardian.start()
    except asyncio.CancelledError:
        logger.info(f"Guardian {agent_id} cancelled")
    except KeyboardInterrupt:
        logger.info(f"Guardian {agent_id} shutdown signal")
    finally:
        await guardian.stop()
        await bus.close()
        logger.info(f"Guardian {agent_id} stopped")


def main():
    parser = argparse.ArgumentParser(description="三和 3And Guardians Runner")
    parser.add_argument("--agent-id", required=True, help="Agent ID (vanguard-s / ironclad)")
    parser.add_argument("--redis-url", default="redis://localhost:6379")
    parser.add_argument("--max-workers", type=int, default=None)
    parser.add_argument("--skills", nargs="*", default=None)
    parser.add_argument("--verbose", action="store_true")

    args = parser.parse_args()

    asyncio.run(run_guardian(
        agent_id=args.agent_id,
        redis_url=args.redis_url,
        max_workers=args.max_workers,
        skills=args.skills,
        verbose=args.verbose,
    ))


if __name__ == "__main__":
    main()
