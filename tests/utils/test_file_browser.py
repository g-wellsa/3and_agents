"""Tests for FileBrowser"""

import pytest
import os
import tempfile
import shutil
from swarm.utils.file_browser import FileBrowser, DeliverableFile


@pytest.fixture
def fb():
    with tempfile.TemporaryDirectory() as tmpdir:
        fb = FileBrowser(base_dir=tmpdir, public_base_url="https://example.com/outputs")
        yield fb


class TestFileBrowser:
    """文件浏览器测试"""

    def test_get_task_dir(self, fb):
        """获取任务目录"""
        task_dir = fb.get_task_dir("task-001")
        assert os.path.exists(task_dir)
        assert "task-001" in task_dir

    def test_get_file_path(self, fb):
        """获取文件路径"""
        path = fb.get_file_path("task-001", "report.md")
        assert "task-001" in path
        assert "report.md" in path

    def test_get_preview_url(self, fb):
        """获取预览 URL"""
        url = fb.get_preview_url("task-001", "report.html")
        assert "https://example.com/outputs/task-001/report.html" == url

    def test_get_download_url(self, fb):
        """获取下载 URL"""
        url = fb.get_download_url("task-001", "report.pdf")
        assert "?download=1" in url

    def test_create_deliverable(self, fb):
        """创建交付文件"""
        task_dir = fb.get_task_dir("task-001")
        with open(os.path.join(task_dir, "report.md"), "w") as f:
            f.write("# Report")

        d = fb.create_deliverable("task-001", "report.md", "text")
        assert d.name == "report.md"
        assert d.delivery_type == "text"
        assert d.size_bytes > 0

    def test_list_task_files(self, fb):
        """列出任务文件"""
        task_dir = fb.get_task_dir("task-001")
        for name in ["report.md", "chart.png", "index.html"]:
            with open(os.path.join(task_dir, name), "w") as f:
                f.write("content")

        files = fb.list_task_files("task-001")
        assert len(files) == 3
        types = {f.name: f.delivery_type for f in files}
        assert types["report.md"] == "text"
        assert types["chart.png"] == "image"
        assert types["index.html"] == "webpage"
