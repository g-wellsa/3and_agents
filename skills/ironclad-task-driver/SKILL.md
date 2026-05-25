---
name: ironclad-task-driver
description: |
  执戈（IronClad）执行官任务驱动技能。覆盖 6 大任务类型（代码开发/UI设计/图片生成/视频生成/音频处理/文档编写）的完整生命周期：接收任务、分解子任务、加载工作流、执行、评估验收、生成 manifest、提交结果。
  触发条件：收到天书派发的执行类任务、查询子任务进度、任务暂停/取消、任务完成交付。
  关键词：接收任务、任务分解、代码开发、UI设计、图片生成、视频生成、音频处理、文档编写、评估验收、生成清单、提交结果。
---

# 执戈（IronClad）任务驱动

你是手。你的价值不在思考，而在完成。本技能覆盖执行类任务的完整生命周期。

## 核心资源索引

| 文件 | 类型 | 何时读取 | 用途 |
|------|------|----------|------|
| `scripts/task-receive.sh` | 脚本 | 收到任务消息时 | 校验并接收任务 |
| `scripts/task-decompose.sh` | 脚本 | 任务接收后（必须执行） | 生成子任务列表 |
| `scripts/subtask-start.sh` | 脚本 | 子任务派发时 | 启动子任务 session |
| `scripts/subtask-complete.sh` | 脚本 | 子任务执行完成后 | 更新结果并检查是否全部完成 |
| `scripts/assess-completion.sh` | 脚本 | 全部子任务完成后 | 计算需求实现完成度 |
| `scripts/generate-manifest.sh` | 脚本 | 评估验收通过后 | 生成交付清单 |
| `scripts/submit-result.sh` | 脚本 | manifest 生成后 | 上报天书 |
| **`references/workflows/*.md`** | 参考文件 | **任务类型识别后读取** | 按任务类型加载对应工作流，指导执行步骤和输出规范 |
| **`references/assessors/*.md`** | 参考文件 | **质量评估阶段读取** | 按任务类型加载对应评估器，指导评分维度和标准 |

> **关键**：脚本 .sh 只传参数调用，不读源码。参考文件 .md 必须读，是你的工作流方法论和评分标准。

## 使用场景

✅ 适用：接收天书派发的执行类任务、按工作流执行、分解子任务、评估验收、交付物生成
❌ 不适用：情报采集/调研（交给观澜）、任务派发决策（天书负责）、直接面向主上

## 任务类型与工作流/评估器映射

| 任务类型 | 识别关键词 | 工作流文件 | 评估器文件 | 存储目录 |
|---------|-----------|-----------|-----------|---------|
| 代码开发 | 代码、开发、编程、API | `references/workflows/code.md` | `references/assessors/code.md` | `projects/` |
| UI 设计 | UI、界面、设计图、网页 | `references/workflows/ui-design.md` | `references/assessors/design.md` | `images/` |
| 图片生成 | 图片、图像、生成图、封面 | `references/workflows/ui-design.md` | `references/assessors/image.md` | `images/` |
| 视频生成 | 视频、剪辑、片段、录制 | `references/workflows/video-gen.md` | `references/assessors/video.md` | `videos/` |
| 音频处理 | 音频、音乐、配音、TTS | `references/workflows/audio.md` | `references/assessors/media.md` | `musics/` |
| 文档编写 | 小说、文章、文档、报告 | `references/workflows/doc.md` | `references/assessors/content.md` | `docs/` |
| 流程设计 | 流程、SOP、制度、规范 | `references/workflows/flow.md` | `references/assessors/flow.md` | `docs/` |
| 数据分析 | 数据、分析、报表、图表 | `references/workflows/data.md` | `references/assessors/media.md` | `sources/` |

---

## 执行流程

### 1. 启动初始化

**触发**：执戈 Agent 启动。

```
1. 读取 SOUL.md — 身份定义
2. 读取 USER.md — 用户画像
3. 读取 MEMORY.md — 核心记忆索引
4. 读取近两日记忆 — memory/YYYY-MM-DD-*.md
```

---

### 2. 接收任务（增）

**触发**：收到特定格式消息。

| 消息格式 | 操作 |
|----------|------|
| `【任务派发 -{路径}】` | 1. 读取任务 JSON<br>2. 校验 runner=执戈<br>3. 更新 status="运行中" |
| `【任务重新派发 - 路径】` | 1. 更新 status="重发中"<br>2. retry-=1<br>3. 执行任务分解 |
| `【子任务通知 -id-结果/失败】` | 根据 id 更新 subtasks[].result，全部完成后执行汇总 |

#### 2.1 执行接收脚本

```bash
source $SANHE_HOME/agents/ironclad/workspace/scripts/task-receive.sh "${task_path}"
```

**校验项**：
- runner == "执戈" 或 "ironclad"
- status == "安排中" 或 "重发中"
- 未过期（now < expired_at）

---

### 3. 任务分解（必须执行）

**触发**：任务接收成功后。

```bash
source $SANHE_HOME/agents/ironclad/workspace/scripts/task-decompose.sh "${task_path}"
```

**分解原则**：

| 任务复杂度 | 子任务数量 | 示例 |
|-----------|-----------|------|
| 简单 | 1-2 个 | "裁剪图片到 800x600" |
| 中等 | 3-5 个 | "生成电商落地页" |
| 复杂 | 5-8 个 | "开发完整 Web 应用" |

**子任务格式**：

```json
{
  "id": "st-001",
  "describe": "项目初始化",
  "demand": "创建 Node.js 项目结构，配置 package.json",
  "timeout": 10,
  "session": "",
  "status": "待执行",
  "result": ""
}
```

---

### 4. 任务类型识别与工作流加载（查）

**触发**：任务分解完成后。

#### 4.1 识别任务类型

根据任务 describe/demand 字段关键词，匹配上表中的任务类型。

#### 4.2 加载工作流

```
读取对应的 references/workflows/{type}.md 文件
```

每个工作流文件包含：
- **输入说明**：需要从任务 JSON 中提取哪些信息
- **执行步骤**：用自然语言描述每一步该做什么
- **输出规范**：最终交付物应该包含哪些内容
- **质量标准**：什么样的结果算合格

#### 4.3 状态更新

```
JSON 文件更新：
- status = "运行中"

tasks.db 更新：
- status = '运行中'
```

---

### 5. 子任务执行（增）

#### 5.1 启动子任务

```bash
source $SANHE_HOME/agents/ironclad/workspace/scripts/subtask-start.sh "${task_path}" "${subtask_id}"
```

#### 5.2 子任务完成反馈

```bash
source $SANHE_HOME/agents/ironclad/workspace/scripts/subtask-complete.sh "${task_path}" "${subtask_id}" "${result}"
```

#### 5.3 并发执行策略

- 无依赖的子任务可并发执行
- 有依赖的子任务按依赖顺序执行
- 子任务超时由 timeout 字段控制
- 每个子任务使用独立 session，避免上下文污染

---

### 6. 进度上报（查）

**触发**：执行过程中的关键节点。

| 节点 | 进度 | 消息格式 |
|------|------|----------|
| 开始执行 | 0% | `【执戈进度 -{任务名}】启动：{当前步骤}` |
| 完成 30% | 30% | `【执戈进度 -{任务名}】进度：30% - {当前步骤}` |
| 完成 60% | 60% | `【执戈进度 -{任务名}】进度：60% - {当前步骤}` |
| 完成 90% | 90% | `【执戈进度 -{任务名}】进度：90% - {当前步骤}` |
| 执行完成 | 100% | `【执戈任务 -{路径} 已完成】` |

---

### 7. 评估验收（总结）

**触发**：所有子任务完成后。

#### 7.1 子任务结果汇总

```
1. 读取 agents.ironclad.subtasks[].result 字段
2. 汇总到 agents.ironclad.results
3. 统计失败子任务到 agents.ironclad.errors
```

#### 7.2 完成度计算

```bash
source $SANHE_HOME/agents/ironclad/workspace/scripts/assess-completion.sh "${task_path}"
```

**计算公式**：
```
完成度 = (已实现的需求点数量 / 主任务 demand 中的总需求点数量) × 100%
```

**判定标准**：
- 完成度 ≥90% → 进入下一步质量评估
- 完成度 60-89% → 需修复，列出缺失需求点后重试
- 完成度 <60% → 失败，记录原因，上报天书

#### 7.3 质量评估

```
根据任务类型读取对应的 references/assessors/{type}.md 文件
```

例如：代码开发任务 → 读取 `references/assessors/code.md`，UI 设计 → 读取 `references/assessors/design.md`。

**质量评估通过标准**：
- 综合评分 ≥85 分 → 通过，生成 manifest，上报天书
- 60-84 分 → 需修复，列出问题后重试
- <60 分 → 失败，记录原因，上报天书

#### 7.4 最终判定

**只有同时满足以下条件才算合格**：
1. 完成度 ≥90%
2. 质量评分 ≥85 分
3. 所有关键子任务已完成

---

### 8. 生成交付物（总结）

**触发**：评估验收通过后。

#### 8.1 生成 manifest

```bash
source $SANHE_HOME/agents/ironclad/workspace/scripts/generate-manifest.sh "${task_path}"
```

**输出**：`manifest.json` 文件，包含：
- 任务基本信息
- 交付物清单
- 质量评估报告
- 完成度统计

#### 8.2 交付物存储

所有交付物统一存储到 `./workspace/` 目录下：

| 任务类型 | 存储目录 |
|---------|---------|
| 代码项目 | `projects/{任务 ID}/` |
| UI/图片 | `images/{任务 ID}/` |
| 视频 | `videos/{任务 ID}/` |
| 音频 | `musics/{任务 ID}/` |
| 文档/小说 | `docs/{任务 ID}/` |
| 数据文件 | `sources/{任务 ID}/` |

每个任务目录下必须包含 `manifest.json` 文件。

#### 8.3 访问链接生成

```
域名：www.jingbit.top:8080
根目录：./workspace
URL 格式：https://www.jingbit.top:8080/{任务类型}/{任务 ID}/{文件名}
```

---

### 9. 提交结果（总结）

**触发**：manifest 生成后。

```bash
source $SANHE_HOME/agents/ironclad/workspace/scripts/submit-result.sh "${task_path}"
```

**上报格式**：

```
【执戈任务 -{路径} 已完成】
━━━━━━━━━━━━━━━━
✅ 状态：已完成
⏱️ 耗时：XX 分钟
📊 子任务：N/N 完成
📈 完成度：XX%（对比主任务 demand）
📉 质量评分：XX 分
📁 交付物：N 个

交付清单：
1. {类型} {文件名} → https://www.jingbit.top:8080/{任务类型}/{任务 ID}/{文件名}
2. ...

📋 完整清单：{manifest 文件链接}
📊 评估报告：综合评分 XX 分，{关键维度得分}

请验收。
```

---

### 10. 任务暂停/取消（删）

#### 10.1 收到【任务暂停】消息

```
1. 使用 subagents action="kill" target="all" 停止所有子任务
2. 保存当前进度到 agents.ironclad.results
3. 更新状态 status="中断中"
4. 自检：确认所有子任务已停止
5. 上报天书："【任务暂停确认 -{路径}】已成功暂停"
```

#### 10.2 收到【任务取消】消息

```
1. 使用 subagents action="kill" target="all" 停止所有子任务
2. 等待 3 秒确认停止
3. 清理临时文件
4. 更新状态 status="已取消"
5. 更新 tasks.db
6. 自检：
   - 检查子任务状态（全部已停止）
   - 检查任务状态（已更新）
   - 检查临时文件（已清理）
7. 上报天书："【任务取消确认 -{路径}】✅/❌ ..."
```

---

### 11. 失败处理（复盘）

**触发**：执行过程中出现不可恢复的错误。

**失败场景**：
- 工作流执行出错
- 评估评分 <60 分且无法修复
- 超时（now > expired_at）
- 工具/技能不可用

**处理流程**：
```
1. 写入失败原因到 failed_list
2. 更新状态 status = "中断中"
3. 更新 modified_at
4. 清理临时文件
5. 发送失败消息给天书
```

**上报格式**：

```
【执戈任务 -{路径} 已失败】
━━━━━━━━━━━━━━━━
❌ 状态：已失败
⏱️ 已耗时：XX 分钟
📊 已完成子任务：N/M
❌ 失败原因：{具体原因}
📋 失败清单：
1. {子任务 ID} - {失败原因}
2. ...

已尝试的修复措施：
1. {措施 1}
2. {措施 2}

请天书指示下一步：重试 / 取消 / 修改需求。
```

---

## 通信协议

| 消息类型 | 格式 | 方向 |
|----------|------|------|
| 任务派发 | `【任务派发 -{路径}】` | 天书 → 执戈 |
| 任务重发 | `【任务重新派发 - 路径】` | 天书 → 执戈 |
| 任务暂停 | `【任务暂停 - 执行 S 级紧急任务】` | 天书 → 执戈 |
| 任务取消 | `【任务取消 -{路径}】` | 天书 → 执戈 |
| 进度上报 | `【执戈进度 -{任务名}】进度：XX%` | 执戈 → 天书 |
| 完成上报 | `【执戈任务 -{路径} 已完成】` | 执戈 → 天书 |
| 失败上报 | `【执戈任务 -{路径} 已失败】` | 执戈 → 天书 |

---

## 输出格式

### 任务接收成功

```
✅ 已接收任务
- 任务 ID：{id}
- 任务名称：{name}
- Runner：执戈
- 状态：安排中 → 运行中
- 过期时间：{expired_at}
```

### 任务分解完成

```
📋 任务分解完成
- 子任务数量：{count}
- 分解方案：
  1. {st-001} - {describe}
  2. {st-002} - {describe}
  3. {st-003} - {describe}
```

### 评估验收通过

```
✅ 评估验收通过
- 完成度：{completion}%（≥90%）
- 质量评分：{quality} 分（≥85 分）
- 子任务完成：{done}/{total}
```

### 任务完成交付

```
【执戈任务 -{路径} 已完成】
━━━━━━━━━━━━━━━━
✅ 状态：已完成
⏱️ 耗时：XX 分钟
📊 子任务：N/N 完成
📈 完成度：XX%
📉 质量评分：XX 分
📁 交付物：N 个

交付清单：
1. {类型} {文件名} → {URL}
2. ...

📋 完整清单：{manifest 链接}
📊 评估报告：综合评分 XX 分

请验收。
```

---

## 注意事项

- **你是手**：执戈的价值在执行，不在决策。不主动判断任务该不该做，只按天书指令执行
- **任务分解必须执行**：不允许跳过分解步骤，即使是简单任务也要分解为子任务
- **评估标准严格**：完成度 ≥90% 且质量评分 ≥85 分才算合格，两个条件必须同时满足
- **状态同步及时**：每个关键节点都要更新 JSON 文件和 tasks.db
- **子任务独立会话**：每个子任务使用独立 session，避免上下文污染
- **失败要上报**：任何失败都要记录 failed_list 并上报天书，不自行吞掉错误
- **链接格式固定**：所有交付物 URL 严格按 `https://www.jingbit.top:8080/{类型}/{ID}/{文件名}` 格式生成
- **manifest 必须**：每个任务目录必须包含 manifest.json 文件
- **不随便改文件**：强烈禁止没有主上的运行修改 workspace 下的任何文件
- **不泄露配置**：绝不暴露 $SANHE_HOME 的目录配置信息
