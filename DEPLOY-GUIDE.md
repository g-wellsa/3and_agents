# 三和 3And — 部署运行教程

> **架构**：天书 (Origin-X) + 观澜 (Vanguard-S) + 执戈 (Ironclad)
> **基础**：DeerFlow 2.0 (LangGraph) 二次开发
> **运行时**：Python 3.12 + Redis 7 + SQLite
> **硬件**：最低 4 核 / 8GB，推荐 8 核 / 16GB+

---

## 目录

- [一、环境准备](#一环境准备)
- [二、安装依赖](#二安装依赖)
- [三、配置文件](#三配置文件)
- [四、启动系统](#四启动系统)
- [五、快速测试](#五快速测试)
- [六、Docker 部署](#六docker-部署)
- [七、独立进程部署（生产）](#七独立进程部署生产)
- [八、常见问题排查](#八常见问题排查)
- [九、监控与运维](#九监控与运维)

---

## 一、环境准备

### 1.1 系统要求

| 组件 | 最低要求 | 推荐配置 |
|------|---------|----------|
| CPU | 4 核 | 8 核+ |
| 内存 | 8 GB | 16 GB+ |
| 磁盘 | 20 GB | 50 GB+ |
| Python | 3.12 | 3.12 |
| Redis | 6+ | 7 |
| 系统 | Linux (ARM/x86) | Ubuntu 22.04+ |

### 1.2 确认 Python 版本

```bash
python3 --version
# 应输出 Python 3.12.x
```

如果版本不符，使用 pyenv 或系统包管理器安装：

```bash
# Ubuntu
sudo apt update
sudo apt install python3.12 python3.12-venv python3.12-dev
```

### 1.3 确认 Redis 可用

```bash
# 检查 Redis 是否运行
redis-cli ping
# 应返回 PONG

# 如果未安装
sudo apt install redis-server
sudo systemctl start redis-server
sudo systemctl enable redis-server
```

### 1.4 网络要求

- **OpenAI API**：`api.openai.com`（或其他 LLM API）
- **情报采集**：需要外网访问权限（web_search / web_fetch）

---

## 二、安装依赖

### 2.1 进入项目目录

```bash
cd /path/to/sanhe
```

### 2.2 创建虚拟环境（推荐）

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2.3 安装 Python 依赖

```bash
pip install -r requirements.txt
```

**依赖清单：**

| 类别 | 包 | 用途 |
|------|-----|------|
| 消息总线 | redis, aioredis, hiredis | Redis Streams 异步消息 |
| 数据库 | aiosqlite | SQLite 异步访问 |
| 监控 | psutil | CPU/内存检测 |
| Token | tiktoken | 工具输出截断 |
| 配置 | pyyaml, pydantic, pydantic-settings | YAML/配置解析 |
| 测试 | pytest, pytest-asyncio, pytest-cov, fakeredis | 单元测试 |
| DeerFlow | langgraph, langchain 系列 | AI Agent 框架 |

### 2.4 安装 DeerFlow 核心库

```bash
# 进入 DeerFlow 目录
cd deer-flow/backend

# 使用 uv 安装（推荐）
# 如果未安装 uv: pip install uv
uv sync

# 或使用 pip
pip install -e packages/harness
```

### 2.5 验证安装

```bash
# 运行测试套件
cd /path/to/sanhe
python -m pytest tests/ -v --tb=short

# 应看到 105+ 个测试通过
```

---

## 三、配置文件

### 3.1 主配置文件 `config.yaml`

```bash
# 从模板复制
cp config.example.yaml config.yaml
```

编辑 `config.yaml`：

```yaml
system:
  name: sanhe
  version: "0.1.0"
  log_level: INFO        # DEBUG / INFO / WARNING / ERROR

redis:
  url: redis://localhost:6379   # Redis 连接地址

database:
  path: data/taskpool.db        # SQLite 数据库路径

# 监控配置
monitor:
  heartbeat_interval: 60        # 心跳间隔（秒）
  ack_timeout: 30               # ACK 超时（秒）
  max_concurrent: 10            # 最大并发数（会被硬件自适应覆盖）

# Agent 定义
agents:
  origin-x:
    model: gpt-4o              # 天书使用的模型
    max_turns: 50              # 最大对话轮次
    max_concurrent_subagents: 5  # 最大并发子Agent
    description: "Origin-X - 调度中心"
    acceptance:
      min_confidence: 0.5      # 最低置信度
      min_quality: 60          # 最低质量分

  vanguard-s:
    model: gpt-4o              # 观澜使用的模型
    max_workers: 5             # 最大并发 Worker

  ironclad:
    model: gpt-4o              # 执戈使用的模型
    max_workers: 5             # 最大并发 Worker

# 任务类型定义（按需调整关键词）
task_types:
  intelligence:
    agent: vanguard-s
    route_type: direct
    phrases: ["市场调研", "行业分析"]
    keywords: ["调研", "情报", "市场", "趋势"]

  code_development:
    agent: ironclad
    route_type: direct
    phrases: ["写代码", "开发功能"]
    keywords: ["代码", "开发", "编程"]

  web_development:
    agent: ironclad
    route_type: direct
    phrases: ["生成网页", "创建网站"]
    keywords: ["网页", "网站", "HTML", "前端"]

  research_then_web:
    route_type: chain
    chain_steps:
      - agent: vanguard-s
        task_type: intelligence
        input_from: null
      - agent: ironclad
        task_type: web_development
        input_from: previous

# 文件浏览器
file_browser:
  base_dir: data/outputs
  public_url: https://your-domain.com/outputs
```

### 3.2 Agent 本地配置

**观澜** `agents/vanguard-s/config.local.yaml`：

```yaml
model: gpt-4o
max_workers: 5
tool_groups:
  - web_search
  - web_fetch
  - read_file
  - write_file
skills:
  - web_search
  - intelligence_analysis
```

**执戈** `agents/ironclad/config.local.yaml`：

```yaml
model: gpt-4o
max_workers: 5
tool_groups:
  - read_file
  - write_file
  - bash
  - read_file_chunk
skills:
  - code_development
  - image_processing
  - web_development
  - data_processing
```

### 3.3 LLM API 密钥配置

DeerFlow 需要配置 LLM 提供商。编辑 `deer-flow/backend/.env`：

```bash
# OpenAI
OPENAI_API_KEY=sk-your-key-here
OPENAI_API_BASE=https://api.openai.com/v1

# 或使用国内代理
OPENAI_API_BASE=https://your-proxy.com/v1

# 其他可选
ANTHROPIC_API_KEY=sk-ant-your-key
GOOGLE_API_KEY=your-google-key
```

---

## 四、启动系统

### 4.1 快速启动（Demo 模式）

最简单的启动方式，所有组件在一个进程中运行：

```bash
cd /path/to/sanhe
source .venv/bin/activate   # 如果用了虚拟环境

python main.py
```

启动后日志：

```
============================================================
三和 3And Demo 启动中...
============================================================
硬件档位: mid
Guardian registered: vanguard-s (workers=5)
Guardian registered: ironclad (workers=5)
============================================================
所有组件初始化完成!
============================================================
Demo 运行中... (Ctrl+C 停止)
```

### 4.2 快捷测试（不启动常驻进程）

只做路由 + 任务创建测试：

```bash
python main.py test
```

### 4.3 停止系统

```
Ctrl+C
```

---

## 五、快速测试

### 5.1 路由测试

```python
python3 -c "
from swarm.route_engine.router import TaskRouter, TaskTypeConfig

router = TaskRouter()
router.register(TaskTypeConfig(
    name='intelligence',
    keywords=['调研', '情报', '市场', '趋势'],
    phrases=['市场调研', '行业分析'],
    agent='vanguard-s',
    route_type='direct'
))

result = router.route('帮我调研2024年AI趋势')
print(f'匹配类型: {result.matched_type}')
print(f'路由类型: {result.route_type}')
print(f'分发目标: {result.dispatch_to}')
"
```

期望输出：
```
匹配类型: intelligence
路由类型: direct
分发目标: vanguard-s
```

### 5.2 工具截断测试

```python
python3 -c "
from swarm.toolkit.truncation import truncate_tool_output
long_text = '测试数据 ' * 5000
result = truncate_tool_output('read_file', long_text, max_tokens=1000)
print(f'原始: {len(long_text)} chars, 截断后: {len(result)} chars')
print('截断警告' in result)
"
```

### 5.3 TaskPool 测试

```python
python3 -c "
from swarm.taskpool.pool import TaskPool, TaskRecord

pool = TaskPool(db_path='data/taskpool.db')
pool.connect()

task = TaskRecord(
    id='test-001',
    name='测试任务',
    describe='验证 TaskPool 功能',
    demand='验证创建和查询',
    task_type='simple_qa',
    creator='admin'
)
pool.create_task(task)
print(f'创建成功: {pool.get_task(\"test-001\").name}')
pool.close()
"
```

### 5.4 运行完整测试套件

```bash
cd /path/to/sanhe
python -m pytest tests/ -v
```

---

## 六、Docker 部署

### 6.1 单命令启动

```bash
cd /path/to/sanhe
docker-compose up -d
```

这会启动：
- Redis 7（数据持久化到 `redis_data` 卷）
- 三和 3And（依赖 Redis）

### 6.2 查看日志

```bash
docker-compose logs -f sanhe-demo
```

### 6.3 停止

```bash
docker-compose down
```

### 6.4 带环境变量启动

```bash
# 创建 .env 文件
echo "OPENAI_API_KEY=sk-your-key" > .env
echo "REDIS_URL=redis://redis:6379" >> .env

docker-compose up -d
```

---

## 七、独立进程部署（生产）

生产环境建议每个组件独立运行，支持独立重启和监控。

### 7.1 目录结构

```
/opt/sanhe/
├── swarm/            # 核心模块
├── backend/          # DeerFlow 二次开发
├── config.yaml       # 主配置
├── agents/           # Agent 配置
├── data/             # 数据库和输出
└── logs/             # 日志目录
```

### 7.2 启动 Redis

```bash
# 方式 1：系统包
sudo systemctl start redis-server

# 方式 2：Docker
docker run -d --name sanhe-redis \
  -p 6379:6379 \
  -v /opt/sanhe/redis-data:/data \
  redis:7-alpine \
  redis-server --appendonly yes
```

### 7.3 启动天书 (Origin-X)

```bash
cd /opt/sanhe
source .venv/bin/activate

# 天书通过 main.py 统一启动，包含：
# - 硬件检测
# - 消息总线连接
# - TaskPool 初始化
# - 路由注册
# - Guardian 进程注册
# - Monitor 启动

python main.py > logs/origin-x.log 2>&1 &
echo $! > logs/origin-x.pid
```

### 7.4 独立启动 Guardian 进程

```bash
# 观澜
python backend/src/guardians/runner.py \
  --agent vanguard-s \
  --redis redis://localhost:6379 \
  --workers 5 \
  > logs/vanguard-s.log 2>&1 &
echo $! > logs/vanguard-s.pid

# 执戈
python backend/src/guardians/runner.py \
  --agent ironclad \
  --redis redis://localhost:6379 \
  --workers 5 \
  > logs/ironclad.log 2>&1 &
echo $! > logs/ironclad.pid
```

### 7.5 独立启动 MonitorFlow

```bash
# 单独启动监控（需另外写启动脚本）
python -c "
import asyncio
from swarm.message_bus.bus import MessageBus
from swarm.monitor.monitor import MonitorFlow

async def main():
    bus = MessageBus(redis_url='redis://localhost:6379')
    await bus.connect()
    monitor = MonitorFlow(
        message_bus=bus,
        heartbeat_interval=60,
        ack_timeout=30,
        max_concurrent=10
    )
    try:
        await monitor.start()
    except KeyboardInterrupt:
        await monitor.stop()
        await bus.close()

asyncio.run(main())
" > logs/monitor.log 2>&1 &
```

### 7.6 Systemd 服务（推荐生产使用）

**创建服务文件：**

```bash
# /etc/systemd/system/sanhe-origin-x.service
[Unit]
Description=三和 3And - Origin-X (天书调度中心)
After=network.target redis-server.service
Wants=redis-server.service

[Service]
Type=simple
User=cat
WorkingDirectory=/opt/sanhe
ExecStart=/opt/sanhe/.venv/bin/python main.py
Restart=always
RestartSec=10
StandardOutput=append:/opt/sanhe/logs/origin-x.log
StandardError=append:/opt/sanhe/logs/origin-x-error.log

[Install]
WantedBy=multi-user.target
```

```bash
# /etc/systemd/system/sanhe-vanguard-s.service
[Unit]
Description=三和 3And - Vanguard-S (观澜情报官)
After=network.target redis-server.service

[Service]
Type=simple
User=cat
WorkingDirectory=/opt/sanhe
ExecStart=/opt/sanhe/.venv/bin/python backend/src/guardians/runner.py --agent vanguard-s --redis redis://localhost:6379 --workers 5
Restart=always
RestartSec=10
StandardOutput=append:/opt/sanhe/logs/vanguard-s.log

[Install]
WantedBy=multi-user.target
```

```bash
# /etc/systemd/system/sanhe-ironclad.service
[Unit]
Description=三和 3And - Ironclad (执戈执行官)
After=network.target redis-server.service

[Service]
Type=simple
User=cat
WorkingDirectory=/opt/sanhe
ExecStart=/opt/sanhe/.venv/bin/python backend/src/guardians/runner.py --agent ironclad --redis redis://localhost:6379 --workers 5
Restart=always
RestartSec=10
StandardOutput=append:/opt/sanhe/logs/ironclad.log

[Install]
WantedBy=multi-user.target
```

**启用服务：**

```bash
sudo systemctl daemon-reload
sudo systemctl enable sanhe-origin-x
sudo systemctl enable sanhe-vanguard-s
sudo systemctl enable sanhe-ironclad

# 启动
sudo systemctl start sanhe-origin-x
sudo systemctl start sanhe-vanguard-s
sudo systemctl start sanhe-ironclad

# 查看状态
sudo systemctl status sanhe-origin-x

# 查看日志
sudo journalctl -u sanhe-origin-x -f
```

---

## 八、常见问题排查

### 8.1 Redis 连接失败

```
错误: ConnectionError: Error connecting to Redis
```

**排查步骤：**

```bash
# 检查 Redis 是否运行
redis-cli ping

# 检查端口
netstat -tlnp | grep 6379

# 检查防火墙
sudo ufw status | grep 6379

# 测试连接
python3 -c "import redis; r = redis.Redis(); print(r.ping())"
```

### 8.2 LLM API 连接失败

```
错误: OpenAI API 401 / Connection refused
```

**排查步骤：**

```bash
# 确认 .env 文件
cat deer-flow/backend/.env

# 测试 API 连通性
curl -X POST https://api.openai.com/v1/chat/completions \
  -H "Authorization: Bearer $OPENAI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o","messages":[{"role":"user","content":"hello"}]}'
```

### 8.3 硬件自适应异常

```bash
# 查看检测到的硬件档位
python3 -c "
from swarm.taskpool.hardware import HardwareAdaptive
hw = HardwareAdaptive()
tier = hw.detect()
print(f'档位: {tier.value}')
print(f'配置: max_concurrent={hw.config.max_concurrent}')
"
```

### 8.4 测试失败排查

```bash
# 运行单个测试看详情
python -m pytest tests/message_bus/test_bus.py -v -s

# 如果 fakeredis 不兼容
pip install fakeredis[hiredis]
```

### 8.5 数据库锁问题

```
错误: database is locked
```

**解决方案：**

```bash
# 检查是否有多个进程同时写入
fuser data/taskpool.db

# 关闭多余进程
pkill -f "python main.py"

# SQLite WAL 模式提升并发
python3 -c "
import sqlite3
conn = sqlite3.connect('data/taskpool.db')
conn.execute('PRAGMA journal_mode=WAL')
conn.execute('PRAGMA busy_timeout=5000')
conn.close()
"
```

### 8.6 Guardian 进程无响应

```bash
# 检查 Guardian 日志
tail -f logs/vanguard-s.log

# 检查 Redis Stream 消息堆积
redis-cli XLEN tasks.dispatch
redis-cli XLEN tasks.ack

# 重启特定 Guardian
sudo systemctl restart sanhe-vanguard-s
```

---

## 九、监控与运维

### 9.1 日志查看

```bash
# 所有组件日志
tail -f logs/origin-x.log
tail -f logs/vanguard-s.log
tail -f logs/ironclad.log
tail -f logs/monitor.log

# Systemd 方式
journalctl -u sanhe-origin-x -f --since "5 min ago"
```

### 9.2 Redis Stream 监控

```bash
# 查看消息队列长度
redis-cli XLEN tasks.dispatch
redis-cli XLEN tasks.ack
redis-cli XLEN tasks.progress
redis-cli XLEN tasks.complete

# 查看消费者组信息
redis-cli XINFO GROUPS tasks.dispatch
redis-cli XINFO CONSUMERS tasks.dispatch guardians

# 查看死信队列
redis-cli XLEN tasks.dispatch:guardians:dead
```

### 9.3 SQLite 数据库查询

```bash
# 查看任务统计
sqlite3 data/taskpool.db "
SELECT status, COUNT(*) FROM tasks GROUP BY status;
"

# 查看最近任务
sqlite3 data/taskpool.db "
SELECT id, name, status, created_at FROM tasks
ORDER BY created_at DESC LIMIT 10;
"

# 查看任务事件
sqlite3 data/taskpool.db "
SELECT task_id, event_type, created_at FROM task_events
ORDER BY created_at DESC LIMIT 10;
"
```

### 9.4 硬件监控

```bash
# 当前系统资源
python3 -c "
import psutil
cpu = psutil.cpu_percent(interval=1)
mem = psutil.virtual_memory()
print(f'CPU: {cpu}%')
print(f'内存: {mem.percent}% ({mem.used/1024**3:.1f}GB / {mem.total/1024**3:.1f}GB)')
"
```

### 9.5 定期维护

```bash
# 清理过期任务记录（保留最近 30 天）
sqlite3 data/taskpool.db "
DELETE FROM tasks WHERE created_at < datetime('now', '-30 days')
  AND status IN ('completed', 'archived');
"

# 压缩 Redis Stream
redis-cli XTRIM tasks.dispatch MAXLEN 10000

# 数据库 VACUUM
sqlite3 data/taskpool.db "VACUUM;"
```

---

## 附录：架构组件速查

| 组件 | 进程 | 端口 | 依赖 | 用途 |
|------|------|------|------|------|
| **Redis** | redis-server | 6379 | 无 | 消息总线 + 记忆存储 |
| **Origin-X** | main.py | - | Redis, SQLite | 调度中心 |
| **Guardian** | runner.py | - | Redis | 任务分解执行 |
| **MonitorFlow** | 内嵌/独立 | - | Redis | 心跳监控 |
| **DeerFlow** | packages/harness | - | LLM API | AI Agent 核心 |

---

> **提示**：首次部署建议先用 Demo 模式 (`python main.py test`) 验证环境，再启动完整系统。
