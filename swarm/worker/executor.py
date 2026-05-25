"""
Worker 执行封装 — v2: 真实 LLM 调用
无状态，用完销毁。独立 Prompt，临时记忆
"""

from __future__ import annotations

import asyncio
import logging
import time
import os
import uuid
from typing import Optional

from swarm.message_bus.bus import MessageBus, StreamTopic
from swarm.toolkit.truncation import truncate_tool_output
from swarm.utils.file_browser import FileBrowser
from swarm.llm.factory import create_llm_client

logger = logging.getLogger(__name__)

# 按任务类型的 system prompt
WORKER_PROMPTS = {
    "game_development": (
        "你是顶级游戏开发者。生成一个可以在浏览器直接打开的 HTML5 游戏。\n"
        "要求：\n"
        "1. 使用 Canvas + JavaScript，完整的游戏循环\n"
        "2. 所有图形用代码绘制，不引用外部图片\n"
        "3. 包含标题界面、分数显示、操作说明(方向键移动+空格射击)、重新开始按钮\n"
        "4. 支持键盘和触屏操作\n"
        "5. 难度递进，越到后面敌人越多越快\n"
        "6. 游戏结束显示得分，可以重新开始\n"
        "7. 只输出完整HTML代码，以 <!DOCTYPE html> 开头，不要任何解释文字。"
    ),
    "web_development": (
        "你是顶级前端开发者。生成一个完整的响应式网页。\n"
        "要求：\n"
        "1. 用 HTML5 + 内嵌 CSS 实现，不引用外部 CDN\n"
        "2. 包含至少5个内容区块(Hero、Features、Pricing、Testimonials、CTA)\n"
        "3. 现代化的设计风格，合适的配色\n"
        "4. 响应式布局，适配移动端/平板/桌面\n"
        "5. 只输出完整HTML代码，以 <!DOCTYPE html> 开头，不要任何解释文字。"
    ),
    "code_development": (
        "你是顶级软件工程师。生成完整可运行的 Python 代码。\n"
        "要求：包含类型注解、错误处理、文档字符串。用 ```python``` 包裹代码。"
    ),
    "intelligence": (
        "你是资深行业分析师。生成一份结构化的研究报告。\n"
        "要求：使用 Markdown 格式，包含标题、概览、关键发现、数据表格、建议等章节。至少500字。"
    ),
    "simple_qa": (
        "用中文简洁准确地回答用户的问题。如果是知识性问题，提供清晰的定义和例子。"
    ),
}


class WorkerExecutor:
    """Worker 执行器 — v2 真实 LLM 驱动"""

    def __init__(
        self,
        worker_id: str,
        message_bus: Optional[MessageBus] = None,
        max_turns: int = 15,
        timeout_seconds: int = 300,
        memory_engine=None,
    ):
        self.worker_id = worker_id
        self.bus = message_bus
        self.max_turns = max_turns
        self.timeout_seconds = timeout_seconds
        self.memory_engine = memory_engine
        self._llm = None
        self._fb = FileBrowser()

    @property
    def llm(self):
        if self._llm is None:
            self._llm = create_llm_client(max_tokens=16384)
        return self._llm

    async def execute(self, subtask: dict) -> dict:
        subtask_id = subtask.get("subtask_id", "")
        timeout = subtask.get("timeout", self.timeout_seconds)
        try:
            result = await asyncio.wait_for(
                self._run_subtask(subtask), timeout=timeout,
            )
            return result
        except asyncio.TimeoutError:
            logger.error(f"Worker {self.worker_id} subtask {subtask_id} TIMEOUT after {timeout}s")
            return {"subtask_id": subtask_id, "status": "failed", "error": f"Timeout after {timeout}s"}
        except Exception as e:
            logger.error(f"Worker {self.worker_id} subtask {subtask_id} error: {e}")
            return {"subtask_id": subtask_id, "status": "failed", "error": str(e)}

    async def _run_subtask(self, subtask: dict) -> dict:
        subtask_id = subtask.get("subtask_id", "")
        demand = subtask.get("demand", "")
        task_type = subtask.get("task_type", "simple_qa")
        parent_task_id = subtask.get("task_id", "")

        # 获取 system prompt
        system_prompt = WORKER_PROMPTS.get(task_type, WORKER_PROMPTS["simple_qa"])

        # 推送进度
        if self.bus:
            await self._push_progress(parent_task_id, subtask_id, "running")

        result_content = ""
        for turn in range(self.max_turns):
            try:
                response = self.llm.invoke([
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": demand},
                ])
                result_content = response.content.strip()
                break
            except Exception as e:
                logger.warning(f"Worker {self.worker_id}: LLM turn {turn} failed: {e}")
                if turn >= 2:  # 重试最多3次
                    return {"subtask_id": subtask_id, "status": "failed", "error": str(e)}
                await asyncio.sleep(1)

        if not result_content:
            return {"subtask_id": subtask_id, "status": "failed", "error": "Exceeded max_turns"}

        # 生成文件交付
        deliverable_url = None
        if task_type in ("web_development", "game_development"):
            deliverable_url = self._save_html(parent_task_id or subtask_id, result_content)
        elif task_type in ("intelligence", "simple_qa"):
            deliverable_url = self._save_markdown(parent_task_id or subtask_id, result_content)
        elif task_type == "code_development":
            deliverable_url = self._save_code(parent_task_id or subtask_id, result_content)

        # 沉淀记忆
        if self.memory_engine:
            try:
                await self.memory_engine.store(
                    "worker_results", subtask_id,
                    {"result": result_content[:500], "completed_at": time.time()},
                )
            except Exception as e:
                logger.warning(f"Worker memory error: {e}")

        # 推送完成
        if self.bus:
            await self._push_progress(parent_task_id, subtask_id, "completed")

        return {
            "subtask_id": subtask_id,
            "status": "completed",
            "result": result_content[:2000],
            "deliverable_url": deliverable_url,
            "turns_used": turn + 1,
        }

    def _save_html(self, task_id: str, content: str) -> str:
        html = content
        if "```html" in content:
            html = content.split("```html")[1].split("```")[0].strip()
        elif "```" in content:
            parts = content.split("```")
            if len(parts) >= 2:
                html = parts[1].strip()
        os.makedirs(self._fb.get_task_dir(task_id), exist_ok=True)
        path = self._fb.get_file_path(task_id, "index.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        return f"outputs/{task_id}/index.html"

    def _save_markdown(self, task_id: str, content: str) -> str:
        os.makedirs(self._fb.get_task_dir(task_id), exist_ok=True)
        path = self._fb.get_file_path(task_id, "report.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"outputs/{task_id}/report.md"

    def _save_code(self, task_id: str, content: str) -> str:
        code = content
        if "```python" in content:
            code = content.split("```python")[1].split("```")[0].strip()
        elif "```" in content:
            parts = content.split("```")
            if len(parts) >= 2:
                code = parts[1].strip()
        os.makedirs(self._fb.get_task_dir(task_id), exist_ok=True)
        path = self._fb.get_file_path(task_id, "script.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(code)
        return f"outputs/{task_id}/script.py"

    async def _push_progress(self, task_id: str, subtask_id: str, status: str):
        if not self.bus or not task_id:
            return
        try:
            await self.bus.publish(
                StreamTopic.PROGRESS,
                {"task_id": task_id, "subtask_id": subtask_id, "status": status, "worker_id": self.worker_id},
                source=self.worker_id,
            )
        except Exception:
            pass

    def execute_with_tool(self, tool_name: str, tool_output: str) -> str:
        return truncate_tool_output(tool_name, tool_output)
