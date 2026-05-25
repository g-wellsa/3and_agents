#!/bin/bash
# 执戈生成 manifest 脚本
# 输入：${task_path} - 任务文件路径
# 输出：manifest.json

set -e

task_id=$(jq -r '.id' "${task_path}")
task_name=$(jq -r '.name' "${task_path}")
task_type=$(jq -r '.describe' "${task_path}" | grep -qE "代码 | 开发" && echo "projects" || echo "others")

# 1. 获取交付物列表
deliverables=$(jq -r '.agents[0].subtasks[] | select(.status=="已完成") | .result' "${task_path}" 2>/dev/null || echo "[]")

# 2. 生成 manifest.json
cat > "./workspace/${task_type}/${task_id}/manifest.json" << EOF
{
  "task_id": "${task_id}",
  "task_name": "${task_name}",
  "created_at": "$(date '+%Y-%m-%d %H:%M:%S')",
  "deliverables": [
    ${deliverables}
  ],
  "share_info": {
    "generated_at": "$(date '+%Y-%m-%d %H:%M:%S')",
    "filebrowser_url": "https://www.jingbit.top:8080",
    "login_required": true
  }
}
EOF

echo "✅ manifest.json 已生成：./workspace/${task_type}/${task_id}/manifest.json"
