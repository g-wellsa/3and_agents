"""Tests for Hardware Adaptive (D15)"""

import pytest
from unittest.mock import patch, MagicMock
from swarm.taskpool.hardware import HardwareAdaptive, HardwareTier, MonitorConfig


class TestHardwareAdaptive:
    """硬件自适应检测测试"""

    def test_detect_low_tier(self):
        """测试低配检测"""
        ha = HardwareAdaptive()
        with patch("psutil.cpu_count", return_value=2):
            with patch("psutil.virtual_memory") as mock_mem:
                mock_mem.return_value.total = 4 * 1024**3  # 4GB
                tier = ha.detect()
                assert tier == HardwareTier.LOW

    def test_detect_mid_tier(self):
        """测试中配检测"""
        ha = HardwareAdaptive()
        with patch("psutil.cpu_count", return_value=6):
            with patch("psutil.virtual_memory") as mock_mem:
                mock_mem.return_value.total = 12 * 1024**3  # 12GB
                tier = ha.detect()
                assert tier == HardwareTier.MID

    def test_detect_high_tier(self):
        """测试高配检测"""
        ha = HardwareAdaptive()
        with patch("psutil.cpu_count", return_value=16):
            with patch("psutil.virtual_memory") as mock_mem:
                mock_mem.return_value.total = 32 * 1024**3  # 32GB
                tier = ha.detect()
                assert tier == HardwareTier.HIGH

    def test_monitor_config_for_tier(self):
        """测试各档配置参数"""
        low_cfg = MonitorConfig.for_tier(HardwareTier.LOW)
        assert low_cfg.max_concurrent == 3
        assert low_cfg.heartbeat_interval == 90
        assert low_cfg.ack_timeout == 60

        mid_cfg = MonitorConfig.for_tier(HardwareTier.MID)
        assert mid_cfg.max_concurrent == 10

        high_cfg = MonitorConfig.for_tier(HardwareTier.HIGH)
        assert high_cfg.max_concurrent == 30

    def test_adjust_downgrade(self):
        """测试运行时降档"""
        ha = HardwareAdaptive()
        ha._tier = HardwareTier.HIGH
        ha._config = MonitorConfig.for_tier(HardwareTier.HIGH)

        # 第一次高负载
        ha.adjust(95, 90)
        assert ha._low_count == 1
        assert ha.tier == HardwareTier.HIGH  # 未到2次

        # 第二次高负载 → 降档到中配
        ha.adjust(95, 90)
        assert ha.tier == HardwareTier.MID  # 最低降到中配

    def test_adjust_no_change(self):
        """测试负载正常时不调整"""
        ha = HardwareAdaptive()
        ha._tier = HardwareTier.MID
        ha._config = MonitorConfig.for_tier(HardwareTier.MID)

        ha.adjust(50, 50)
        assert ha.tier == HardwareTier.MID
