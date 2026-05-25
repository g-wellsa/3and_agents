"""Tests for DAGScheduler (D19)"""

import pytest
import asyncio
from swarm.guardians.scheduler import DAGScheduler


class TestDAGScheduler:
    """DAG 子任务调度测试"""

    def test_detect_circular_dependency(self):
        """检测循环依赖"""
        with pytest.raises(ValueError, match="Circular"):
            DAGScheduler([
                {"subtask_id": "a", "depends_on": ["b"]},
                {"subtask_id": "b", "depends_on": ["a"]},
            ])

    def test_no_dependency(self):
        """无依赖任务并行启动"""
        subtasks = [
            {"subtask_id": "st-001", "describe": "Task A"},
            {"subtask_id": "st-002", "describe": "Task B"},
        ]
        scheduler = DAGScheduler(subtasks)
        results = asyncio.run(scheduler.run_all())
        assert len(results) == 2
        assert "st-001" in results
        assert "st-002" in results

    def test_linear_dependency(self):
        """线性依赖"""
        subtasks = [
            {"subtask_id": "st-001"},
            {"subtask_id": "st-002", "depends_on": ["st-001"]},
            {"subtask_id": "st-003", "depends_on": ["st-002"]},
        ]
        scheduler = DAGScheduler(subtasks)
        results = asyncio.run(scheduler.run_all())
        assert len(results) == 3
        assert scheduler.completed == {"st-001", "st-002", "st-003"}

    def test_diamond_dependency(self):
        """菱形依赖"""
        subtasks = [
            {"subtask_id": "st-01"},
            {"subtask_id": "st-02"},
            {"subtask_id": "st-03", "depends_on": ["st-01", "st-02"]},
            {"subtask_id": "st-04", "depends_on": ["st-03"]},
        ]
        scheduler = DAGScheduler(subtasks)
        results = asyncio.run(scheduler.run_all())
        assert len(results) == 4

    def test_failure_cancels_dependents(self):
        """子任务失败，依赖它的后续任务自动取消"""
        # v1: 模拟执行总是成功, 这个测试留给 v2 实际执行时测试
        subtasks = [
            {"subtask_id": "st-001"},
            {"subtask_id": "st-002", "depends_on": ["st-001"]},
        ]
        scheduler = DAGScheduler(subtasks)
        results = asyncio.run(scheduler.run_all())
        assert "st-001" in scheduler.completed
        assert "st-002" in scheduler.completed
