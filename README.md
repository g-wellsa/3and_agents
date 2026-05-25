```markdown
# 三和 3And — 天书·观澜·执戈

<p align="center">
  <strong>一句话雇佣一个 AI 团队。你说需求，三个 AI 专家自动分工协作，验收交付。</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/tests-123%20passed-green" alt="Tests">
  <img src="https://img.shields.io/badge/python-3.8%2B-blue" alt="Python">
  <img src="https://img.shields.io/badge/license-MIT-brightgreen" alt="License">
  <img src="https://img.shields.io/badge/DeepSeek-deepseek--chat-purple" alt="Model">
</p>

---

## 这是什么？

当前 AI 工具都是"一个人干活"——你问一句，它回一句。**三和 3And 让 AI 变成一个团队**：你说一句话，天书(调度官)识别意图并派活，观澜(情报官)做调研分析，执戈(执行官)写代码做网页做游戏——三个 AI 角色自动分工、并行工作、互相验收、交付成果。

> 从"AI 玩具"到"AI 工具"的关键一步：每份产出附带置信度和质量评分，企业可用。

```mermaid
graph LR
    A[👤 用户] -->|"帮我调研AI趋势并生成落地页"| B[天书 Origin-X]
    B -->|路由识别| C{任务类型?}
    C -->|情报调研| D[观澜 Vanguard-S]
    C -->|代码/网页/游戏| E[执戈 IronClad]
    C -->|简单问答| B
    D -->|分解→Worker→汇总| F[情报报告]
    E -->|分解→Worker→生成| G["代码/网页/游戏"]
    F --> H[天书验收]
    G --> H
    H -->|置信度+质量评分| I[👤 交付用户]
```

---

## 快速开始

```bash
git clone https://github.com/example/sanhe.git && cd sanhe
pip install -r requirements.txt
export DEEPSEEK_API_KEY="sk-your-key"
python3 web_ui.py
# 打开 http://localhost:7860
```

输入任何任务——市场调研、网页生成、数据分析、小游戏——都能看到完整的三智能体协作链路。

---

## 三智能体角色

| 智能体 | 身份 | 职责 | 典型产出 |
|--------|------|------|---------|
| **天书 Origin-X** | 决策中心 | 路由识别、任务创建、验收评估、记忆沉淀 | 任务链路追踪、置信度报告 |
| **观澜 Vanguard-S** | 情报官 | 市场调研、行业分析、竞品情报 | 结构化研报 (Markdown) |
| **执戈 IronClad** | 执行官 | 代码开发、网页生成、游戏开发、数据处理 | HTML/CSS/Python/游戏 |

## 12 阶段任务管线

```mermaid
sequenceDiagram
    actor User
    participant 天书 as "天书 (Origin-X)"
    participant TaskPool as "SQLite TaskPool"
    participant Redis as "Redis Streams"
    participant Guardian as "观澜/执戈"
    participant Worker as "Worker池"
    participant LLM as "DeepSeek"

    User->>天书: 提交任务
    天书->>天书: TaskRouter 三级匹配 (短语>正则>关键词)
    天书->>TaskPool: 创建任务记录
    天书->>Redis: 派发 → tasks.dispatch
    Redis->>Guardian: 消费任务
    Guardian->>Redis: ACK 确认
    Guardian->>Guardian: DAG 分解子任务 (最多10节点)
    Guardian->>Redis: 派发 → tasks.subtask
    Redis->>Worker: 消费子任务
    Worker->>LLM: 调用 DeepSeek 执行
    LLM-->>Worker: 返回结果
    Worker->>Redis: 进度推送 → tasks.progress
    Worker->>Redis: 完成 → tasks.complete
    Redis->>Guardian: 汇总摘要
    Guardian->>Redis: 提交最终结果
    Redis->>天书: 消费完成消息
    天书->>天书: 验收评估 (置信度+质量评分)
    天书->>User: 交付结果 + FileBrowser URL
```

## 消息总线 — 8 主题 Redis Streams

```mermaid
graph TB
    subgraph 生产者
        T["天书 Origin-X"]
        G["Guardian 观澜/执戈"]
        W["Worker"]
        U["用户/系统"]
    end
    subgraph Redis Streams
        S1["tasks.dispatch"]
        S2["tasks.ack"]
        S3["tasks.progress"]
        S4["tasks.complete"]
        S5["tasks.failed"]
        S6["tasks.subtask"]
        S7["tasks.interrupt"]
        S8["agents.heartbeat"]
    end
    subgraph 消费者
        C1["Guardian"]
        C2["天书"]
        C3["Worker"]
        C4["Monitor"]
    end
    T -->|派发任务| S1 --> C1
    C1 -->|确认接收| S2 --> T
    G -->|实时进度| S3 --> T
    W -->|实时进度| S3
    G -->|完成+摘要| S4 --> T
    G -->|失败归档| S5 --> T
    G -->|子任务| S6 --> C3
    T -->|中断信号| S7 --> C1
    U -->|中断信号| S7
    T -.->|心跳| S8
    G -.->|心跳| S8
    W -.->|心跳| S8
    S8 --> C4
```

## 企业应用场景

| 场景 | 一句话输入 | 产出 | 价值 |
|------|-----------|------|------|
| 市场情报 | "调研2024年中国AI大模型竞争格局" | 结构化 Markdown 研报 | 2天→3分钟 |
| 产品落地页 | "生成AI客服SaaS销售落地页" | 响应式 HTML+CSS | 找外包3天→30秒 |
| 工具脚本 | "写Python数据清洗脚本" | 完整 .py 文件 | 等BI排期→即时 |
| 品牌游戏 | "写一个太空射击小游戏" | 可玩 HTML5 Canvas | 工作室报价→一句话 |

运行完整演示：`python3 demo_enterprise.py`

## 系统架构

```mermaid
graph TB
    subgraph 用户层
        UI[Web UI / Gradio]
        CLI[命令行 / main.py]
    end
    subgraph 决策层
        OX[天书 Origin-X]
        MW[13层中间件链]
        TR[TaskRouter 三级匹配]
        AC[Acceptance 验收]
    end
    subgraph 消息层
        RS[Redis Streams 8主题]
    end
    subgraph 执行层
        VS[观澜 Vanguard-S]
        IC[执戈 IronClad]
        DAG[DAG 调度器]
        WP[Worker 池]
    end
    subgraph 持久层
        SL[SQLite TaskPool]
        ME[Memory 三层记忆]
        SE[Summary 摘要引擎]
    end
    subgraph 外部
        DS[DeepSeek API]
        FB["FileBrowser :7861"]
    end
    UI --> OX
    CLI --> OX
    OX --> MW
    MW --> TR
    MW --> AC
    OX --> RS
    RS --> VS
    RS --> IC
    VS --> DAG
    IC --> DAG
    DAG --> WP
    WP --> DS
    WP --> FB
    OX --> SL
    OX --> ME
    VS --> SE
    IC --> SE
```

## 安装部署

### Python 原生（无需 Redis，开箱即用）

```bash
git clone https://github.com/example/sanhe.git && cd sanhe
pip install -r requirements.txt
export DEEPSEEK_API_KEY="sk-your-key"
python3 web_ui.py          # Web UI 模式
# 或
python3 main.py test       # 离线测试模式
```

### Docker 完整模式（含 Redis 消息总线）

```bash
cp .env.example .env       # 编辑填入 DEEPSEEK_API_KEY
docker compose up -d
# Web UI: http://localhost:7860
# 文件服务: http://localhost:7861
```

### 环境变量

| 变量 | 必填 | 默认值 |
|------|------|--------|
| `DEEPSEEK_API_KEY` | ✅ | - |
| `DEEPSEEK_BASE_URL` | - | `https://api.deepseek.com/v1` |
| `DEEPSEEK_MODEL` | - | `deepseek-chat` |
| `REDIS_URL` | - | `redis://localhost:6379` |

## 项目结构

```
sanhe/
├── web_ui.py                   # Gradio Web UI (推荐入口)
├── main.py                     # 完整模式 (SanheDemo)
├── demo_full.py                # 离线全流程演示
├── demo_enterprise.py          # 4个企业案例
├── config.example.yaml         # 配置模板 → cp 为 config.yaml
│
├── swarm/                      # 核心框架 (11模块)
│   ├── route_engine/           # 三级匹配路由器 (短语>正则>关键词)
│   ├── guardians/              # Guardian 常驻 + DAG 调度
│   ├── worker/                 # Worker 执行器 (DeepSeek)
│   ├── message_bus/            # Redis Streams 消息总线
│   ├── taskpool/               # SQLite 任务池 + 硬件自适应
│   ├── memory/                 # 三层记忆引擎
│   ├── summary/                # 摘要引擎
│   ├── llm/                    # LLM 工厂 (仅读环境变量)
│   ├── monitor/                # 心跳监控
│   ├── toolkit/                # Token 截断保护
│   └── utils/                  # FileBrowser, RAG, Config
│
├── backend/src/agents/         # 天书 13层中间件链
├── agents/                     # 智能体 soul.md 角色定义
├── skills/                     # Agent 技能包
├── tests/                      # 123 测试 (100% PASS)
└── data/outputs/               # 文件交付目录
```

## 开发

```bash
python3 main.py test                    # 离线全链路验证
python3 -m pytest tests/ -v            # 123 测试
python3 -m pytest tests/ --cov=swarm   # 含覆盖率
```

添加新任务类型只需3步：在 `config.yaml` 注册规则 → 在 `executor.py` 添加 Prompt → 在 `web_ui.py` 添加名称。

## 文档

| 文档 | 内容 |
|------|------|
| [ARCHITECTURE.md](ARCHITECTURE.md) | 架构设计: 20项决策、12阶段数据流、5层类图 |
| [DEPLOY-GUIDE.md](DEPLOY-GUIDE.md) | 部署教程: systemd、Docker、生产运维 |
| [demo_enterprise.py](demo_enterprise.py) | 4个企业案例可执行代码 |
| [config.example.yaml](config.example.yaml) | 完整配置模板 |

## License

MIT — 详见 [LICENSE](LICENSE)
```