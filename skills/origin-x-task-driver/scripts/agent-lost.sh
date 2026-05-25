#!/bin/bash
# Agent 失联处理脚本
# 输入：${agent_id} - Agent ID, ${last_heartbeat} - 最后心跳时间
# 输出：失联处理结果报告

set -e

# 1. 获取失联 Agent 信息
heartbeat_ago=$(( ($(date +%s) - $(date -d "${last_heartbeat}" +%s)) / 60 ))

# 2. 查询该 Agent 负责的所有运行中任务
running_tasks=$(sqlite3 $SANHE_HOME/tasks.db "SELECT id, name, path FROM tasks WHERE runner='${agent_id}' AND status IN ('安排中', '运行中', '重发中');")

# 3. 遍历每个任务，执行停止子任务规则
task_count=0
while IFS='|' read -r task_id task_name task_path; do
    echo "⚠️ Agent ${agent_id} 失联，停止任务 ${task_name}..."
    bash $SANHE_HOME/agents/origin-x/workspace/scripts/task-stop.sh "${task_path}"
    ((task_count++))
done <<< "$running_tasks"

# 4. 报告主上
echo "⚠️ Agent ${agent_id} 失联超过${heartbeat_ago}分钟，已停止其所有任务 (${task_count}个)"

# 5. 尝试重启 Agent（如果配置允许）
if [ "${AUTO_RESTART_AGENT}" = "true" ]; then
    echo "🔄 尝试重启 Agent ${agent_id}..."
    openclaw agents restart "${agent_id}"
    sleep 30
    
    # 检查 Agent 是否恢复
    if [ -f $SANHE_HOME/agents_status.json ]; then
        new_heartbeat=$(jq -r '.[] | select(.agent=="'${agent_id}'") | .datetime' $SANHE_HOME/agents_status.json)
        if [ -n "$new_heartbeat" ]; then
            echo "✅ Agent ${agent_id} 已恢复"
            echo "✅ Agent ${agent_id} 已自动重启并恢复"
        fi
    fi
fi
