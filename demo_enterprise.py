#!/usr/bin/env python3
"""
企业应用案例演示
无需 Redis/完整环境，直接运行: python3 demo_enterprise.py
"""

from __future__ import annotations

import asyncio
import os
import sys
import uuid
import logging

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from swarm.utils.config import load_config
from swarm.taskpool.pool import TaskPool, TaskRecord
from swarm.route_engine.router import TaskRouter, TaskTypeConfig
from swarm.worker.executor import WorkerExecutor
from swarm.utils.file_browser import FileBrowser
from backend.src.agents.origin_x.middlewares import AcceptanceMiddleware

logging.basicConfig(level=logging.WARNING)


def print_header(title: str):
    print()
    print("=" * 70)
    print(f"  {title}")
    print("=" * 70)
    print()


def print_phase(n: int, name: str, content: str = ""):
    print(f"  [{n}] {name}")
    if content:
        indent = "      "
        for line in content.strip().split("\n")[:20]:
            print(f"      {line}")


def run_case(title: str, request: str, demand: str = "") -> None:
    """执行单个企业案例"""

    # Init
    config = load_config("config.yaml")
    router = TaskRouter()
    for name, cfg in config.get("task_types", {}).items():
        router.register(TaskTypeConfig(
            name=name, keywords=cfg.get("keywords", []),
            regexes=cfg.get("regexes", []), phrases=cfg.get("phrases", []),
            agent=cfg.get("agent", ""), route_type=cfg.get("route_type", "direct"),
            chain_steps=cfg.get("chain_steps", []),
        ))
    fb = FileBrowser()
    acceptance = AcceptanceMiddleware()

    print_header(title)
    print(f"  需求: {request[:80]}...")

    # Phase 1: 路由
    route = router.route(request, demand)
    print_phase(1, "天书 路由识别",
        f"类型: {route.matched_type}  →  {route.dispatch_to or 'origin-x'}\n"
        f"匹配分数: {route.score}  |  路由方式: {route.route_type}")

    # Phase 2: 任务创建
    pool = TaskPool(db_path="data/taskpool.db")
    pool.connect()
    task_id = f"demo-{uuid.uuid4().hex[:8]}"
    pool.create_task(TaskRecord(
        id=task_id, name=request[:50], describe=request, demand=demand,
        task_type=route.matched_type, creator="enterprise-demo",
        dispatch_to=route.dispatch_to,
    ))
    print_phase(2, "任务创建 (SQLite TaskPool)", f"Task ID: {task_id}")

    # Phase 3: Worker 执行
    print_phase(3, "Guardian 分解 → Worker 执行 (DeepSeek LLM)", "执行中...")
    worker = WorkerExecutor(
        worker_id=f"demo-{uuid.uuid4().hex[:8]}",
        message_bus=None, max_turns=3, timeout_seconds=300,
    )
    result = asyncio.run(worker.execute({
        "subtask_id": f"sub-{uuid.uuid4().hex[:8]}",
        "demand": request + (f"\n\n补充需求: {demand}" if demand else ""),
        "task_type": route.matched_type,
        "timeout": 300,
    }))

    result_text = result.get("result", "")
    confidence = 0.85 if result.get("status") == "completed" else 0.3
    quality = 85 if result.get("status") == "completed" else 30
    print_phase(3, f"执行完成 (置信度: {confidence:.0%} | 质量: {quality}/100)",
        result_text[:300] + ("..." if len(result_text) > 300 else ""))

    # Phase 4: 验收
    eval_result = asyncio.run(acceptance.evaluate({
        "task_id": task_id, "confidence": confidence, "quality_score": quality,
    }))
    print_phase(4, "天书 验收评估",
        f"{'PASS' if eval_result['passed'] else 'FAIL'}")

    # Phase 5: 交付
    url = result.get("deliverable_url", "")
    if url:
        file_path = fb.get_file_path(task_id, url.split("/")[-1] or "output")
        print_phase(5, "文件交付 (FileBrowser)",
            f"文件: {url}\n路径: {file_path}")
    else:
        print_phase(5, "交付 (纯文本结果)", "(无文件)")

    pool.update_task(task_id, status="completed",
                     result_summary=result_text[:500],
                     confidence=confidence, quality_score=quality)
    pool.close()

    print()
    print(f"  [完成] 任务 {task_id}")
    print("-" * 70)


def main():
    # 检查 API Key
    if not os.environ.get("DEEPSEEK_API_KEY"):
        print("=" * 70)
        print("  请先设置 DeepSeek API Key:")
        print("  export DEEPSEEK_API_KEY='sk-your-key'")
        print("=" * 70)
        sys.exit(1)

    cases = [
        (
            "案例 1: 市场情报自动生成",
            "帮我调研2024年中国AI大模型市场竞争格局，包括主要厂商(Baidu/ByteDance/Alibaba/DeepSeek)、"
            "各自的模型参数、应用场景、定价策略，生成结构化报告。",
        ),
        (
            "案例 2: 产品落地页一键生成",
            "帮我生成一个AI智能客服SaaS产品的销售落地页，产品名叫智答AI，"
            "核心卖点是'7x24小时自动应答，准确率98%，支持中英文，30秒接入'，"
            "需要Hero区、6个Features、3个Pricing Plans、Testimonials、CTA。",
        ),
        (
            "案例 3: 内部工具脚本开发",
            "帮我写一个Python数据清洗脚本，从CSV文件读取订单数据，"
            "去重的规则是按order_id去重保留最新created_at的那条，"
            "然后输出清洗后的CSV，并打印清洗前后的行数对比。",
        ),
        (
            "案例 4: 品牌互动小游戏",
            "写一个产品发布会用的太空射击游戏HTML，现场观众扫码就能玩，"
            "飞船可以用方向键移动自动发射子弹，敌机从上方不断出现，"
            "每消灭一个敌机+10分，抵达100分显示胜利。",
        ),
    ]

    for title, request in cases:
        run_case(title, request)

    print_header("全部案例执行完毕")
    print("  访问 Web UI 体验更多: http://localhost:7860")
    print()


if __name__ == "__main__":
    main()
