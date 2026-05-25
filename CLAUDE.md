# 三和 3And v3.5 — 多智能体协作框架

基于 DeerFlow 2.0 (LangGraph) 的"天书-观澜-执戈"三智能体协作系统。

> 完整架构文档: `ARCHITECTURE.md` (2062行, 20项设计决策, 12阶段数据流, 9种用户交互场景)

## 用户要求 (必须遵守)

1. **系统必须能跑起来** — `python main.py test` 必须通过，全流程无报错
2. **所有测试必须通过** — `pytest tests/ -v` 必须 100% 通过，不容许 failing test
3. **全流程闭环** — 天书→路由→派发→验收 的完整链路可验证
4. **修改代码后必须重新验证** — 任何改动后跑 `python main.py test && python3 -m pytest tests/ -v`

## 快速命令

```bash
cd /path/to/3and
python main.py test              # Demo 测试 (无需 Redis/LLM，离线验证全链路)
python3 -m pytest tests/ -v      # 全部测试 (123个)
python main.py                   # 启动完整系统 (需要 Redis)
```

## 环境约束

- **Python 3.8** — 不支持 `X | Y` union 语法和 `list[X]` 泛型，所有文件已加 `from __future__ import annotations`
- **无 sudo** — 依赖用 `python3 -m pip install --user` 安装
- **Redis 可选** — test 模式不依赖 Redis；完整模式需要 `redis://localhost:6379`
- **pip 曾损坏** — 系统 pyopenssl 与 cryptography 不兼容，已用 `get-pip.py` 重新引导。若再次损坏：`curl -s https://bootstrap.pypa.io/pip/3.8/get-pip.py | python3`

---

## 一、架构全景

```
用户 → Origin-X (天书) — 中央决策，13层中间件链，唯一的记忆写入/验收中心
         │
         │ Redis Streams (8主题，消费组模式)
         ├──────────────┬──────────────┐
         ▼              ▼              ▼
    Vanguard-S      IronClad       扩展 Guardian
    (观澜·情报)     (执戈·多技能)    (动态插拔)
    常驻进程         常驻进程         独立记忆/配置
    decompose→       decompose→      decompose→
    DAG调度→         DAG调度→        DAG调度→
    Worker池         Worker池        Worker池

侧边支撑: MemoryEngine | SummaryEngine | TaskPool(SQLite+Redis) | MonitorFlow | FileBrowser | RAGEngine(v2预留)
```

### 20项设计决策 (D01-D20)

| # | 决策 | 要点 |
|---|------|------|
| D01 | 基础框架 | DeerFlow 2.0 `make_lead_agent` 二次开发 |
| D02 | 中间件链 | 12层保留 + 1层新增 = 13层，裁剪 Guardrail/LoopDetection |
| D03 | 消息通道 | Redis Streams，解耦 Origin-X 与 Guardian |
| D04 | 同步模型 | 异步执行 + 关键路径 ACK 确认 |
| D05 | 执行模型 | Origin-X(调度) → Guardian(常驻分解) → Worker(按需执行) |
| D06 | 跨Agent通信 | 严禁直连，必须经 Origin-X 路由中转 |
| D07 | TaskPool存储 | SQLite(主表) + Redis Hash(子任务/运行时状态) |
| D08 | 监控部署 | MonitorFlow 独立进程，Origin-X挂掉仍可检测心跳 |
| D09 | 配置格式 | config.yaml(主) + agents/{id}/config.local.yaml(从) + soul.md |
| D10 | 置信度评估 | Guardian自评 + Origin-X复核 + 来源渠道优先级加成 |
| D11 | 质量评分 | 按 task_type 独立定义维度与权重 |
| D12 | 记忆架构 | Global/Domain/Skill/Ephemeral 三层隔离 |
| D13 | 结果交付 | FileBrowser 目录映射公网URL + 多类型MIME预览 |
| D14 | 子任务中断 | 三级：消息层 → asyncio.Task.cancel() → 沙箱进程kill |
| D15 | 硬件自适应 | 三档检测(低/中/高) + 运行时热重载 |
| D16 | 执戈技能 | 6大技能统一注册(code/web/image/audio/data/doc) |
| D17 | 任务路由 | 三级匹配(短语>正则>关键词)，直派/链式/并行 |
| D18 | 工具截断 | 返回值超Token阈值强制截断 + read_file_chunk每次≤100行 |
| D19 | 子任务编排 | Guardian内DAG解析，depends_on声明依赖，最多10节点 |
| D20 | 死循环熔断 | Subagent max_turns=15硬限制 + timeout_seconds=300兜底 |

---

## 二、天书 Origin-X — 13层中间件链

**顺序不可变更**，尤其是 Clarification 必须在最后：

```
ThreadData → Uploads → Sandbox → DanglingToolCall → Summarization
→ Todo → Title → Memory(全局检索) → FactQuery(防幻觉)
→ ViewImage → DeferredToolFilter → SubagentLimit
→ Acceptance(验收) → Clarification(最后!)
```

### 关键设计约束

1. **ClarificationMiddleware 必须在最后** — 拦截澄清请求并中断执行流
2. **AcceptanceMiddleware** 在 SubagentLimit 之后、Clarification 之前 — 只验收子Agent结果，不拦截用户输入
3. **MemoryMiddleware** 异步检索 Top-3 相关片段注入 SystemMessage，不阻塞主流程
4. **TitleMiddleware** 自动生成对话标题，用户必须能区分不同会话（不可裁剪）
5. FactQueryMiddleware 自动拦截状态/配置类提问，查询 SQLite/Redis 注入真实数据防幻觉

### 任务路由 (D17)

三级优先级匹配：**精确短语 > 正则 > 关键词**，取最高分。匹配不上则 fallback 到天书 LLM 自主决策。

```
simple_qa          → 天书直接回答
intelligence        → 直派观澜
code/web/img/audio  → 直派执戈 (跳过观澜)
research_then_web   → 链式: 观澜 → 验收 → 执戈
parallel            → 并行派发
```

---

## 三、消息总线 — 8主题 Redis Streams

| Stream | 生产者 | 消费者组 | 用途 |
|--------|--------|----------|------|
| `tasks.dispatch` | 天书 | guardians | 派发主任务/链式步骤 |
| `tasks.ack` | Guardian | origin-x | 接收确认+预估时间 |
| `tasks.progress` | Guardian/Worker | origin-x | 实时进度推送 |
| `tasks.complete` | Guardian | origin-x | 任务完成+摘要+链接 |
| `tasks.failed` | Guardian | origin-x | 失败归档 |
| `tasks.subtask` | Guardian | subtask-workers | 子任务派发 |
| `tasks.interrupt` | 天书/用户 | guardians | 强制中断信号 |
| `agents.heartbeat` | 所有进程 | monitor | 心跳保活 |

---

## 四、记忆与摘要

### 三层记忆隔离 (D12)

| 层级 | Key | 内容 | 读写权限 |
|------|-----|------|----------|
| Global | `mem:global` | 用户偏好、项目目标、跨Agent历史 | 天书读写，其他只读 |
| Domain | `mem:vanguard` | 权威数据源、历史报告摘要、避坑指南 | 观澜读写，天书监督 |
| Skill | `mem:ironclad` | 代码规范、服务器配置 | 执戈读写，天书监督 |
| Ephemeral | 进程内存 | 当前Worker中间变量 | Worker私有，任务结束销毁 |

### 检索加载核心逻辑

绝不全量加载记忆。分三步：**意图提取 → 相似度检索 → Top-K注入**。轻量模式用关键词匹配（tags 3x权重 > key 2x > value 1x），向量模式用 FAISS/RedisVL。

### 三级摘要架构

1. **上下文摘要**: Token>80%触发滑动窗口压缩，保留最近3轮
2. **结果摘要**: Guardian完成后LLM生成结构化JSON(Summary+KeyFacts+Links)，**链式传递只传此JSON不传原文**
3. **记忆摘要**: 异步ConsolidateMemory，提取新事实/偏好/教训写入对应层级

### 链式按需加载 (Lazy Loading)

执戈只接收 `summary + key_facts`，需具体数据时主动 `read_file(data_links.full_report)`。不把5000字原文塞进Prompt。

---

## 五、Guardian 与调度

### 职责
常驻进程：加载专属记忆 → 匹配技能 → 分解子任务 → asyncio.Semaphore控制并发 → 监听`tasks.interrupt` → 汇总生成摘要 → 发布`tasks.complete`

### 关键约束

1. **防递归**: max_subagent_depth=2，Worker严禁派发子子任务
2. **工具剥离**: 创建Worker时移除task/delegate/dispatch类工具
3. **中断安全**: interrupt()必须返回中间结果
4. **DAG最多10节点**: 超过拆分，检测循环依赖立即拒绝
5. **子任务失败**: 所有依赖它的后续任务自动取消

---

## 六、硬件自适应 (D15)

| 档位 | CPU/内存 | max_concurrent | heartbeat | ack_timeout |
|------|----------|----------------|-----------|-------------|
| Low | ≤4核 OR ≤8GB | 3 | 90s | 60s |
| Mid | ≤8核 OR ≤16GB | 10 | 60s | 30s |
| High | >8核 AND >16GB | 30 | 30s | 15s |

降档：CPU>90% AND 内存>85%，连续2次。升档：CPU<50% AND 内存<60%，连续3次。不允许降到1并发。

---

## 七、用户交互场景 (I1-I9)

| # | 场景 | 类型 | 超时策略 |
|---|------|------|---------|
| I1 | 任务澄清 | 天书→用户提问 | 2分钟→自主决策 |
| I2 | 能力边界 | 说明限制+替代方案 | 等待用户确认 |
| I3 | 高风险操作 | 告知风险+请求确认 | 3分钟→取消操作 |
| I4 | 低置信度(confidence<0.6) | 通知即可，不阻塞 | — |
| I5 | 执行中补充信息 | 请求补充 | 3分钟→使用默认值 |
| I6 | 质量低预警(quality<60) | 通知即可，不阻塞 | — |
| I7 | 重做失败(重试2次后) | 说明原因+建议人工 | 等待用户决定 |
| I8 | 成本预警(>$1或超预估200%) | 告知花费 | 2分钟→继续执行 |
| I9 | 链式里程碑确认 | 汇报+请求确认 | 5+5分钟→自动STOP |

交互频率上限：同一任务5分钟内最多3次交互。所有交互写入 task_events 表可追溯。

---

## 八、全链路数据流 (12阶段)

以 `"调研2024年AI趋势并生成可视化报告网页"` → `research_then_web` (链式) 为例：

```
Phase 1:  用户提交 → 天书TaskRouter识别 (匹配分数>30, route_type=chain)
Phase 2:  天书创建任务 → 写入SQLite tasks + task_events
Phase 3:  天书派发观澜 → 更新SQLite + 发布Redis tasks.dispatch + 写运行时Hash
Phase 4:  观澜接收 → 检索记忆 → ACK → 拆解3个子任务(st-001/st-002/st-003)
Phase 5:  观澜DAG调度 → st-001/st-002并行派发 → st-003依赖前两者
Phase 6:  Worker执行+进度推送 → tasks.progress + subtask:{id} Hash
Phase 7:  观澜汇总 → Summary引擎生成结果级摘要 → 发布tasks.complete(只带摘要!)
Phase 8:  天书验收 → AcceptanceMiddleware评估 → 链式里程碑汇报用户确认(HITL)
Phase 9:  天书派发执戈 → 注入chain_context(summary+key_facts+data_links)
Phase 10: 执戈执行 → 检索记忆+技能加载+LazyLoading分解子任务
Phase 11: 执戈完成 → 文件交付(tasks.complete含deliverables+confidence+quality)
Phase 12: 天书最终验收 → 记忆沉淀(ConsolidateMemory) → 推送用户
```

---

## 九、已修复的关键 Bug (不要回退)

| 文件 | 修复内容 | 级别 |
|------|---------|------|
| `swarm/worker/executor.py` | 添加 `memory_engine` 参数，修复 TypeError | CRITICAL |
| `backend/.../fact_query.py` | `ctx.thread_data` 从属性访问改为 dict 访问 | CRITICAL |
| `swarm/memory/engine.py` | 添加 `asyncio.Lock` 防读写竞态 + `from __future__ import annotations` | CRITICAL |
| `swarm/guardians/scheduler.py` | 保存Task引用防静默失败；延迟创建asyncio对象至run_all() | CRITICAL |
| `swarm/utils/file_browser.py` | 添加 `_sanitize()` 防路径遍历 | HIGH |
| `swarm/taskpool/pool.py` | 添加 SQL 列名白名单 `_ALLOWED_COLUMNS` | HIGH |
| `swarm/guardians/guardian.py` | 中断只取消子任务不杀整个Guardian进程 | HIGH |
| `swarm/message_bus/bus.py` | 暴露 `redis_client` 公共属性 (原外部直接访问`_redis`) | MEDIUM |

## 关键目录

```
swarm/           — 核心库 (message_bus/ taskpool/ memory/ summary/ guardians/ monitor/ route_engine/ toolkit/ utils/)
backend/         — 智能体实现 (agents/origin_x/ guardians/ worker/)
tests/           — 123个测试，覆盖所有模块
config.yaml      — 主配置 (System, Agents, TaskTypes, Monitor)
main.py          — 入口：demo_test()离线模式 / SanheDemo.start()完整模式
ARCHITECTURE.md  — 完整架构设计文档 (2062行)
```

## 代码修改原则

- 不引入 Python 3.10+ 语法 (`X | Y`, `list[X]` 等)
- 异步对象 (Semaphore, Event, Lock) 必须在运行中的 event loop 内创建，不能在 `__init__` 中创建
- TaskPool SQL 操作必须通过 `update_task()` 的列名白名单
- 文件路径必须通过 `FileBrowser._sanitize()` 消毒
- 修改后跑测试验证：`python main.py test && python3 -m pytest tests/ -v`
- 中间件顺序不可变更，尤其是 Clarification 必须在最后
- 跨Agent通信严禁直连，必须经 Origin-X 路由中转
- 链式传递只传 Summary+KeyFacts+Links，不传原文
- Worker 执行 max_turns=15 硬限制 + timeout_seconds=300 兜底
