"""
Hardware Adaptive (D15) — 启动检测 + 运行时热重载
三档检测 (低/中/高) + 运行时动态调整
"""

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Optional

logger = logging.getLogger(__name__)


class HardwareTier(str, Enum):
    """硬件档位"""
    LOW = "low"       # CPU≤4核 OR 内存≤8GB
    MID = "mid"       # CPU≤8核 OR 内存≤16GB
    HIGH = "high"     # >8核 AND >16GB


@dataclass
class MonitorConfig:
    """监控配置 (TaskPool/MonitorFlow 共用)"""
    max_concurrent: int     # 最大并发
    heartbeat_interval: int # 心跳间隔 (秒)
    ack_timeout: int        # ACK 超时 (秒)

    @classmethod
    def for_tier(cls, tier: HardwareTier) -> "MonitorConfig":
        configs = {
            HardwareTier.LOW:  cls(max_concurrent=3,  heartbeat_interval=90, ack_timeout=60),
            HardwareTier.MID:  cls(max_concurrent=10, heartbeat_interval=60, ack_timeout=30),
            HardwareTier.HIGH: cls(max_concurrent=30, heartbeat_interval=30, ack_timeout=15),
        }
        return configs[tier]


class HardwareAdaptive:
    """
    硬件自适应检测器
    启动检测 CPU/内存分档，运行时动态调整
    """

    def __init__(self):
        self._tier: Optional[HardwareTier] = None
        self._config: Optional[MonitorConfig] = None
        self._low_count = 0  # 连续降档计数
        self._high_count = 0  # 连续升档计数

    def detect(self) -> HardwareTier:
        """启动时检测硬件档位"""
        try:
            import psutil
            cpu_count = psutil.cpu_count(logical=True) or 2
            memory_gb = (psutil.virtual_memory().total / (1024**3))

            if cpu_count > 8 and memory_gb > 16:
                self._tier = HardwareTier.HIGH
            elif cpu_count > 4 or memory_gb > 8:
                self._tier = HardwareTier.MID
            else:
                self._tier = HardwareTier.LOW
        except ImportError:
            logger.warning("psutil not installed, defaulting to MID tier")
            self._tier = HardwareTier.MID

        self._config = MonitorConfig.for_tier(self._tier)
        logger.info(f"Hardware detected: {self._tier.value} "
                     f"(concurrent={self._config.max_concurrent}, "
                     f"heartbeat={self._config.heartbeat_interval}s)")
        return self._tier

    @property
    def tier(self) -> HardwareTier:
        if self._tier is None:
            self.detect()
        return self._tier

    @property
    def config(self) -> MonitorConfig:
        if self._config is None:
            self.detect()
        return self._config

    def adjust(self, cpu_pct: float, memory_pct: float) -> MonitorConfig:
        """
        运行时动态调整 (每 5 分钟调用)
        降档条件: CPU>90% AND 内存>85%, 连续 2 次
        升档条件: CPU<50% AND 内存<60%, 连续 3 次
        """
        current_tier = self.tier

        # 降档检测
        if cpu_pct > 90 and memory_pct > 85:
            self._low_count += 1
            self._high_count = 0
            if self._low_count >= 2 and current_tier != HardwareTier.LOW:
                new_tier = HardwareTier.MID  # 最低降到中配
                self._downgrade(new_tier)
        else:
            self._low_count = 0

        # 升档检测
        if cpu_pct < 50 and memory_pct < 60:
            self._high_count += 1
            if self._high_count >= 3 and current_tier != HardwareTier.HIGH:
                if current_tier == HardwareTier.LOW:
                    self._upgrade(HardwareTier.MID)
                elif current_tier == HardwareTier.MID:
                    self._upgrade(HardwareTier.HIGH)
        else:
            self._high_count = 0

        return self._config

    def _downgrade(self, tier: HardwareTier):
        logger.warning(f"Hardware DOWN grade: {self._tier.value} → {tier.value}")
        self._tier = tier
        self._config = MonitorConfig.for_tier(tier)

    def _upgrade(self, tier: HardwareTier):
        logger.info(f"Hardware UP grade: {self._tier.value} → {tier.value}")
        self._tier = tier
        self._config = MonitorConfig.for_tier(tier)
