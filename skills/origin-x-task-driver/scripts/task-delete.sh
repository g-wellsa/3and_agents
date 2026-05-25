#!/bin/bash
# 任务删除脚本
# 输入：${task_name} - 任务名称
# 输出：删除结果报告

set -e

# 1. 从用户指令中提取任务名称或路径
task_name="${1}"
if [ -z "$task_name" ]; then
    echo "❌ 错误：未提供任务名称"
    exit 1
fi

# 2. SQL 查询任务信息（支持模糊匹配）
task_info=$(sqlite3 $SANHE_HOME/tasks.db "SELECT id, name, status, runner, path FROM tasks WHERE name LIKE '%${task_name}%' ORDER BY createAt DESC LIMIT 1;")

# 3. 检查任务是否存在
if [ -z "$task_info" ]; then
    echo "❌ 未找到任务 '${task_name}'"
    exit 1
fi

# 4. 解析任务信息
IFS='|' read -r task_id task_name status runner task_path <<< "$task_info"

# 5. 检查任务是否正在执行，若是则先停止子任务
if echo "$status" | grep -qE "运行中 | 安排中 | 重发中"; then
    echo "⚠️ 任务正在执行 (${status})，先停止子任务..."
    # 发送取消消息给 runner
    sessions_send --label "${runner}" --message "【任务取消 -${task_path}】"
    # 等待 3 秒确认停止
    sleep 3
fi

# 6. 删除任务 JSON 文件
if [ -f "$task_path" ]; then
    rm -f "$task_path"
    echo "✅ 已删除任务文件：${task_path}"
else
    echo "⚠️ 任务文件不存在：${task_path}"
fi

# 7. 删除 tasks.db 记录
sqlite3 $SANHE_HOME/tasks.db "DELETE FROM tasks WHERE id='${task_id}';"
echo "✅ 已删除数据库记录：${task_id}"

# 8. 报告主上
echo "✅ 任务 '${task_name}' 已删除"
