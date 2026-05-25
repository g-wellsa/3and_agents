#!/bin/bash
# 任务失联处理脚本
# 输入：${task_path} - 任务文件路径
# 输出：失联处理结果报告

set -e

# 1. 获取任务信息
task_name=$(jq -r '.name' "${task_path}")
runner=$(jq -r '.runner' "${task_path}")
modified_at=$(jq -r '.modified_at' "${task_path}")
task_id=$(jq -r '.id' "${task_path}")

# 2. 计算失联时长（分钟）
modified_ago=$(( ($(date +%s) - $(date -d "${modified_at}" +%s)) / 60 ))
echo "⚠️ 任务 ${task_name} 已${modified_ago}分钟无音讯"

# 3. 发送查询消息给 runner
sessions_send --label "${runner}" --message "【任务状态查询 -${task_path}】任务已${modified_ago}分钟无更新，请上报当前进度"

# 4. 等待 3 分钟确认
sleep 180

# 5. 检查任务状态是否已更新
new_modified_at=$(jq -r '.modified_at' "${task_path}")
if [ "$new_modified_at" != "$modified_at" ]; then
    echo "✅ 任务 ${task_name} 已恢复音讯"
    exit 0
fi

# 6. 仍未响应，执行停止子任务规则
echo "⚠️ 任务 ${task_name} 仍未响应，执行停止子任务..."
bash $SANHE_HOME/agents/origin-x/workspace/scripts/task-stop.sh "${task_path}"

# 7. 报告主上
echo "⚠️ 任务 '${task_name}' 失联超过${modified_ago}分钟，已强制停止并等待处理"
