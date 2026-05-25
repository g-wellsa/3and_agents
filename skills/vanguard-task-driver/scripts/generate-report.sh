#!/bin/bash
# 观澜生成报告脚本
# 输入：${task_path} - 任务文件路径, ${output_path} - 输出路径（可选）
# 输出：报告文件

set -e

task_name=$(jq -r '.name' "${task_path}")
timestamp=$(date '+%Y%m%d_%H%M%S')
output_path="${2:-$SANHE_HOME/agents/vanguard-s/workspace/reports/${task_name}-${timestamp}.md}"

# 1. 汇总所有子任务结果
results=$(jq -r '.agents[0].subtasks[].result' "${task_path}")

# 2. 计算平均置信度
avg_confidence=$(jq '[.agents[0].subtasks[].confidence | select(. != null)] | add / length // 0' "${task_path}")

# 3. 生成报告
cat > "${output_path}" << EOF
# 观澜情报报告 - ${task_name}

## 任务信息
- 任务 ID: $(jq -r '.id' "${task_path}")
- 创建时间：$(jq -r '.created_at' "${task_path}")
- 完成时间：$(date '+%Y-%m-%d %H:%M:%S')

## 核心摘要
$(jq -r '.describe' "${task_path}")

## 子任务执行情况
$(jq -r '.agents[0].subtasks[] | "- **" + .describe + "**: " + (.result // "无结果")' "${task_path}")

## 核心发现
1. {发现 1}
2. {发现 2}
3. {发现 3}

## 置信度评估
- 平均置信度：${avg_confidence}
- 来源数量：$(jq '[.agents[0].subtasks[].sources | length] | add // 0' "${task_path}")

## 风险提示
{风险提示}

## 可落地判断
{是/否}，{理由}
EOF

echo "✅ 报告已生成：${output_path}"
