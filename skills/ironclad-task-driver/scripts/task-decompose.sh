#!/bin/bash
# 执戈任务分解脚本
# 输入：${task_path} - 任务文件路径
# 输出：子任务列表

set -e

# 1. 读取任务描述和需求
describe=$(jq -r '.describe' "${task_path}")
demand=$(jq -r '.demand' "${task_path}")

# 2. 识别任务类型
task_type="code"  # 默认代码开发
if echo "$describe$demand" | grep -qE "UI|界面 | 设计 | 图片 | 封面"; then
    task_type="ui-design"
elif echo "$describe$demand" | grep -qE "视频 | 剪辑 | 录制"; then
    task_type="video"
elif echo "$describe$demand" | grep -qE "文档 | 文章 | 小说 | 报告"; then
    task_type="doc"
fi

# 3. 根据任务类型生成子任务
case "$task_type" in
    "code")
        subtasks='[
            {"id":"st-001","describe":"项目初始化","demand":"创建项目结构，配置依赖","timeout":10,"session":"","status":"待执行","result":""},
            {"id":"st-002","describe":"核心功能开发","demand":"实现主要业务逻辑","timeout":30,"session":"","status":"待执行","result":""},
            {"id":"st-003","describe":"单元测试","demand":"编写测试用例，覆盖率>80%","timeout":20,"session":"","status":"待执行","result":""}
        ]'
        ;;
    "ui-design")
        subtasks='[
            {"id":"st-001","describe":"需求分析","demand":"理解设计需求和规范","timeout":10,"session":"","status":"待执行","result":""},
            {"id":"st-002","describe":"设计执行","demand":"创建设计稿","timeout":30,"session":"","status":"待执行","result":""},
            {"id":"st-003","describe":"规范文档","demand":"输出设计规范文档","timeout":15,"session":"","status":"待执行","result":""}
        ]'
        ;;
    "video")
        subtasks='[
            {"id":"st-001","describe":"素材准备","demand":"收集视频素材","timeout":15,"session":"","status":"待执行","result":""},
            {"id":"st-002","describe":"视频剪辑","demand":"剪辑视频片段","timeout":40,"session":"","status":"待执行","result":""},
            {"id":"st-003","describe":"音画同步","demand":"添加背景音乐和音效","timeout":20,"session":"","status":"待执行","result":""}
        ]'
        ;;
    *)
        subtasks='[
            {"id":"st-001","describe":"需求分析","demand":"理解任务需求","timeout":10,"session":"","status":"待执行","result":""},
            {"id":"st-002","describe":"任务执行","demand":"执行主要任务","timeout":30,"session":"","status":"待执行","result":""},
            {"id":"st-003","describe":"质量检查","demand":"检查交付物质量","timeout":15,"session":"","status":"待执行","result":""}
        ]'
        ;;
esac

# 4. 更新任务 JSON
jq ".agents[0].subtasks = ${subtasks}" "${task_path}" > "${task_path}.tmp" && mv "${task_path}.tmp" "${task_path}"

# 5. 输出子任务列表
subtasks_count=$(echo "$subtasks" | jq 'length')
echo "✅ 任务分解完成，共${subtasks_count}个子任务"
echo "$subtasks" | jq -r '.[] | "  - " + .id + ": " + .describe + " (timeout: " + (.timeout|tostring) + "分钟)"'
