#!/bin/bash
# 任务列表查询脚本
# 输入：${filter_type} - 过滤类型（全部/进行中/已完成/失败）
# 输出：任务列表报告

set -e

# 1. 从用户指令中提取过滤条件
filter_type="${1:-全部}"

case "$filter_type" in
    "进行中")
        status_filter="WHERE status IN ('安排中', '运行中', '重发中')"
        ;;
    "已完成")
        status_filter="WHERE status IN ('已完成', '已验收', '已归档')"
        ;;
    "失败")
        status_filter="WHERE status IN ('中断中', '验收失败', '已取消')"
        ;;
    *)
        status_filter=""  # 全部
        ;;
esac

# 2. SQL 查询任务列表
task_list=$(sqlite3 -header -column $SANHE_HOME/tasks.db "
    SELECT 
        substr(id, 1, 8) as ID,
        name as 任务名称，
        status as 状态，
        runner as 执行者，
        priority as 优先级，
        substr(createAt, 1, 10) as 创建日期
    FROM tasks 
    ${status_filter}
    ORDER BY 
        CASE priority 
            WHEN 'S' THEN 1 
            WHEN 'A' THEN 2 
            WHEN 'B' THEN 3 
            WHEN 'C' THEN 4 
            ELSE 5 
        END,
        createAt DESC
    LIMIT 20;
")

# 3. 统计信息
total=$(sqlite3 $SANHE_HOME/tasks.db "SELECT COUNT(*) FROM tasks ${status_filter};")
running=$(sqlite3 $SANHE_HOME/tasks.db "SELECT COUNT(*) FROM tasks WHERE status IN ('安排中', '运行中', '重发中');")
completed=$(sqlite3 $SANHE_HOME/tasks.db "SELECT COUNT(*) FROM tasks WHERE status IN ('已完成', '已验收', '已归档');")
failed=$(sqlite3 $SANHE_HOME/tasks.db "SELECT COUNT(*) FROM tasks WHERE status IN ('中断中', '验收失败', '已取消');")

# 4. 输出标准化格式
cat << EOF
【任务列表查询】
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📊 统计信息：
  总任务数：${total}
  进行中：${running}
  已完成：${completed}
  失败/取消：${failed}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

${task_list}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
💡 操作建议：
  - 查看详情：查询任务 {任务名} 状态
  - 取消任务：取消任务 {任务名}
  - 重试任务：重试任务 {任务名}
EOF
