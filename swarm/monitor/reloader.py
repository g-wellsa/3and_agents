"""
ConfigHotReloader — 配置热重载广播
TaskPool/MonitorFlow 复用同一 MonitorConfig 对象
"""

from __future__ import annotations

import asyncio
import logging
from typing import Callable, Awaitable

logger = logging.getLogger(__name__)


class ConfigHotReloader:
    """
    配置热重载器
    运行时检测硬件变化，广播新参数给 TaskPool/MonitorFlow
    """

    def __init__(self):
        self._listeners: list[Callable] = []

    def register(self, callback: Callable):
        """注册配置变更回调"""
        self._listeners.append(callback)

    async def broadcast(self, config: dict):
        """广播新配置给所有监听者"""
        logger.info(f"Configuration hot reload: {config}")
        for cb in self._listeners:
            try:
                result = cb(config)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as e:
                logger.error(f"Config callback error: {e}")
