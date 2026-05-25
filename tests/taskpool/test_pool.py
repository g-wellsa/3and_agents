"""Tests for TaskPool — SQLite 任务存储"""

import pytest
import os
import tempfile
from swarm.taskpool.pool import TaskPool, TaskRecord


@pytest.fixture
def pool():
    """创建临时 TaskPool"""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    p = TaskPool(db_path=path)
    p.connect()
    yield p
    p.close()
    os.unlink(path)


class TestTaskPool:
    """TaskPool CRUD 测试"""

    def test_create_task(self, pool):
        task = TaskRecord(id="t-001", name="测试任务", task_type="intelligence", creator="user-001")
        pool.create_task(task)

        result = pool.get_task("t-001")
        assert result is not None
        assert result.name == "测试任务"
        assert result.task_type == "intelligence"
        assert result.status == "pending"

    def test_update_task(self, pool):
        task = TaskRecord(id="t-002", name="更新测试", creator="user-001")
        pool.create_task(task)

        pool.update_task("t-002", status="dispatched", dispatch_to="vanguard-s")
        result = pool.get_task("t-002")

        assert result.status == "dispatched"
        assert result.dispatch_to == "vanguard-s"

    def test_list_tasks(self, pool):
        for i in range(5):
            pool.create_task(TaskRecord(id=f"t-{i}", name=f"Task {i}", creator="test"))

        all_tasks = pool.list_tasks()
        assert len(all_tasks) == 5

        pending = pool.list_tasks(status="pending")
        assert len(pending) == 5

    def test_get_nonexistent_task(self, pool):
        assert pool.get_task("nonexistent") is None

    def test_record_events(self, pool):
        task = TaskRecord(id="t-003", name="事件测试", creator="test")
        pool.create_task(task)

        events = pool.get_events("t-003")
        assert len(events) == 1
        assert events[0]["event_type"] == "created"

    def test_task_defaults(self, pool):
        task = TaskRecord(id="t-004")
        pool.create_task(task)
        result = pool.get_task("t-004")
        assert result.priority == "B"
        assert result.status == "pending"
