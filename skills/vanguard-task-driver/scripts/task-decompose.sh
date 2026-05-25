#!/bin/bash
# 观澜任务分解脚本
# 输入：${task_path} - 任务文件路径
# 输出：子任务列表

set -e

# 1. 读取任务描述和需求
describe=$(jq -r '.describe' "${task_path}")
demand=$(jq -r '.demand' "${task_path}")

# 2. 根据任务复杂度分解为多个子任务（最多 5 个）
# 简单任务：1-2 个子任务
# 中等任务：3-5 个子任务
# 复杂任务：5-8 个子任务

# 3. 生成子任务 JSON
subtasks=$(cat << EOF
[
  {
    "id": "st-001",
    "describe": "信息采集源确定",
    "demand": "确定 3-5 个权威信息来源",
    "timeout": 10,
    "session": "",
    "status": "待执行",
    "result": ""
  },
  {
    "id": "st-002",
    "describe": "信息采集执行",
    "demand": "从各来源采集近 7 天数据",
    "timeout": 20,
    "session": "",
    "status": "待执行",
    "result": ""
  },
  {
    "id": "st-003",
    "describe": "信息验证与交叉验证",
    "demand": "对采集信息进行置信度评估",
    "timeout": 15,
    "session": "",
    "status": "待执行",
    "result": ""
  }
]
EOF
)

# 4. 更新任务 JSON
jq ".agents[0].subtasks = ${subtasks}" "${task_path}" > "${task_path}.tmp" && mv "${task_path}.tmp" "${task_path}"

# 5. 输出子任务列表
echo "✅ 任务分解完成，共${subtasks_count}个子任务"
echo "$subtasks" | jq '.[] | "- " + .describe + " (timeout: " + (.timeout|tostring) + "分钟)"'
