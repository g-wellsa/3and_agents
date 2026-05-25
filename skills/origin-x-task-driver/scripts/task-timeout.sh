#!/bin/bash
# 任务超时处理脚本
# 输入：${task_path} - 任务文件路径, ${expired_at} - 截止时间
# 输出：超时处理结果报告

set -e

# 1. 获取任务信息
task_name=$(jq -r '.name' "${task_path}")
runner=$(jq -r '.runner' "${task_path}")
expired_at=$(jq -r '.expired_at' "${task_path}")
task_id=$(jq -r '.id' "${task_path}")

# 2. 检查任务是否已完成（可能刚完成但心跳检测到）
status=$(jq -r '.status' "${task_path}")
if [ "$status" = "已完成" ] || [ "$status" = "已归档" ] || [ "$status" = "已取消" ]; then
    echo "ℹ️ 任务 ${task_name} 已完成，跳过超时处理"
    exit 0
fi

# 3. 发送超时中断消息给 runner
sessions_send --label "${runner}" --message "【任务超时中断 -${task_path}】截止时间已过 (${expired_at})，请立即停止并上报"

# 4. 等待 10 秒确认
sleep 10

# 5. 检查任务状态是否已更新
status=$(jq -r '.status' "${task_path}")
if [ "$status" = "已取消" ] || [ "$status" = "中断中" ]; then
    echo "✅ 任务 ${task_name} 已响应超时中断"
else
    echo "⚠️ 任务 ${task_name} 未响应超时中断，强制标记为中断中"
    jq '.status = "中断中" | .modified_at = "'$(date '+%Y-%m-%d %H:%M:%S')'"' "${task_path}" > "${task_path}.tmp" && mv "${task_path}.tmp" "${task_path}"
    sqlite3 $SANHE_HOME/tasks.db "UPDATE tasks SET status='中断中', updateAt=datetime('now') WHERE id='${task_id}';"
fi

# 6. 报告主上
echo "⚠️ 任务 '${task_name}' 已超时 (截止时间：${expired_at})，已强制中断"
