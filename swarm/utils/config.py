"""
配置加载器 — config.yaml + agents/{id}/config.local.yaml + soul.md
"""

from __future__ import annotations

import os
import yaml
import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class AgentConfig:
    """Agent 配置 (主从架构的从配置)"""
    agent_id: str = ""
    name: str = ""
    model: str = ""
    tool_groups: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    soul_path: Optional[str] = None
    local_config_path: Optional[str] = None


def load_config(config_path: str = "config.yaml") -> dict:
    """
    加载主配置文件
    返回: 解析后的配置字典
    """
    if not os.path.exists(config_path):
        logger.warning(f"Config file not found: {config_path}, using defaults")
        return _default_config()

    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or _default_config()


def load_agent_config(
    agents_dir: str,
    agent_id: str,
) -> AgentConfig:
    """
    加载 Agent 从配置
    agents/{agent_id}/config.local.yaml + soul.md
    """
    agent_dir = os.path.join(agents_dir, agent_id)
    config = AgentConfig(agent_id=agent_id)

    # 加载 soul.md
    soul_path = os.path.join(agent_dir, "soul.md")
    if os.path.exists(soul_path):
        config.soul_path = soul_path
        with open(soul_path, "r", encoding="utf-8") as f:
            config.name = f.read().split("\n")[0].strip().strip("#").strip()

    # 加载 config.local.yaml
    local_path = os.path.join(agent_dir, "config.local.yaml")
    if os.path.exists(local_path):
        config.local_config_path = local_path
        with open(local_path, "r", encoding="utf-8") as f:
            local_cfg = yaml.safe_load(f) or {}
            config.model = local_cfg.get("model", "")
            config.tool_groups = local_cfg.get("tool_groups", [])
            config.skills = local_cfg.get("skills", [])

    return config


def _default_config() -> dict:
    """默认配置"""
    return {
        "system": {
            "name": "sanhe",
            "version": "0.1.0",
        },
        "agents": {
            "origin-x": {"model": "gpt-4o", "max_turns": 50},
            "vanguard-s": {"model": "gpt-4o", "max_workers": 5},
            "ironclad": {"model": "gpt-4o", "max_workers": 5},
        },
        "redis": {"url": "redis://localhost:6379"},
        "database": {"path": "data/taskpool.db"},
        "monitor": {
            "heartbeat_interval": 60,
            "ack_timeout": 30,
        },
        "task_types": {
            "simple_qa": {"agent": "origin-x", "route_type": "direct"},
            "intelligence": {"agent": "vanguard-s", "route_type": "direct"},
            "web_development": {"agent": "ironclad", "route_type": "direct"},
            "research_then_web": {"route_type": "chain", "chain_steps": [
                {"agent": "vanguard-s", "task_type": "intelligence"},
                {"agent": "ironclad", "task_type": "web_development"},
            ]},
        },
    }
