#!/bin/bash
# 任务状态查询脚本
# 输入：${task_name} - 任务名称
# 输出：任务状态报告

set -e

# 1. 从用户指令中提取任务名称
if [ -z "$1" ]; then
    echo "❌ 错误：未提供任务名称"
    exit 1
fi
task_name="$1"

# 2. SQL 查询任务基础信息（支持模糊匹配）
task_info=$(sqlite3 $SANHE_HOME/tasks.db "SELECT id, name, status, runner, priority, createAt, updateAt FROM tasks WHERE name LIKE '%${task_name}%' ORDER BY createAt DESC LIMIT 1;")

# 3. 检查任务是否存在
if [ -z "$task_info" ]; then
    echo "❌ 未找到任务 '${task_name}'"
    exit 1
fi

# 4. 解析任务信息
IFS='|' read -r task_id task_name status runner priority createAt updateAt <<< "$task_info"
task_path=$(sqlite3 $SANHE_HOME/tasks.db "SELECT path FROM tasks WHERE id='${task_id}';")

# 5. 读取任务 JSON 获取详细信息
if [ -f "$task_path" ]; then
    # 获取 retry 次数
    retry=$(jq -r '.retry' "${task_path}")
    expired_at=$(jq -r '.expired_at' "${task_path}")
    
    # 获取 agents 信息
    agents_info=$(jq -r '.agents[] | "\(.agent):\(.status)"' "${task_path}")
    
    # 计算子任务完成度
    total_subtasks=$(jq '[.agents[].subtasks | length] | add // 0' "${task_path}")
    completed_subtasks=$(jq '[.agents[].subtasks[] | select(.status=="已完成")] | length' "${task_path}")
    
    if [ "$total_subtasks" -gt 0 ]; then
        completion=$((completed_subtasks * 100 / total_subtasks))
    else
        completion="N/A"
    fi
    
    # 获取结果/错误信息
    results=$(jq -r '.agents[].results[]? // empty' "${task_path}" | head -3)
    errors=$(jq -r '.agents[].errors[]? // empty' "${task_path}" | head -3)
else
    task_path="未找到任务文件"
    retry="N/A"
    expired_at="N/A"
    agents_info="N/A"
    completion="N/A"
    results=""
    errors=""
fi

# 6. 输出标准化格式
cat << EOF
【任务状态查询 -${task_name}】
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📋 状态：${status}
👤 执行者：${runner}
🎯 优先级：${priority}
📊 完成度：${completion}%
🔢 子任务：${completed_subtasks}/${total_subtasks}
🔄 重试次数：${retry}
⏰ 创建时间：${createAt}
🔄 更新时间：${updateAt}
⏳ 截止时间：${expired_at}
📁 任务文件：${task_path}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
👥 Agents 状态：
${agents_info}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
EOF

# 7. 如有结果，显示摘要
if [ -n "$results" ]; then
    echo "✅ 执行结果摘要："
    echo "$results" | head -5
    echo ""
fi

# 8. 如有错误，显示警告
if [ -n "$errors" ]; then
    echo "⚠️ 错误/问题："
    echo "$errors" | head -5
    echo ""
fi

# 9. 如任务未完成，提供操作建议
case "$status" in
    "安排中"|"运行中"|"重发中")
        echo "💡 操作建议："
        echo "  - 取消任务：取消任务 ${task_name}"
        echo "  - 暂停任务：暂停任务 ${task_name}"
        echo "  - 查看详情：查看 ${task_path}"
        ;;
    "已完成"|"已归档")
        echo "💡 操作建议："
        echo "  - 查看结果：查看 ${task_path}"
        echo "  - 重新执行：重做任务 ${task_name}"
        ;;
    "中断中"|"验收失败")
        echo "💡 操作建议："
        echo "  - 重试任务：重试任务 ${task_name}"
        echo "  - 取消任务：取消任务 ${task_name}"
        echo "  - 查看错误：查看 ${task_path}"
        ;;
esac
