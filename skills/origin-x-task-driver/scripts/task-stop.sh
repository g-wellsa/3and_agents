#!/bin/bash
# 停止子任务脚本
# 输入：${task_path} - 任务文件路径
# 输出：停止结果报告

set -e

# 1. 获取任务的 runner
runner=$(jq -r '.runner' "${task_path}")
task_name=$(jq -r '.name' "${task_path}")

# 2. 发送取消消息给 runner（让 runner 自己停止子任务）
echo "📤 发送任务取消指令给 ${runner}..."
sessions_send --label "${runner}" --message "【任务取消 -${task_path}】"

# 3. 等待 runner 确认（轮询任务状态，最长等待 30 秒）
echo "⏳ 等待 ${runner} 确认取消..."
timeout=30
elapsed=0
while [ $elapsed -lt $timeout ]; do
    # 等待 3 秒
    sleep 3
    elapsed=$((elapsed + 3))
    
    # 读取任务状态
    status=$(jq -r '.status' "${task_path}" 2>/dev/null || echo "文件不存在")
    
    # 检查状态
    if [ "$status" = "已取消" ]; then
        echo "✅ ${runner} 已确认取消任务（耗时${elapsed}秒）"
        break
    elif [ "$status" = "文件不存在" ]; then
        echo "⚠️ 任务文件已被删除，确认取消成功"
        break
    fi
    
    # 最后一次循环时报告超时
    if [ $elapsed -ge $timeout ]; then
        echo "⚠️ 超时未确认（${timeout}秒），强制标记为已取消"
        jq '.status = "已取消" | .modified_at = "'$(date '+%Y-%m-%d %H:%M:%S')'"' "${task_path}" > "${task_path}.tmp" && mv "${task_path}.tmp" "${task_path}"
    fi
done

# 4. 更新 tasks.db
task_id=$(jq -r '.id' "${task_path}")
sqlite3 $SANHE_HOME/tasks.db "UPDATE tasks SET status='已取消', updateAt=datetime('now') WHERE id='${task_id}';"

# 5. 报告主上
if [ "$status" = "已取消" ] || [ "$status" = "文件不存在" ]; then
    echo "✅ 任务 '${task_name}' 已停止，${runner} 已确认"
else
    echo "⚠️ 任务 '${task_name}' 已发送取消指令，但 ${runner} 未确认（超时${timeout}秒）"
fi
