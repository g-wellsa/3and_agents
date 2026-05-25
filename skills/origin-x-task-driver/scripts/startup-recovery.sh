#!/bin/bash
# 启动时自检与任务恢复脚本
# 输入：无
# 输出：自检与恢复结果报告

set -e

# 1. 扫描 tasks.db 中所有"运行中"状态的任务
echo "📋 扫描未完成任务..."
running_tasks=$(sqlite3 $SANHE_HOME/tasks.db "SELECT id, name, runner, status, path, modified_at, expired_at FROM tasks WHERE status IN ('安排中', '运行中', '重发中');")

# 2. 统计任务数量
task_count=$(echo "$running_tasks" | grep -c '^' || echo "0")
echo "发现${task_count}个未完成任务"

# 3. 遍历每个任务，根据中断时长决定恢复策略
while IFS='|' read -r task_id task_name runner status task_path modified_at expired_at; do
    # 跳过空行
    [ -z "$task_id" ] && continue
    
    # 计算中断时长（分钟）
    interrupted_ago=$(( ($(date +%s) - $(date -d "${modified_at}" +%s)) / 60 ))
    
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "任务：${task_name}"
    echo "执行者：${runner}"
    echo "中断时长：${interrupted_ago}分钟"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    
    # 策略 1：中断 < 5 分钟 → 尝试联系 Agent 确认是否还在执行
    if [ "$interrupted_ago" -lt 5 ]; then
        echo "ℹ️ 中断<5 分钟，尝试联系${runner}确认..."
        sessions_send --label "${runner}" --message "【任务确认 -${task_path}】系统重启，请确认任务是否仍在执行"
        
        # 等待 30 秒确认
        sleep 30
        
        # 检查任务状态是否已更新
        new_status=$(jq -r '.status' "${task_path}" 2>/dev/null || echo "文件不存在")
        if [ "$new_status" = "运行中" ]; then
            echo "✅ ${runner} 确认任务仍在执行，继续保持"
        else
            echo "⚠️ ${runner} 未响应，标记为重发中"
            jq '.status = "重发中" | .modified_at = "'$(date '+%Y-%m-%d %H:%M:%S')'"' "${task_path}"
            bash $SANHE_HOME/agents/origin-x/workspace/scripts/task-retry.sh "${task_path}"
        fi
        
    # 策略 2：中断 5-30 分钟 → 直接重发（重新开始）
    elif [ "$interrupted_ago" -lt 30 ]; then
        echo "⚠️ 中断 5-30 分钟，直接重发（重新开始）..."
        jq '.status = "重发中" | .modified_at = "'$(date '+%Y-%m-%d %H:%M:%S')'"' "${task_path}"
        bash $SANHE_HOME/agents/origin-x/workspace/scripts/task-retry.sh "${task_path}"
        
    # 策略 3：中断 > 30 分钟 → 标记为中断中，报告主上
    else
        echo "❌ 中断>30 分钟，标记为中断中，等待主上指示..."
        jq '.status = "中断中" | .modified_at = "'$(date '+%Y-%m-%d %H:%M:%S')'"' "${task_path}"
        sqlite3 $SANHE_HOME/tasks.db "UPDATE tasks SET status='中断中', updateAt=datetime('now') WHERE id='${task_id}';"
        echo "报告主上\"任务 '${task_name}' 中断超过 30 分钟（${interrupted_ago}分钟），已标记为中断中，请指示是否重试\""
    fi
done <<< "$running_tasks"

# 4. 汇总报告主上
echo ""
echo "========================================"
echo "       启动时自检完成"
echo "========================================"
echo "报告主上\"【天书启动自检完成】共发现${task_count}个未完成任务，已按中断时长分类处理\""
