"""
Origin-X (天书) Agent — 入口
基于 DeerFlow make_lead_agent 二次开发，13层中间件链
"""

from backend.src.agents.origin_x.factory import make_origin_x_agent
from backend.src.agents.origin_x.router import OriginXRouter

__all__ = ["make_origin_x_agent", "OriginXRouter"]
