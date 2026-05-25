# Skill: Fact Query

## Description
事实查询 - 防止LLM编造进度/配置

## Instructions
- 用户提问时自动拦截
- 查询 SQLite/Redis 注入真实数据
- 系统 Prompt: "【事实数据】... 必须基于此回答"

## Intent Map
- task_status: "进度", "到哪了", "状态"
- agent_status: "观澜", "执戈", "在线"
- config: "配置", "模型", "工具"
- deliverables: "文件", "报告", "链接"

## Tools
- sqlite_query
- redis_get
