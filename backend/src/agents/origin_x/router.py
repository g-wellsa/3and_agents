"""
Origin-X Router — 天书路由协调器
整合 TaskRouter + 链式/并行路由逻辑
"""

import logging
from typing import Optional

from swarm.route_engine.router import TaskRouter, RouteResult

logger = logging.getLogger(__name__)


class OriginXRouter:
    """
    Origin-X 路由协调器
    封装 TaskRouter，添加链式/并行路由逻辑
    """

    def __init__(self, task_router: TaskRouter):
        self.task_router = task_router

    def route(self, request: str, demand: str = "") -> RouteResult:
        """路由请求"""
        return self.task_router.route(request, demand)
