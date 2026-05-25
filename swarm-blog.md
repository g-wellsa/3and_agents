# 三和 3And：企业级多 Agent 协作架构设计 v3.5

> **二次开发基础**：DeerFlow 2.0（Lead Agent + Middleware Chain + Subagents）
> **核心模式**：Origin-X（天书调度）+ 隔离执行（观澜/执戈）+ Redis Streams 异步消息总线
> **设计哲学**：决策唯一中心 · 执行完全隔离 · 记忆按需检索 · Token 极致优化

---

## 一、为什么需要三和 3And？

当前的 LLM Agent 框架（DeerFlow、AutoGPT、LangGraph 等）大多停留在「单 Agent + 工具调用」阶段。当任务复杂度上升到「调研 → 分析 → 生成代码 → 部署上线」这种多步骤链路时，单一 Agent 面临三大致命问题：

1. **上下文窗口撑爆**：调研结果 + 代码 + 配置文件塞进一个 Prompt，Token 不够用
2. **角色精神分裂**：同一个 Agent 既做情报分析又做代码开发，角色切换导致注意力分散
3. **执行效率低下**：线性串行执行，无法并发；一个环节卡死，整条链路停滞

三和 3And 的答案是：**拆。用架构拆角色，用消息拆依赖，用检索拆上下文。**

---

## 二、架构全景

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              三和 3And v3.5 架构                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   ┌──────────┐     ┌───────────────────────────────────────────────────┐    │
│   │  用户     │◄───►│              天书 (Origin-X Agent)                    │    │
│   └──────────┘     │  • 13 层中间件链  • 任务路由识别                  │    │
│                    │  • FactQuery 防幻觉 • 验收评估                   │    │
│                    │  • 全局记忆 (Global Memory) • 消息总线客户端      │    │
│                    └───────────────────────┬───────────────────────────┘    │
│                                           │ Redis Streams (Pub/Sub)        │
│                    ┌──────────────────────┼───────────────────────────┐     │
│                    ▼                      ▼                           ▼     │
│          ┌───────────────────┐ ┌───────────────────┐ ┌───────────────────┐  │
│          │ 观澜 Guardian     │ │ 执戈 Guardian     │ │ 扩展 Guardian     │  │
│          │ (情报常驻)        │ │ (多技能常驻)      │ │ (动态插拔)        │  │
│          │ • 领域记忆加载    │ │ • 技能记忆加载    │ │ • 独立记忆/配置   │  │
│          │ • 任务分解        │ │ • 技能路由切换    │ │ • 任务分解        │  │
│          │ • 异步并发控制    │ │ • 外部 API 调度   │ │ • 并发控制        │  │
│          │ • 结果摘要生成    │ │ • 摘要/链接返回   │ │ • 摘要返回        │  │
│          └────────┬────────── └────────┬──────────┘ └────────┬──────────┘  │
│                   │                     │                     │              │
│          ┌────────┴──────────┐ ┌────────┴──────────┐ ┌────────┴──────────┐  │
│          │ 观澜 Worker 池    │ │ 执戈 Worker 池    │ │ 扩展 Worker 池    │  │
│          │ (无状态, 用完销毁) │ │ (无状态, 用完销毁) │ │ (无状态, 用完销毁) │  │
│          │ • 独立 Prompt     │ │ • 按需加载 Skill  │ │ • 独立上下文      │  │
│          │ • 临时记忆        │ │ • 外部 API 调用   │ │ • 临时记忆        │  │
│          └───────────────────┘ └───────────────────┘ └───────────────────┘  │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ 侧边支撑组件 (Sidecars)                                               │   │
│  │ Memory Engine | Summary Engine | TaskPool | MonitorFlow             │   │
│  │ FileBrowser   | Ext. APIs     | RAG Engine (v2 预留)              │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 六大核心设计原则

| 原则 | 含义 |
|------|------|
| **Origin-X 唯一调度** | 天书是决策/记忆/验收中心。子 Agent 严禁直连 |
| **隔离执行** | Guardian 常驻分解，Worker 无状态执行，用完销毁 |
| **按需检索** | 记忆绝不全量加载，基于意图相似度检索 Top-K |
| **摘要驱动** | 跨 Agent 传递 Summary + Key Facts + 链接，Worker 按需 read_file |
| **配置热插拔** | 新增 Agent = 建目录 + 写 soul.md + 改 config.yaml |
| **硬件自适应** | 启动分档检测，运行时动态调整并发/超时 |

---

## 三、20 项核心决策记录

| # | 决策项 | 选型 | 关键理由 |
|---|--------|------|----------|
| D01 | 天书实现方式 | DeerFlow 2.0 `make_lead_agent` 二次开发 | 复用成熟的中间件链与 LangGraph 基础设施 |
| D02 | 中间件链 | 保留 12 层 + 新增 Acceptance = 13 层 | 恢复 Title/Memory，裁剪 Guardrail/LoopDetection |
| D03 | 任务派发 | Redis Streams 异步消息总线 | 解耦 Origin-X 与 Guardian，支持消费者组与持久化 |
| D04 | 同步/异步模型 | 异步执行 + 关键路径 ACK | 派发不阻塞，但接收与结果必须强制确认 |
| D05 | 执行模型 | Origin-X → Guardian → Worker | 兼顾常驻响应与弹性伸缩 |
| D06 | 跨 Agent 通信 | 严禁直连，必须经 Origin-X 路由 | 避免网状调用导致上下文污染 |
| D07 | TaskPool 存储 | SQLite (主表) + Redis Hash (子任务) | 主数据持久化查询，临时状态高性能读写 |
| D08 | 监控独立部署 | MonitorFlow 独立进程 | Origin-X 挂掉时仍可检测心跳与发中断指令 |
| D09 | 配置格式 | `config.yaml` 主 + `config.local.yaml` 从 + `soul.md` | 分层配置，主从覆盖 |
| D10 | 置信度评估 | Guardian 自评 + Origin-X 复核 + 渠道优先级加成 | 双重校验，渠道加权 |
| D11 | 质量评分 | 按 `task_type` 独立定义维度与权重 | 情报/代码/图片各有验收标准 |
| D12 | 记忆架构 | Global / Domain / Skill / Ephemeral 四层 | 防精神分裂，Token 极致优化 |
| D13 | 结果交付 | FileBrowser 目录映射公网 URL + MIME 预览 | 用户不登后台，直接点击预览/下载 |
| D14 | 子任务监控 | 三级中断：消息层 → Task.cancel → kill | 随时可停，返回中间结果 |
| D15 | 硬件自适应 | 三档检测 (低/中/高) + 运行时热重载 | 防多任务卡死，动态调参 |
| D16 | 执戈技能接口 | 6 大技能统一注册，按 task_type 快速切换 | 代码/图片/音视频/建站/数据/文档一套接口 |
| D17 | 任务路由识别 | 正则/关键词三级匹配，支持直派/链式/并行 | 不是所有任务都需要观澜 |
| D18 | 工具防爆截断 | Token 阈值硬截断 + 警告注入 | 防止 read_file 读大文件撑爆上下文 |
| D19 | 子任务依赖编排 | Guardian 内 DAG 解析，`depends_on` 声明 | 支持网状依赖并发执行 |
| D20 | 死循环熔断 | Subagent `max_turns=15` 硬限制 + timeout | Worker 陷入循环时物理掐断 |

---

## 四、核心模块详解

### 4.1 天书 (Origin-X) — 唯一决策中心

#### 13 层中间件链

```
ThreadData → Uploads → Sandbox → DanglingToolCall → Summarization → Todo → Title → Memory(全局检索) → ViewImage → DeferredToolFilter → SubagentLimit → Acceptance(验收) → Clarification(最后)
```

**不可违背的设计约束：**

- `ClarificationMiddleware` **必须在最后**，拦截澄清请求并中断执行流
- `AcceptanceMiddleware` 只验收子 Agent 结果，不拦截用户输入
- `MemoryMiddleware` 异步检索，Top-3 注入 SystemMessage，不阻塞主流程
- `TitleMiddleware` 不可裁剪，用户必须能区分不同会话

#### 事实查询保障 (FactQueryMiddleware)

> **痛点**：LLM 喜欢编造进度和配置数据。

用户提问时，FactQueryMiddleware 自动拦截，从 SQLite/Redis 查询真实数据注入 SystemMessage：

```python
INTENT_MAP = {
    "task_status": ["进度", "到哪了", "状态"],
    "agent_status": ["观澜", "执戈", "在线"],
    "config": ["配置", "模型", "工具"],
    "deliverables": ["文件", "报告", "链接"]
}
# 检测到意图 → 查 SQLite/Redis → 注入 SystemMessage: "【事实数据】... 必须基于此回答"
```

#### 任务类型识别与路由 (D17)

```
用户请求 → 天书 TaskRouter
├── simple_qa          → 天书直接回答
├── image_process      → 直派执戈（跳过观澜）
├── code_dev           → 直派执戈（跳过观澜）
├── web_dev            → 直派执戈（跳过观澜）
├── intelligence       → 派观澜
├── research_then_web  → 链式: 观澜 → (验收) → 执戈
├── doc                → 链式: 观澜 → (验收) → 执戈
├── data               → 链式: 观澜 → (验收) → 执戈
└── parallel           → 并行派发
```

**路由三级匹配：精确短语 > 正则 > 关键词，最长匹配优先。**

---

### 4.2 异步消息总线 (Redis Streams)

解耦 Origin-X 与 Guardian，支持消费组、持久化、死信重试。

| Stream | 生产者 | 消费者组 | 用途 |
|--------|--------|----------|------|
| `tasks.dispatch` | 天书 | `guardians` | 派发主任务/链式步骤 |
| `tasks.ack` | Guardian | `origin-x` | 接收确认 + 预估时间 |
| `tasks.progress` | Guardian/Worker | `origin-x` | 实时进度推送 |
| `tasks.complete` | Guardian | `origin-x` | 任务完成 + 摘要 + 链接 |
| `tasks.failed` | Guardian | `origin-x` | 失败归档 |
| `tasks.subtask` | Guardian | `subtask-workers` | 子任务派发/结果 |
| `tasks.interrupt` | 天书/用户 | `guardians` | 强制中断信号 |
| `agents.heartbeat` | 所有进程 | `monitor` | 心跳保活 |

---

### 4.3 记忆与摘要引擎 (Memory & Summary)

#### 四层记忆隔离 (D12)

| 层级 | Key | 内容 | 权限 | 更新时机 |
|------|-----|------|------|----------|
| **Global** | `mem:global` | 用户偏好、项目目标、跨 Agent 历史 | 天书读写，其他只读 | 验收后合并 |
| **Domain** | `mem:vanguard` | 权威数据源、历史报告摘要、避坑指南 | 观澜读写，天书监督 | 观澜完成后 |
| **Skill** | `mem:ironclad` | 代码规范、服务器配置、API 密钥/环境 | 执戈读写，天书监督 | 执戈完成后 |
| **Ephemeral** | 进程内存 | Worker 中间变量、搜索草稿 | Worker 私有 | 结束即销毁 |

#### 检索加载 (Retrieval-Augmented Loading)

**核心原则：记忆绝不全量加载。**

```python
# 意图提取 → 相似度检索 → Top-K 注入
memories = engine.retrieve(
    task_type="web_development",
    keywords=["Vue3", "2024 AI", "响应式"],
    memory_scope="all",
    top_k=3
)
# → 返回 Top-3 相关片段，直接注入 Prompt
# → Worker 需细节时主动 read_file 读取完整报告
```

#### 链式按需加载 (Lazy Loading)

天书向执戈派发时的 Payload：

```json
"chain_context": {
  "demand": "生成可视化网页",
  "summary": "2024 AI 趋势：成本降 90%，Agent 自主化...",
  "key_facts": ["GPT-4o 支持实时语音", "AI 芯片市场 500 亿"],
  "data_sources": { "full_report": "https://filebrowser.../report.md" }
}
```

执戈 Prompt 只注入 `summary + key_facts`，需具体数据时主动调用 `read_file(data_sources.full_report)`。

#### 三级摘要架构 (D-Summary)

1. **上下文摘要**：对话 Token > 80% 时触发滑动窗口压缩，保留最近 3 轮
2. **结果摘要**：Guardian 完成后生成结构化 JSON (Summary + Key Facts + Links)
3. **记忆摘要**：异步 ConsolidateMemory，从结果中提取新事实写入记忆层

---

### 4.4 Guardian 与并发控制

#### Guardian 职责

常驻进程。加载专属记忆 → 匹配技能 → 分解子任务 → Semaphore 控制并发 → 监听中断 → 汇总生成摘要 → 发布 `tasks.complete`。

#### 异步并发控制 (Semaphore)

废弃 `ThreadPoolExecutor`，使用 `asyncio.Semaphore(max_workers)`：

```python
class GuardianConcurrency:
    def __init__(self, limit): self.sem = asyncio.Semaphore(limit)
    async def run(self, subtask_id, coro):
        async with self.sem:
            task = asyncio.create_task(coro)
            self.active[subtask_id] = task
            try: return await task
            finally: del self.active[subtask_id]
```

#### 工具防爆截断 (D18)

> **痛点**：`read_file` 读一个 10MB 文件 → 30k+ Token 直接吃掉上下文窗口 → Agent 崩溃。

```python
DEFAULT_TOOL_MAX_TOKENS = 8000

def truncate_tool_output(tool_name, output, max_tokens=DEFAULT_TOOL_MAX_TOKENS):
    tokens = tiktoken.encode(output)
    if len(tokens) <= max_tokens:
        return output
    # 头部 75% + 尾部 25%，中间用警告替代
    head = decode(tokens[:int(max_tokens * 0.75)])
    tail = decode(tokens[-(max_tokens - int(max_tokens * 0.75)):])
    warning = f"\n⚠️ [系统拦截] 工具 '{tool_name}' 输出超过 {max_tokens} Token。"
    return head + warning + tail
```

**特殊工具处理：**

| 工具 | 策略 | 替代方案 |
|------|------|----------|
| `read_file` (大文件) | > 50KB 禁止全量读取 | `read_file_chunk(path, start, end)` 分块 |
| `bash` (长输出) | 只保留最后 200 行 | `| tail -200` |
| `web_fetch` (长网页) | readability 提取正文 | 内置过滤 |
| 代码执行输出 | 保留 stdout 500 行 + stderr 全部 | stderr 不截断 |

**四条铁律：**
1. 硬截断，不由 LLM 决定
2. 警告必须出现在工具返回值中
3. `read_file_chunk` 每次最多 100 行
4. stderr 永远不截断

#### 子任务依赖编排 (DAG, D19)

> **痛点**：线性链 (观澜→执戈) 不够用。全栈开发需要 "建表→后端→前端→部署" 网状依赖。

```
执戈 Guardian 收到任务: "生成电商落地页"

┌──────────┐  ┌──────────┐
│ st-01    │  │ st-02    │   ← 无依赖，同时派发
│ 生成UI结构│  │ 生成配图  │   ← Semaphore 控制并发
└────┬─────┘  └────┬─────┘
     │              │
     └──────┬───────┘
            ▼
     ┌──────────┐
     │ st-03    │      ← 依赖 st-01 + st-02
     │ 编写代码  │
     └────┬─────┘
          ▼
     ┌──────────
     │ st-04    │      ← 依赖 st-03
     │ 部署上线  │
     └──────────┘

物理深度 = 2 (Guardian → Worker) | 逻辑依赖无限层 | 最多 10 个节点
```

**DAG 调度核心逻辑：**

```python
class DAGScheduler:
    async def run_all(self):
        # 第一轮: 派发所有无依赖任务
        for task_id, deps in self.depends_on.items():
            if not deps: self._dispatch(task_id)
        # 等待所有完成
        await asyncio.gather(*[self._events[tid].wait() for tid in self.tasks])

    async def _run_with_deps(self, task_id, task):
        for dep_id in self.depends_on.get(task_id, []):
            await self._events[dep_id].wait()
        async with self.semaphore:
            result = await self._execute_task(task_id, task)
        self.completed.add(task_id)
        self._events[task_id].set()
        self._unlock_dependents(task_id)
```

---

### 4.5 TaskPool 与硬件自适应 (D15)

#### 统一字段模型 (SQLite)

```sql
CREATE TABLE tasks (
    id TEXT PRIMARY KEY, name TEXT, priority TEXT, describe TEXT, demand TEXT,
    task_type TEXT, creator TEXT, dispatch_to TEXT, status TEXT DEFAULT 'pending',
    result_summary TEXT, confidence REAL, quality_score REAL,
    result_detail TEXT, deliverables TEXT,
    created_at TEXT, dispatched_at TEXT, started_at TEXT, completed_at TEXT,
    last_updated TEXT, metadata TEXT DEFAULT '{}'
);
-- 注: 子任务状态全在 Redis Hash task:{id}:subtasks 中
```

#### 三档硬件自适应

| 档位 | 条件 | max_concurrent | heartbeat | ack_timeout |
|------|------|----------------|-----------|-------------|
| 低配 | CPU≤4核 OR 内存≤8GB | 3 | 90s | 60s |
| 中配 | CPU≤8核 OR 内存≤16GB | 10 | 60s | 30s |
| 高配 | >8核 AND >16GB | 30 | 30s | 15s |

**热重载规则：** CPU>90% AND 内存>85%，连续 2 次检测降档；CPU<50% AND 内存<60%，连续 3 次检测升档。最低降到中配，不允许降到 1 个并发。

---

### 4.6 用户交互机制 (Human Communication)

> **核心原则**：系统不是闭门干活的工具，而是会沟通、会请示、会求助的助手。

| # | 场景 | 触发条件 | 超时策略 |
|---|------|---------|---------|
| **I1** | 任务澄清 | 天书无法确定任务意图 | 2 分钟无响应 → 天书自主决策 |
| **I2** | 能力边界 | 任务超出系统当前能力 | 用户确认后继续/取消 |
| **I3** | 高风险操作 | 系统级依赖/破坏性命令 | 3 分钟无响应 → 取消 |
| **I4** | 低置信度警告 | `confidence < 0.6` | 通知即可，不阻塞 |
| **I5** | 执行中补充 | 缺少关键信息 (Logo、品牌色等) | 3 分钟无响应 → 使用默认值 |
| **I6** | 质量低预警 | 天书验收不通过，评分 < 60 | 通知 + 正在重做 |
| **I7** | 重做失败 | 重试 2 次后仍不通过 | 用户决定下一步 |
| **I8** | 成本预警 | 超过 $1 或超预估 200% | 2 分钟无响应 → 继续 |
| **I9** | 链式里程碑 | 链式任务每一步完成后 | 5+5 分钟 → 自动 STOP |

---

### 4.7 MonitorFlow (独立进程, D8)

**执行层的 `asyncio.wait_for` 是第一道防线（主动熔断）。MonitorFlow 是第二道防线（兜底监控）。**

- 消费 `agents.heartbeat` 检测心跳
- 超时/停滞检测
- 若执行层超时未触发，发布 `tasks.interrupt` 强制清理
- Origin-X 挂掉时仍可工作

---

## 五、全链路数据流转 (12 Phase)

**案例**：`"调研 2024 年 AI 趋势并生成可视化报告网页"` → `research_then_web` (链式)

| Phase | 节点 | 动作 |
|-------|------|------|
| **1** | 用户提交 → 天书 | TaskRouter 识别任务类型 |
| **2** | 天书 | 创建任务 → 写入 SQLite `tasks` 表 |
| **3** | 天书 → Redis | 派发观澜 → 更新 SQLite + 发布 `tasks.dispatch` |
| **4** | 观澜 | 接收 → 检索加载记忆 + ACK 确认 |
| **5** | 观澜 | 派发子实例 → DAG 依赖编排 + 异步并发控制 |
| **6** | 子实例 | 执行 → 进度推送 (`tasks.progress`) |
| **7** | 观澜 | 完成 → Summary 摘要生成 + 自评置信度 |
| **8** | 天书 | 验收评估 → AcceptanceMiddleware 质量评分 |
| **9** | 天书 → Redis | 派发执戈 → 注入摘要 (Lazy Loading Context) |
| **10** | 执戈 | 执行 → 检索记忆 + 技能加载 + 分解子任务 |
| **11** | 执戈 | 完成 → 文件交付 (FileBrowser 公网 URL) |
| **12** | 天书 | 最终验收 → 记忆沉淀 + 推送用户 |

---

## 六、项目结构与依赖

```
sanhe/
├── config.yaml                     # 主配置 (System, Agents, TaskTypes, APIs, Monitor)
├── agents/                         # Agent 配置目录 (主从架构)
│   ├── vanguard-s/                 # 观澜 (情报常驻)
│   │   ├── soul.md                 # 角色/工作方式/情报渠道定义
│   │   └── config.local.yaml       # 本地覆盖 (模型/工具)
│   └── ironclad/                   # 执戈 (多技能常驻)
│       ├── soul.md                 # 角色/6大技能定义/质量评分
│       └── skills/                 # 6 大技能 (代码/图片/音视频/建站/数据/文档)
├── backend/
│   ├── src/agents/origin-x/        # 天书 (13层中间件)
│   │   ├── factory.py              # make_origin-x_agent
│   │   ├── middlewares/            # Acceptance, FactQuery, MemoryRetrieval
│   │   └── router.py               # TaskRouter (D17)
│   ├── src/guardians/              # Guardian 进程入口
│   ├── src/worker/                 # Worker 执行封装
│   └── packages/harness/           # DeerFlow 核心库 (复用)
├── swarm/                          # 新增模块
│   ├── message_bus/                # Redis Streams 客户端
│   ├── taskpool/                   # SQLite 存储 + 硬件自适应
│   ├── memory/                     # Memory Engine (检索/合并)
│   ├── summary/                    # Summary Engine (3级摘要)
│   └── monitor/                    # MonitorFlow 独立进程
└── data/
    ├── taskpool.db                 # SQLite 主库
    └── outputs/                    # FileBrowser 映射源
```

---

## 七、技术选型总结

| 组件 | 选型 | 理由 |
|------|------|------|
| 核心框架 | DeerFlow 2.0 (LangGraph) | 成熟的 Lead Agent + Middleware Chain 基础设施 |
| 中间件链 | 13 层 | 覆盖 ThreadData, Memory, Acceptance 等关键层 |
| 消息总线 | Redis Streams | XADD/XREADGROUP/XACK，消费组，死信重试 |
| 数据存储 | SQLite + Redis | SQLite 持久化查询，Redis 运行时状态/记忆/子任务 |
| 记忆引擎 | Redis JSON + 向量检索 (可选) | 标签/向量双模式，Top-K 注入 |
| 监控 | MonitorFlow 独立进程 | psutil + 心跳检测 + 告警 |
| 文件交付 | FileBrowser | 目录映射公网 URL，免登录预览/下载 |
| 外部服务 | comfyUI / seedance + 容错链 | 超时 + 降级 fallback |
| 配置管理 | 主从 YAML + soul.md | ConfigHotReloader 热重载 |

---

## 八、实施路线图

### ✅ 已定稿 (架构与逻辑)

- [x] Origin-X + 隔离执行 + 禁止群聊模式
- [x] 20 项决策记录 (D01-D20)
- [x] 13 层中间件链 + 事实查询防幻觉
- [x] Redis Streams 完整 Pub/Sub 拓扑
- [x] 四层记忆隔离 + 检索加载 + 三级摘要
- [x] 任务类型识别路由 (直派/链式/并行)
- [x] 异步并发控制 + 三级中断 + DAG 编排
- [x] 工具防爆截断 (D18) + 死循环熔断 (D20)
- [x] 全链路 JSON 流转验证 (12 Phase)
- [x] RAG 引擎接口契约预留

### 🛠 待编码 (Implementation)

- [ ] `MessageBus` 客户端 (XADD/XREADGROUP/XACK)
- [ ] `TaskRouter` 与 `config.yaml` 解析器 (三级匹配)
- [ ] Guardian 进程骨架 + `DAGScheduler` + `asyncio.Semaphore`
- [ ] Memory Engine (Redis JSON + 向量/标签检索)
- [ ] Summary Engine (LLM Prompt 模板 + 结构化输出)
- [ ] `truncate_tool_output` + `read_file_chunk` 封装
- [ ] FileBrowser 目录监听与 URL 映射
- [ ] MonitorFlow 独立进程 + `ConfigHotReloader`
- [ ] `FactQueryMiddleware` 与 `AcceptanceMiddleware` 实现
- [ ] `RAGEngineStub` 空实现

### 📅 规划中

- [ ] Agent Manager (自动发现/启停 Guardian)
- [ ] 子实例资源池 (热启动加速)
- [ ] Web UI 控制面板 (进度可视化/手动中断)
- [ ] 端到端集成测试套件
- [ ] RAG 引擎 v2 (Parser + Chunker + Embedding + Vector Store)

---

## 九、核心优势一览

| 维度 | 传统单 Agent | 三和 3And |
|------|-------------|-------------|
| 上下文管理 | 全量加载，容易撑爆 | 按需检索 Top-K + 摘要驱动 |
| 角色专注 | 一个 Agent 干所有事 | 天书调度 + 观澜情报 + 执戈执行 |
| 并发能力 | 线性串行 | DAG 编排 + Semaphore 并发 |
| 容错能力 | 单点失败 | 三级中断 + 容错链 + 独立监控 |
| 资源利用 | 固定配置 | 三档硬件自适应 + 热重载 |
| 用户体验 | 最后丢一个可能很差的结果 | 9 个交互场景，关键节点主动沟通 |

---

> **设计哲学**：决策唯一中心 · 执行完全隔离 · 记忆按需检索 · Token 极致优化
>
> _本文档为 三和 3And v3.5 架构设计文档的博客精编版本。完整版包含 2061 行详细实现代码、全链路 JSON 数据流转、9 种用户交互场景分析。_
