#!/bin/bash
# 执戈提交结果脚本
# 输入：${task_path} - 任务文件路径
# 输出：提交结果报告

set -e

task_name=$(jq -r '.name' "${task_path}")
task_id=$(jq -r '.id' "${task_path}")

# 1. 获取完成度和质量评分
completion=$(jq -r '.agents[0].completion // 0' "${task_path}")
quality_score=$(jq -r '.agents[0].quality_score // 0' "${task_path}")

# 2. 统计子任务完成情况
total=$(jq '[.agents[0].subtasks[]] | length' "${task_path}")
completed=$(jq '[.agents[0].subtasks[] | select(.status=="已完成")] | length' "${task_path}")

# 3. 获取交付物列表
deliverables=$(jq -r '.agents[0].subtasks[] | select(.status=="已完成") | .result' "${task_path}" 2>/dev/null | head -5)

# 4. 生成上报消息
message=$(cat << EOF
【执戈任务-${task_path} 已完成】
━━━━━━━━━━━━━━━━
✅ 状态：已完成
⏱️ 耗时：XX 分钟
📊 子任务：${completed}/${total} 完成
📈 完成度：${completion}%（对比主任务 demand）
📉 质量评分：${quality_score}分
📁 交付物：${completed}个

交付清单：
${deliverables}

📋 完整清单：https://www.jingbit.top:8080/${task_type}/${task_id}/manifest.json
📊 评估报告：综合评分 ${quality_score}分

请验收。
EOF
)

# 5. 上报天书
sessions_send --label "origin-x" --message "${message}"

# 6. 更新任务状态
jq '.status = "已完成"' "${task_path}" > "${task_path}.tmp" && mv "${task_path}.tmp" "${task_path}"
sqlite3 $SANHE_HOME/tasks.db "UPDATE tasks SET status='已完成', updateAt=datetime('now') WHERE id='${task_id}';"

echo "✅ 执戈任务结果已提交"
