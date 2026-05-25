#!/bin/bash
# 任务失败归档脚本
# 输入：${task_path} - 任务文件路径
# 输出：归档结果报告

set -e

# 1. 获取任务信息
task_name=$(jq -r '.name' "${task_path}")
timestamp=$(date '+%Y%m%d_%H%M%S')

# 2. 将任务内容进行失败总结论证
echo "📝 生成失败总结..."
failure_summary=$(cat << EOF
# 任务失败总结 - ${task_name}

## 任务信息
- 任务 ID: $(jq -r '.id' "${task_path}")
- 任务名称：${task_name}
- 创建时间：$(jq -r '.created_at' "${task_path}")
- 失败时间：$(date '+%Y-%m-%d %H:%M:%S')

## 失败原因
$(jq -r '.agents[].errors[]? // empty' "${task_path}" | head -5)

## 已尝试方案
$(jq -r '.agents[].subtasks[] | select(.status=="已失败") | "- " + .describe + ": " + .result' "${task_path}" | head -5)

## 建议
请检查任务需求是否明确，资源是否充足，然后重试或取消任务。
EOF
)

# 3. 归档至 $SANHE_HOME/tasks/failed/{name}-{timestamp}.md
mkdir -p $SANHE_HOME/tasks/failed
echo "$failure_summary" > $SANHE_HOME/tasks/failed/${task_name}-${timestamp}.md
echo "✅ 已归档至：$SANHE_HOME/tasks/failed/${task_name}-${timestamp}.md"

# 4. 修改任务 JSON 中 status="已归档", modified_at=系统时间
jq '.status = "已归档" | .modified_at = "'$(date '+%Y-%m-%d %H:%M:%S')'"' "${task_path}" > "${task_path}.tmp" && mv "${task_path}.tmp" "${task_path}"

# 5. 更新任务状态
task_id=$(jq -r '.id' "${task_path}")
sqlite3 $SANHE_HOME/tasks.db "UPDATE tasks SET status='已归档', updateAt=datetime('now') WHERE id='${task_id}';"

echo "✅ 任务 '${task_name}' 已失败归档"
