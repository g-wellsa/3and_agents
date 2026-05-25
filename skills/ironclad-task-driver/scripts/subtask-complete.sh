#!/bin/bash
# 执戈子任务完成处理脚本
# 输入：${task_path} - 任务文件路径, ${subtask_id} - 子任务 ID, ${result} - 执行结果
# 输出：完成结果报告

set -e

# 1. 更新子任务状态和结果
jq "(.agents[0].subtasks[] | select(.id==\"${subtask_id}\")) |= . + {\"result\": \"${result}\", \"status\": \"已完成\"}" "${task_path}" > "${task_path}.tmp" && mv "${task_path}.tmp" "${task_path}"

# 2. 检查所有子任务是否完成
all_completed=$(jq '[.agents[0].subtasks[].status] | all(. == "已完成")' "${task_path}")

if [ "$all_completed" = "true" ]; then
    echo "✅ 所有子任务已完成，执行评估验收..."
    # 执行完成度评估
    bash $SANHE_HOME/agents/ironclad/workspace/scripts/assess-completion.sh "${task_path}"
else
    echo "ℹ️ 子任务 ${subtask_id} 已完成，等待其他子任务..."
fi
