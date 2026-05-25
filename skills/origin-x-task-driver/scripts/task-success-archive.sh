#!/bin/bash
# 任务成功归档脚本
# 输入：${task_path} - 任务文件路径
# 输出：归档结果报告

set -e

# 1. 获取任务信息
task_name=$(jq -r '.name' "${task_path}")
timestamp=$(date '+%Y%m%d_%H%M%S')

# 2. 将任务内容进行成功总结论证
echo "📝 生成成功总结..."
success_summary=$(cat << EOF
# 任务成功总结 - ${task_name}

## 任务信息
- 任务 ID: $(jq -r '.id' "${task_path}")
- 任务名称：${task_name}
- 创建时间：$(jq -r '.created_at' "${task_path}")
- 完成时间：$(date '+%Y-%m-%d %H:%M:%S')

## 执行结果
$(jq -r '.agents[].results[]? // empty' "${task_path}" | head -10)

## 交付物
$(jq -r '.agents[].subtasks[] | select(.status=="已完成") | "- " + .describe' "${task_path}" | head -10)

## 经验总结
任务执行顺利，所有子任务均已完成，交付物已保存。
EOF
)

# 3. 归档至 $SANHE_HOME/tasks/success/{name}-{timestamp}.md
mkdir -p $SANHE_HOME/tasks/success
echo "$success_summary" > $SANHE_HOME/tasks/success/${task_name}-${timestamp}.md
echo "✅ 已归档至：$SANHE_HOME/tasks/success/${task_name}-${timestamp}.md"

# 4. 修改任务 JSON 中 status="已归档", modified_at=系统时间
jq '.status = "已归档" | .modified_at = "'$(date '+%Y-%m-%d %H:%M:%S')'"' "${task_path}" > "${task_path}.tmp" && mv "${task_path}.tmp" "${task_path}"

# 5. 更新任务状态
task_id=$(jq -r '.id' "${task_path}")
sqlite3 $SANHE_HOME/tasks.db "UPDATE tasks SET status='已归档', updateAt=datetime('now') WHERE id='${task_id}';"

echo "✅ 任务 '${task_name}' 已成功归档"
