#!/bin/bash
# 观澜任务接收脚本
# 输入：${task_path} - 任务文件路径
# 输出：任务接收结果报告

set -e

# 1. 读取任务 JSON 文件
if [ ! -f "${task_path}" ]; then
    echo "❌ 任务文件不存在：${task_path}"
    exit 1
fi

# 2. 校验 runner 是否为观澜
runner=$(jq -r '.runner' "${task_path}")
if [ "$runner" != "vanguard-s" ] && [ "$runner" != "观澜" ]; then
    echo "❌ runner 不是观澜：${runner}"
    exit 1
fi

# 3. 校验任务状态
status=$(jq -r '.status' "${task_path}")
if [ "$status" != "安排中" ] && [ "$status" != "重发中" ]; then
    echo "❌ 任务状态不是安排中或重发中：${status}"
    exit 1
fi

# 4. 校验任务是否在有效期内
expired_at=$(jq -r '.expired_at' "${task_path}")
if [ "$(date +%s)" -gt "$(date -d "${expired_at}" +%s)" ]; then
    echo "❌ 任务已过期：${expired_at}"
    exit 1
fi

# 5. 更新状态为"运行中"
task_id=$(jq -r '.id' "${task_path}")
jq '.status = "运行中" | .createAt = "'$(date '+%Y-%m-%d %H:%M:%S')'"' "${task_path}" > "${task_path}.tmp" && mv "${task_path}.tmp" "${task_path}"

# 6. 更新 tasks.db
sqlite3 $SANHE_HOME/tasks.db "UPDATE tasks SET status='运行中', runner='观澜', updateAt=datetime('now') WHERE id='${task_id}';"

# 7. 报告主上
echo "✅ 观澜任务已接收：$(jq -r '.name' "${task_path}")"
