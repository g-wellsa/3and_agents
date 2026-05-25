# TASK_DISPATCHER.md - 观澜任务分解与并发执行手册

> 版本：1.0  
> 功能：任务分解 → 渠道匹配 → 并发采集 → 结果汇总

---

## 一、核心流程

```
接收任务
   ↓
【1】任务解析与分解
   ↓
【2】关键词提取
   ↓
【3】渠道智能路由
   ↓
【4】并发执行 (sessions_spawn)
   ↓
【5】结果汇总与置信度计算
   ↓
【6】上报天书
```

---

## 二、任务分解策略

### 2.1 分解维度

| 维度 | 说明 | 示例 |
|------|------|------|
| **时间维度** | 按时间范围拆分 | 最近 24h / 最近 7 天 / 最近 30 天 |
| **来源维度** | 按信息渠道拆分 | 36Kr / 投资界 / IT 桔子 |
| **主题维度** | 按子话题拆分 | 融资事件 / 产品发布 / 人事变动 |
| **地域维度** | 按地区拆分 | 国内 / 海外 / 特定城市 |

### 2.2 分解示例

**原任务**：`分析 2026 年 Q1 AI 创业公司融资动态`

**分解为**：
```json
{
  "task_id": "ai-finance-q1-2026",
  "subtasks": [
    {
      "id": "st-001",
      "name": "36Kr 融资新闻采集",
      "keywords": ["AI", "融资", "2026"],
      "channels": ["36Kr", "投资界"],
      "time_range": "2026-01-01 to 2026-03-31"
    },
    {
      "id": "st-002",
      "name": "IT 桔子数据验证",
      "keywords": ["人工智能", "A 轮", "B 轮"],
      "channels": ["IT 桔子", "鲸准"],
      "time_range": "2026-01-01 to 2026-03-31"
    },
    {
      "id": "st-003",
      "name": "企业征信查询",
      "keywords": ["工商变更", "注册资本"],
      "channels": ["天眼查", "企查查"],
      "time_range": "2026-01-01 to 2026-03-31"
    }
  ]
}
```

---

## 三、关键词提取

### 3.1 提取规则

```python
def extract_keywords(task_content):
    """
    从任务内容提取关键词
    优先级：专有名词 > 行业术语 > 通用词
    """
    # 1. 提取实体（公司名、产品名、人名）
    entities = extract_entities(task_content)
    
    # 2. 提取行业术语
    terms = extract_industry_terms(task_content)
    
    # 3. 提取时间词
    time_words = extract_time_words(task_content)
    
    # 4. 提取动作词
    action_words = ["融资", "发布", "上线", "合作", "收购", "裁员"]
    
    return {
        "entities": entities,      # 高优先级
        "terms": terms,            # 中优先级
        "time": time_words,        # 过滤用
        "actions": action_words    # 分类用
    }
```

### 3.2 关键词扩展

| 原词 | 扩展词 |
|------|--------|
| AI | 人工智能，AIGC，大模型，LLM |
| 融资 | 投资，轮次，A 轮，B 轮，估值 |
| 创业 | 初创，初创公司，startup |
| 政策 | 法规，监管，通知，意见 |

---

## 四、渠道智能路由

### 4.1 路由算法

```python
def route_subtask(subtask):
    """
    为子任务匹配最佳采集渠道
    """
    keywords = subtask['keywords']
    
    # 1. 查询 KEYWORD_INDEX.json
    matched_channels = {}
    for kw in keywords:
        if kw in keyword_index:
            for channel in keyword_index[kw]:
                matched_channels[channel] = matched_channels.get(channel, 0) + 1
    
    # 2. 有匹配 → 自建渠道
    if matched_channels:
        # 按匹配度排序，取 Top 5
        sorted_channels = sorted(matched_channels.items(), key=lambda x: x[1], reverse=True)
        return {
            "mode": "channels",
            "channels": [c[0] for c in sorted_channels[:5]],
            "confidence": "high"
        }
    
    # 3. 无匹配 → web_search
    return {
        "mode": "web_search",
        "query": " ".join(keywords),
        "confidence": "medium"
    }
```

### 4.2 渠道优先级

| 优先级 | 渠道类型 | 置信度加成 |
|--------|----------|------------|
| S | 官方来源 | +0.15 |
| A | 专业数据库 | +0.10 |
| B | 权威媒体 | +0.05 |
| C | 搜索引擎 | +0.00 |

---

## 五、并发执行

### 5.1 sessions_spawn 使用

```python
# 主任务：创建子 Agent 并发执行
subtask_agents = []

for subtask in subtasks:
    # 生成子任务提示
    prompt = f"""
【子任务】{subtask['name']}
关键词：{', '.join(subtask['keywords'])}
采集渠道：{', '.join(subtask['channels'])}
时间范围：{subtask['time_range']}

请按 HEARTBEAT.md 执行采集，返回 JSON 格式结果。
"""
    
    # spawn 子 Agent
    agent_id = f"vanguard-s-sub-{subtask['id']}"
    sessions_spawn(
        agent_id=agent_id,
        prompt=prompt,
        timeout_minutes=30
    )
    subtask_agents.append(agent_id)

# 等待所有子 Agent 完成
results = []
for agent_id in subtask_agents:
    result = wait_for_completion(agent_id)
    results.append(result)
```

### 5.2 超时处理

| 任务难度 | 超时时间 | 处理方式 |
|----------|----------|----------|
| 低 | 10 分钟 | 超时标记为失败 |
| 中 | 30 分钟 | 超时部分结果也接受 |
| 高 | 60 分钟 | 分批次汇报 |

---

## 六、结果汇总

### 6.1 汇总结构

```json
{
  "task_id": "ai-finance-q1-2026",
  "status": "completed",
  "progress": 100,
  "subtasks": {
    "total": 3,
    "completed": 3,
    "failed": 0
  },
  "results": [
    {
      "subtask_id": "st-001",
      "data": [...],
      "confidence": 0.85,
      "sources": ["url1", "url2"]
    }
  ],
  "summary": {
    "total_events": 47,
    "total_funding": "12.5 亿元",
    "top_areas": ["AIGC", "大模型", "AI 医疗"],
    "confidence_avg": 0.82
  },
  "report_url": "$SANHE_HOME/agents/vanguard-s/workspace/reports/ai-finance-q1-2026.md"
}
```

### 6.2 置信度计算

```python
def calculate_confidence(results):
    """
    综合计算最终置信度
    """
    if not results:
        return 0.0
    
    # 1. 基础置信度（各子任务置信度平均）
    base_conf = sum(r['confidence'] for r in results) / len(results)
    
    # 2. 交叉验证加成
    unique_facts = deduplicate_facts(results)
    verified_facts = [f for f in unique_facts if f['source_count'] >= 2]
    verification_bonus = len(verified_facts) / len(unique_facts) * 0.15
    
    # 3. 数据量加成（数据越丰富置信度越高）
    data_bonus = min(0.05, len(results) * 0.01)
    
    # 4. 最终置信度
    final_confidence = min(1.0, base_conf + verification_bonus + data_bonus)
    
    return round(final_confidence, 2)
```

---

## 七、上报格式

### 7.1 立即上报（S 级情报）

```
【S 级情报】{标题}
置信度：{0.85}
核心摘要：{50 字内}
来源：{3 个以内}
建议：{一句话行动建议}
```

### 7.2 任务完成上报

```
【任务完成】{任务名}
- 状态：✅ 已完成
- 子任务：3/3 完成
- 采集来源：15 个
- 平均置信度：0.82
- 报告：`reports/{任务名}.md`

核心发现：
1. {发现 1}
2. {发现 2}
3. {发现 3}

详细数据已归档，请验收。
```

---

## 八、错误处理

| 错误类型 | 处理方式 |
|----------|----------|
| 子任务超时 | 标记失败，继续汇总其他结果 |
| 渠道不可用 | 降级使用 web_search |
| 置信度<0.5 | 标注"低可信度，需人工核实" |
| sessions_spawn 失败 | 重试 1 次，仍失败则记录到 failed_list |

---

## 九、使用示例

### 示例：竞品分析任务

**输入**：
```
任务名：分析字节跳动 AI 产品布局
关键词：字节跳动，AI，产品，豆包，即梦
时间范围：2026 年至今
```

**分解**：
```json
{
  "subtasks": [
    {"name": "产品发布新闻", "channels": ["36Kr", "晚点"]},
    {"name": "应用商店数据", "channels": ["七麦数据", "蝉妈妈"]},
    {"name": "用户口碑", "channels": ["知乎", "小红书"]},
    {"name": "企业征信", "channels": ["天眼查"]}
  ]
}
```

**并发执行**：
```
4 个子 Agent 同时执行 → 15 分钟内完成
```

**汇总输出**：
```json
{
  "summary": "字节跳动 2026 年发布 3 款 AI 产品...",
  "confidence": 0.88,
  "products": ["豆包", "即梦", "Jimeng AI"],
  "report": "reports/bytedance-ai-products-2026.md"
}
```

---

**版本**: 1.0  
**最后更新**: 2026-03-29
