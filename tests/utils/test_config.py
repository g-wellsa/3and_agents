"""Tests for Config Loading"""

import pytest
import yaml
import tempfile
import os
from swarm.utils.config import load_config, load_agent_config, AgentConfig, _default_config


class TestConfig:
    """配置加载测试"""

    def test_default_config(self):
        """默认配置"""
        cfg = _default_config()
        assert "system" in cfg
        assert "agents" in cfg
        assert "task_types" in cfg

    def test_load_agent_config(self):
        """加载 Agent 从配置"""
        with tempfile.TemporaryDirectory() as tmpdir:
            # 创建 agent 目录
            agent_dir = os.path.join(tmpdir, "vanguard-s")
            os.makedirs(agent_dir)

            # 创建 soul.md
            with open(os.path.join(agent_dir, "soul.md"), "w") as f:
                f.write("# 观澜 - 情报专家\n\n角色定义内容...")
            # 创建 config.local.yaml
            with open(os.path.join(agent_dir, "config.local.yaml"), "w") as f:
                yaml.dump({"model": "gpt-4o", "tool_groups": ["web_search"]}, f)

            cfg = load_agent_config(tmpdir, "vanguard-s")
            assert cfg.soul_path is not None
            assert cfg.local_config_path is not None
            assert cfg.model == "gpt-4o"

    def test_load_agent_config_missing_files(self):
        """Agent 文件缺失时不报错"""
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg = load_agent_config(tmpdir, "nonexistent")
            assert cfg.agent_id == "nonexistent"
            assert cfg.soul_path is None
