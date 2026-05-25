"""
FileBrowser — 产出文件目录映射公网 URL (D13)
执戈产出文件写入 /mnt/user-data/outputs/{task_id}/
通过预设规则拼接公网 URL 注入 deliverables JSON
"""

from __future__ import annotations

import os
import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class DeliverableFile:
    """交付文件信息"""
    name: str
    delivery_type: str  # text | image | webpage | video | audio
    file_path: str
    preview_url: str
    download_url: str
    size_bytes: int = 0


class FileBrowser:
    """
    文件浏览器 — 目录映射公网 URL
    """

    def __init__(
        self,
        base_dir: str = "data/outputs",
        public_base_url: str = "https://filebrowser.example.com/outputs",
    ):
        self.base_dir = base_dir
        self.public_base_url = public_base_url.rstrip("/")

    @staticmethod
    def _sanitize(component: str) -> str:
        """防止路径穿越：只允许字母数字、连字符、下划线、点"""
        import re
        sanitized = re.sub(r'[^a-zA-Z0-9._\-]', '_', component)
        # 拒绝以 . 或 / 开头的组件 (防止 ../ 和隐藏文件)
        if sanitized.startswith('.') or sanitized.startswith('/'):
            sanitized = '_' + sanitized
        return sanitized or '_'

    def get_task_dir(self, task_id: str) -> str:
        """获取任务产出目录"""
        task_id = self._sanitize(task_id)
        task_dir = os.path.join(self.base_dir, task_id)
        os.makedirs(task_dir, exist_ok=True)
        return task_dir

    def get_file_path(self, task_id: str, filename: str) -> str:
        """获取文件本地路径"""
        task_dir = self.get_task_dir(task_id)
        filename = self._sanitize(filename)
        return os.path.join(task_dir, filename)

    def get_preview_url(self, task_id: str, filename: str) -> str:
        """获取预览 URL"""
        return f"{self.public_base_url}/{task_id}/{filename}"

    def get_download_url(self, task_id: str, filename: str) -> str:
        """获取下载 URL"""
        return f"{self.public_base_url}/{task_id}/{filename}?download=1"

    def create_deliverable(self, task_id: str, filename: str, delivery_type: str) -> DeliverableFile:
        """创建交付文件记录"""
        file_path = self.get_file_path(task_id, filename)
        size = 0
        if os.path.exists(file_path):
            size = os.path.getsize(file_path)

        return DeliverableFile(
            name=filename,
            delivery_type=delivery_type,
            file_path=file_path,
            preview_url=self.get_preview_url(task_id, filename),
            download_url=self.get_download_url(task_id, filename),
            size_bytes=size,
        )

    def list_task_files(self, task_id: str) -> list[DeliverableFile]:
        """列出任务所有产出文件"""
        task_dir = self.get_task_dir(task_id)
        if not os.path.exists(task_dir):
            return []

        files = []
        for f in os.listdir(task_dir):
            full_path = os.path.join(task_dir, f)
            if os.path.isfile(full_path):
                ext = os.path.splitext(f)[1].lower()
                type_map = {
                    ".html": "webpage", ".htm": "webpage",
                    ".png": "image", ".jpg": "image", ".jpeg": "image",
                    ".gif": "image", ".svg": "image", ".webp": "image",
                    ".md": "text", ".txt": "text", ".pdf": "text",
                    ".mp4": "video", ".avi": "video",
                    ".mp3": "audio", ".wav": "audio",
                }
                files.append(self.create_deliverable(task_id, f, type_map.get(ext, "text")))

        return files
