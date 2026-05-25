"""
Swarm TaskPool — SQLite 任务存储 + 硬件自适应
统一字段模型 (D15)
"""

from __future__ import annotations

import sqlite3
import json
import time
import logging
from typing import Optional
from dataclasses import dataclass, asdict
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


@dataclass
class TaskRecord:
    """任务记录 (对应 SQLite tasks 表)"""
    id: str
    name: str = ""
    priority: str = "B"
    describe: str = ""
    demand: str = ""
    task_type: str = ""
    creator: str = ""
    dispatch_to: Optional[str] = None
    status: str = "pending"
    result_summary: Optional[str] = None
    confidence: Optional[float] = None
    quality_score: Optional[float] = None
    confidence_breakdown: Optional[str] = None
    quality_breakdown: Optional[str] = None
    result_detail: Optional[str] = None
    deliverables: Optional[str] = None
    error: Optional[str] = None
    created_at: str = ""
    dispatched_at: Optional[str] = None
    acked_at: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    expired_at: Optional[str] = None
    last_updated: str = ""
    metadata: str = "{}"

    def __post_init__(self):
        now = datetime.now(timezone.utc).isoformat()
        if not self.created_at:
            self.created_at = now
        if not self.last_updated:
            self.last_updated = now


class TaskPool:
    """
    SQLite 任务存储
    主数据持久化查询，子任务状态在 Redis 中
    """

    def __init__(self, db_path: str = "data/taskpool.db"):
        self.db_path = db_path
        self._conn: Optional[sqlite3.Connection] = None

    def connect(self):
        """连接 SQLite 并建表 (幂等)"""
        import os
        os.makedirs(os.path.dirname(self.db_path) if os.path.dirname(self.db_path) else ".", exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._create_tables()
        logger.info(f"TaskPool connected to {self.db_path}")

    def _create_tables(self):
        """创建表结构 (D15 统一字段模型)"""
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                name TEXT DEFAULT '',
                priority TEXT DEFAULT 'B',
                describe TEXT DEFAULT '',
                demand TEXT DEFAULT '',
                task_type TEXT DEFAULT '',
                creator TEXT DEFAULT '',
                dispatch_to TEXT,
                status TEXT DEFAULT 'pending',
                result_summary TEXT,
                confidence REAL,
                quality_score REAL,
                confidence_breakdown TEXT,
                quality_breakdown TEXT,
                result_detail TEXT,
                deliverables TEXT,
                error TEXT,
                created_at TEXT,
                dispatched_at TEXT,
                acked_at TEXT,
                started_at TEXT,
                completed_at TEXT,
                expired_at TEXT,
                last_updated TEXT,
                metadata TEXT DEFAULT '{}'
            );

            CREATE TABLE IF NOT EXISTS task_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                details TEXT DEFAULT '{}',
                created_at TEXT NOT NULL,
                FOREIGN KEY (task_id) REFERENCES tasks(id)
            );

            CREATE INDEX IF NOT EXISTS idx_task_events_task_id
                ON task_events(task_id);
            CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
            CREATE INDEX IF NOT EXISTS idx_tasks_type ON tasks(task_type);
        """)
        self._conn.commit()

    def create_task(self, task: TaskRecord) -> str:
        """创建任务"""
        self._conn.execute(
            """INSERT INTO tasks (id, name, priority, describe, demand, task_type,
               creator, dispatch_to, status, created_at, last_updated, metadata)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (task.id, task.name, task.priority, task.describe, task.demand,
             task.task_type, task.creator, task.dispatch_to, task.status,
             task.created_at, task.last_updated, task.metadata),
        )
        self._record_event(task.id, "created", {"name": task.name, "task_type": task.task_type})
        self._conn.commit()
        return task.id

    # SQLite tasks 表允许的列名白名单 — 防止 SQL 列名注入
    _ALLOWED_COLUMNS = {
        "name", "priority", "describe", "demand", "task_type",
        "creator", "dispatch_to", "status", "result_summary",
        "confidence", "quality_score", "confidence_breakdown",
        "quality_breakdown", "result_detail", "deliverables", "error",
        "created_at", "dispatched_at", "acked_at", "started_at",
        "completed_at", "expired_at", "last_updated", "metadata",
    }

    def update_task(self, task_id: str, **kwargs) -> bool:
        """更新任务字段 (含列名白名单校验)"""
        if not kwargs:
            return False

        # 白名单校验，拒绝非法列名
        invalid = [k for k in kwargs if k not in self._ALLOWED_COLUMNS]
        if invalid:
            raise ValueError(f"Invalid task column(s): {invalid}")

        fields = ", ".join(f"{k} = ?" for k in kwargs)
        values = list(kwargs.values())
        values.append(datetime.now(timezone.utc).isoformat())
        values.append(task_id)

        self._conn.execute(
            f"UPDATE tasks SET {fields}, last_updated = ? WHERE id = ?",
            values,
        )
        self._record_event(task_id, "updated", kwargs)
        self._conn.commit()
        return True

    def get_task(self, task_id: str) -> Optional[TaskRecord]:
        """查询单个任务"""
        row = self._conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not row:
            return None
        return TaskRecord(**dict(row))

    def list_tasks(self, status: Optional[str] = None, limit: int = 50) -> list[TaskRecord]:
        """查询任务列表"""
        if status:
            rows = self._conn.execute(
                "SELECT * FROM tasks WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                (status, limit),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [TaskRecord(**dict(r)) for r in rows]

    def _record_event(self, task_id: str, event_type: str, details: dict):
        """记录任务事件"""
        self._conn.execute(
            "INSERT INTO task_events (task_id, event_type, details, created_at) VALUES (?, ?, ?, ?)",
            (task_id, event_type, json.dumps(details, ensure_ascii=False), datetime.now(timezone.utc).isoformat()),
        )

    def get_events(self, task_id: str) -> list[dict]:
        """查询任务事件历史"""
        rows = self._conn.execute(
            "SELECT * FROM task_events WHERE task_id = ? ORDER BY created_at ASC",
            (task_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def close(self):
        """关闭连接"""
        if self._conn:
            self._conn.close()
            logger.info("TaskPool disconnected")
