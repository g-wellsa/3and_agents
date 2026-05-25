#!/bin/bash
# 任务重发脚本
# 输入：${task_path} - 任务文件路径
# 输出：重发结果报告

set -e

# 1. 获取任务信息
task_id=$(jq -r '.id' "${task_path}")
runner=$(jq -r '.runner' "${task_path}")
retry=$(jq -r '.retry' "${task_path}")
runner_retry=$(jq -r ".agents_retry.${runner}" "${task_path}")

# 2. 检查 retry 次数
if [ "$runner_retry" -le 0 ] || [ "$retry" -le 0 ]; then
    # retry 耗尽→ 任务失败归档
    echo "❌ retry 耗尽，任务失败归档"
    bash $SANHE_HOME/agents/origin-x/workspace/scripts/task-fail-archive.sh "${task_path}"
    exit 0
fi

# 3. runner 独立 retry-=1, 任务级 retry-=1
runner_retry=$((runner_retry - 1))
retry=$((retry - 1))
status="重发中"
modified_at=$(date '+%Y-%m-%d %H:%M:%S')

# 4. 更新任务 JSON 中的 agents_retry
jq ".agents_retry.${runner} = ${runner_retry} | .retry = ${retry} | .modified_at = \"${modified_at}\"" "${task_path}" > "${task_path}.tmp" && mv "${task_path}.tmp" "${task_path}"

# 5. 派发消息
sessions_send --label "${runner}" --message "【任务重新派发 -${task_path}】"

# 6. 更新任务状态
sqlite3 $SANHE_HOME/tasks.db "UPDATE tasks SET status='${status}', updateAt=datetime('now') WHERE id='${task_id}';"

echo "✅ 任务已重发（retry: ${retry}, runner_retry: ${runner_retry}）"
