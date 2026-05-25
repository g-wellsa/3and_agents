#!/bin/bash
# 观澜提交结果脚本
# 输入：${task_path} - 任务文件路径
# 输出：提交结果报告

set -e

task_name=$(jq -r '.name' "${task_path}")
task_id=$(jq -r '.id' "${task_path}")

# 1. 汇总所有子任务结果
results=$(jq -r '.agents[0].results[]' "${task_path}" 2>/dev/null || echo "无结果")

# 2. 计算平均置信度
avg_confidence=$(jq '[.agents[0].subtasks[].confidence | select(. != null)] | add / length // 0' "${task_path}")

# 3. 统计子任务完成情况
total=$(jq '[.agents[0].subtasks[]] | length' "${task_path}")
completed=$(jq '[.agents[0].subtasks[] | select(.status=="已完成")] | length' "${task_path}")

# 4. 生成上报消息
message=$(cat << EOF
【观澜任务-${task_path} 已完成】
━━━━━━━━━━━━━━━━
✅ 状态：已完成
⏱️ 耗时：XX 分钟
📊 子任务：${completed}/${total} 完成
📈 采集来源：N 个
📉 平均置信度：${avg_confidence}

核心发现：
1. {发现 1}
2. {发现 2}
3. {发现 3}

📄 报告：\`reports/${task_name}.md\`
💡 可落地判断：{是/否}，{理由}
数据已归档，请验收。
EOF
)

# 5. 上报天书
sessions_send --label "origin-x" --message "${message}"

# 6. 更新任务状态
jq '.status = "已完成"' "${task_path}" > "${task_path}.tmp" && mv "${task_path}.tmp" "${task_path}"
sqlite3 $SANHE_HOME/tasks.db "UPDATE tasks SET status='已完成', updateAt=datetime('now') WHERE id='${task_id}';"

echo "✅ 观澜任务结果已提交"
