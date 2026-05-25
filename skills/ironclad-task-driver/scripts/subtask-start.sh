#!/bin/bash
# 执戈子任务启动脚本
# 输入：${task_path} - 任务文件路径, ${subtask_id} - 子任务 ID
# 输出：子任务 session

set -e

# 1. 获取子任务信息
subtask=$(jq -r ".agents[0].subtasks[] | select(.id==\"${subtask_id}\")" "${task_path}")
describe=$(echo "$subtask" | jq -r '.describe')
demand=$(echo "$subtask" | jq -r '.demand')
timeout=$(echo "$subtask" | jq -r '.timeout')

# 2. 启动子任务（sessions_spawn）
result=$(sessions_spawn --mode="run" --describe="${describe}" --demand="${demand}" --timeout=$((timeout * 60)))
runId=$(echo "$result" | jq -r '.runId')
childSessionKey=$(echo "$result" | jq -r '.childSessionKey')

# 3. 更新子任务信息
jq "(.agents[0].subtasks[] | select(.id==\"${subtask_id}\")) |= . + {\"runId\": \"${runId}\", \"session\": \"${childSessionKey}\", \"status\": \"运行中\"}" "${task_path}" > "${task_path}.tmp" && mv "${task_path}.tmp" "${task_path}"

# 4. 输出结果
echo "✅ 子任务 ${subtask_id} 已启动"
echo "   runId: ${runId}"
echo "   session: ${childSessionKey}"
