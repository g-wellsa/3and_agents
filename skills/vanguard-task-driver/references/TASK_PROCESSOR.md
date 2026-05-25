# 观澜任务处理核心技能

> 功能：任务解析 → 分解 → 并发执行 → 汇总

---

## 使用方式

当收到心跳或任务消息时，按以下流程执行：

```python
# 1. 接收任务
task = parse_task_message(message)

# 2. 任务分解
subtasks = decompose_task(task)

# 3. 渠道匹配
for subtask in subtasks:
    subtask['routing'] = route_to_channels(subtask['keywords'])

# 4. 并发执行
results = []
for subtask in subtasks:
    result = execute_subtask(subtask)
    results.append(result)

# 5. 汇总上报
report = aggregate_results(results)
send_to_tianshu(report)
```

---

## 任务分解模板

### 模板 1：按渠道分解

```json
{
  "task_id": "{任务名}",
  "decompose_strategy": "by_channel",
  "subtasks": [
    {
      "id": "st-001",
      "name": "36Kr 信息采集",
      "keywords": ["{关键词 1}", "{关键词 2}"],
      "channels": ["36Kr"],
      "timeout_minutes": 15
    },
    {
      "id": "st-002",
      "name": "投资界信息采集",
      "keywords": ["{关键词 1}", "{关键词 2}"],
      "channels": ["投资界"],
      "timeout_minutes": 15
    }
  ]
}
```

### 模板 2：按主题分解

```json
{
  "task_id": "{任务名}",
  "decompose_strategy": "by_topic",
  "subtasks": [
    {
      "id": "st-001",
      "name": "融资事件采集",
      "keywords": ["融资", "投资", "轮次"],
      "channels": ["IT 桔子", "鲸准", "36Kr"],
      "timeout_minutes": 20
    },
    {
      "id": "st-002",
      "name": "产品发布采集",
      "keywords": ["发布", "上线", "产品"],
      "channels": ["Product Hunt", "36Kr", "机器之心"],
      "timeout_minutes": 20
    }
  ]
}
```

---

## sessions_spawn 使用示例

```python
# 主 Agent 视角
from openclaw import sessions_spawn, sessions_send

def execute_subtask(subtask):
    """
    通过 sessions_spawn 创建子 Agent 执行子任务
    """
    prompt = f"""
【子任务执行指令】

任务 ID: {subtask['id']}
任务名：{subtask['name']}
关键词：{', '.join(subtask['keywords'])}
采集渠道：{', '.join(subtask['channels'])}
超时时间：{subtask['timeout_minutes']}分钟

请按照以下步骤执行：
1. 根据关键词和渠道采集信息
2. 提取关键数据（标题、时间、来源、核心内容）
3. 评估置信度（0.3-1.0）
4. 返回 JSON 格式结果

返回格式：
```json
{
  "subtask_id": "{subtask['id']}",
  "status": "completed|failed",
  "data": [
    {
      "title": "标题",
      "summary": "摘要",
      "source": "来源",
      "url": "链接",
      "time": "2026-03-29",
      "confidence": 0.85
    }
  ],
  "confidence_avg": 0.82,
  "source_count": 5
}
```
"""
    
    # Spawn 子 Agent
    session_key = sessions_spawn(
        agent_id="vanguard-s",  # 使用相同 Agent
        prompt=prompt,
        isolated=True  # 独立会话
    )
    
    return session_key


def wait_for_all(session_keys, timeout_minutes=30):
    """
    等待所有子 Agent 完成
    """
    results = []
    for session_key in session_keys:
        result = poll_session_result(session_key, timeout_minutes)
        results.append(result)
    return results
```

---

## 结果汇总模板

```python
def aggregate_results(results):
    """
    汇总所有子任务结果
    """
    # 1. 统计完成情况
    total = len(results)
    completed = sum(1 for r in results if r['status'] == 'completed')
    failed = total - completed
    
    # 2. 合并数据
    all_data = []
    for r in results:
        if r['status'] == 'completed':
            all_data.extend(r['data'])
    
    # 3. 去重（基于标题 + 来源）
    unique_data = deduplicate(all_data)
    
    # 4. 计算综合置信度
    avg_confidence = sum(r['confidence_avg'] for r in results if r['status'] == 'completed') / max(1, completed)
    
    # 5. 生成报告
    report = {
        "task_id": task_id,
        "status": "completed" if completed > 0 else "failed",
        "progress": 100,
        "subtasks": {
            "total": total,
            "completed": completed,
            "failed": failed
        },
        "results": {
            "total_items": len(unique_data),
            "data": unique_data,
            "confidence_avg": round(avg_confidence, 2)
        },
        "summary": generate_summary(unique_data),
        "report_path": f"reports/{task_id}.md"
    }
    
    # 6. 保存报告
    save_report(report)
    
    return report
```

---

## 置信度计算

```python
def calculate_confidence(item, source_count=1):
    """
    计算单条信息的置信度
    
    参数:
    - item: 信息项
    - source_count: 来源数量（交叉验证）
    """
    # 基础置信度（根据来源类型）
    source_type = classify_source(item['source'])
    base_scores = {
        "official": 0.9,      # 官方来源
        "professional": 0.7,  # 专业平台
        "media": 0.6,         # 行业媒体
        "search": 0.4,        # 搜索引擎
        "social": 0.3         # 社交媒体
    }
    base = base_scores.get(source_type, 0.4)
    
    # 交叉验证加成
    verification_bonus = min(0.15, (source_count - 1) * 0.05)
    
    # 时效性加成
    time_bonus = calculate_time_bonus(item['time'])
    
    # 最终置信度
    confidence = min(1.0, base + verification_bonus + time_bonus)
    
    return round(confidence, 2)


def calculate_time_bonus(time_str):
    """
    根据时间计算时效性加成
    """
    from datetime import datetime, timedelta
    
    item_time = parse_time(time_str)
    now = datetime.now()
    delta = now - item_time
    
    if delta < timedelta(hours=24):
        return 0.05
    elif delta < timedelta(days=3):
        return 0.03
    elif delta < timedelta(days=7):
        return 0.0
    else:
        return -0.1
```

---

## 上报格式

### 立即上报（S 级）

```
【S 级情报】{标题}
━━━━━━━━━━━━━━━━
置信度：0.85
时效性：2h 内
来源：36Kr, 投资界, IT 桔子

核心摘要：
{50-100 字核心内容}

行动建议：
{一句话建议}

详细报告：`reports/{task_id}.md`
```

### 任务完成上报

```
【任务完成】{任务名}
━━━━━━━━━━━━━━━━
✅ 状态：已完成
📊 子任务：3/3 完成
📈 采集来源：15 个
📉 平均置信度：0.82
📄 报告：`reports/{task_id}.md`

核心发现：
1. {发现 1}
2. {发现 2}
3. {发现 3}

数据已归档，请验收。
```

---

## 错误处理

```python
def handle_subtask_error(error_type, subtask):
    """
    处理子任务执行错误
    """
    if error_type == "timeout":
        # 超时：标记失败，记录日志
        log_error(subtask['id'], "超时未完成")
        return {"status": "failed", "reason": "timeout"}
    
    elif error_type == "channel_unavailable":
        # 渠道不可用：降级使用 web_search
        subtask['channels'] = ['web_search']
        return retry_subtask(subtask)
    
    elif error_type == "low_confidence":
        # 置信度低：标注需人工核实
        return {"status": "completed", "warning": "低置信度，需人工核实"}
    
    elif error_type == "spawn_failed":
        # spawn 失败：重试 1 次
        retry_count = subtask.get('retry_count', 0)
        if retry_count < 1:
            subtask['retry_count'] = retry_count + 1
            return retry_subtask(subtask)
        else:
            return {"status": "failed", "reason": "spawn_failed"}
```

---

## 日志记录

```python
import json
from datetime import datetime

def log_task(task_id, event, data=None):
    """
    记录任务执行日志
    """
    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "task_id": task_id,
        "event": event,
        "data": data or {}
    }
    
    log_file = f"logs/task_{task_id}.jsonl"
    with open(log_file, 'a', encoding='utf-8') as f:
        f.write(json.dumps(log_entry, ensure_ascii=False) + '\n')


# 使用示例
log_task("ai-finance-q1", "task_started")
log_task("ai-finance-q1", "subtask_spawned", {"subtask_id": "st-001"})
log_task("ai-finance-q1", "subtask_completed", {"subtask_id": "st-001", "items": 15})
log_task("ai-finance-q1", "task_completed", {"total_items": 47, "confidence": 0.82})
```

---

**版本**: 1.0  
**创建时间**: 2026-03-29  
**维护者**: 观澜 (Vanguard-S)
