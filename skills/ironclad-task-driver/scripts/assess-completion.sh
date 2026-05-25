#!/bin/bash
# 执戈完成度评估脚本
# 输入：${task_path} - 任务文件路径
# 输出：完成度百分比

set -e

# 1. 获取主任务 demand
demand=$(jq -r '.demand' "${task_path}")

# 2. 将 demand 按标点符号拆分为需求点
demand_points=$(echo "$demand" | tr '.,.!?,.!?.;.,;' '\n' | grep -v '^$' | grep -v '^[[:space:]]*$')
total_points=$(echo "$demand_points" | wc -l)

# 3. 获取子任务结果
results=$(jq -r '.agents[0].subtasks[].result' "${task_path}" 2>/dev/null || echo "")

# 4. 计算已完成的需求点数量（简化：假设每个子任务对应一个需求点）
completed_subtasks=$(jq '[.agents[0].subtasks[] | select(.status=="已完成")] | length' "${task_path}")

# 5. 计算完成度
if [ "$total_points" -gt 0 ]; then
    completion=$((completed_subtasks * 100 / total_points))
else
    completion=0
fi

# 6. 更新任务 JSON
jq ".agents[0].completion = ${completion}" "${task_path}" > "${task_path}.tmp" && mv "${task_path}.tmp" "${task_path}"

# 7. 输出结果
echo "📊 完成度评估结果："
echo "   总需求点：${total_points}"
echo "   已完成子任务：${completed_subtasks}"
echo "   完成度：${completion}%"

# 8. 判定
if [ "$completion" -ge 90 ]; then
    echo "✅ 完成度≥90%，进入质量评估"
elif [ "$completion" -ge 60 ]; then
    echo "⚠️ 完成度 60-89%，需修复后重试"
else
    echo "❌ 完成度<60%，失败"
fi
