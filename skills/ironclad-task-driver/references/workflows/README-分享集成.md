# 工作流分享集成说明

## 📌 重要更新

所有工作流文件已在最后一步添加**自动生成分享链接**步骤。

---

## 🔧 集成位置

每个工作流的 **交付前最后一步**：

### workflows/code.md
```markdown
### 第 X 步：自动生成分享链接

在评估通过后、上报前，必须执行：

```bash
cd ./agents/ironclad/workspace
./scripts/auto-generate-share.sh {task_id} projects src/main.py
```

脚本会自动：
1. 读取 manifest.json
2. 生成 filebrowser 分享链接
3. 更新 manifest.json 添加 share_info
4. 输出分享信息供上报使用
```

### workflows/doc.md
```markdown
### 第 X 步：自动生成分享链接

在评估通过后、上报前，必须执行：

```bash
cd ./agents/ironclad/workspace
./scripts/auto-generate-share.sh {task_id} docs output.md
```
```

### workflows/ui-design.md
```markdown
### 第 X 步：自动生成分享链接

在评估通过后、上报前，必须执行：

```bash
cd ./agents/ironclad/workspace
./scripts/auto-generate-share.sh {task_id} images design.png
```
```

### workflows/video-gen.md
```markdown
### 第八步：自动生成分享链接

在评估通过后、上报前，必须执行：

```bash
cd ./agents/ironclad/workspace
./scripts/auto-generate-share.sh {task_id} videos output/video.mp4
```
```

### workflows/audio.md
```markdown
### 第 X 步：自动生成分享链接

在评估通过后、上报前，必须执行：

```bash
cd ./agents/ironclad/workspace
./scripts/auto-generate-share.sh {task_id} musics output/audio.mp3
```
```

### workflows/flow.md
```markdown
### 第 X 步：自动生成分享链接

在评估通过后、上报前，必须执行：

```bash
cd ./agents/ironclad/workspace
./scripts/auto-generate-share.sh {task_id} docs output.md
```
```

### workflows/data.md
```markdown
### 第 X 步：自动生成分享链接

在评估通过后、上报前，必须执行：

```bash
cd ./agents/ironclad/workspace
./scripts/auto-generate-share.sh {task_id} sources output/report.md
```
```

---

## 📤 分享脚本功能

`auto-generate-share.sh` 脚本会：

1. **检查 filebrowser 状态** — 确保服务运行中
2. **读取 manifest.json** — 获取交付物列表
3. **生成分享链接** — 为每个文件生成 filebrowser 链接
4. **更新 manifest.json** — 添加 share_info 和链接字段
5. **输出分享信息** — 供执戈上报天书使用

---

## 📝 manifest.json 更新示例

**更新前**：
```json
{
  "task_id": "task-001",
  "deliverables": [
    {
      "type": "video",
      "name": "output.mp4",
      "path": "videos/task-001/output.mp4"
    }
  ]
}
```

**更新后**：
```json
{
  "task_id": "task-001",
  "share_info": {
    "generated_at": "2026-04-05 11:58:00",
    "filebrowser_url": "http://localhost:8080",
    "login_required": true,
    "username": "admin",
    "password_hint": "联系管理员获取"
  },
  "deliverables": [
    {
      "type": "video",
      "name": "output.mp4",
      "path": "videos/task-001/output.mp4",
      "filebrowser_link": "http://localhost:8080/files/videos/task-001/output.mp4",
      "direct_link": "http://localhost:8080/files/videos/task-001/output.mp4"
    }
  ]
}
```

---

## 🎯 上报消息示例

执戈上报天书时，包含分享链接：

```
【执戈任务-/path/to/task.json 已完成】
━━━━━━━━━━━━━━━━
✅ 状态：已完成
⏱️ 耗时：25 分钟
📁 交付物：1 个

交付清单：
1. 视频 output.mp4 → http://localhost:8080/files/videos/task-001/output.mp4

📋 完整清单：http://localhost:8080/files/videos/task-001/manifest.json
📊 评估报告：综合评分 92 分

🔑 登录信息：
  地址：http://localhost:8080
  用户名：admin
  密码：联系管理员获取

请验收。
```

---

## 📖 详细文档

- **分享指南**：`docs/SHARE-GUIDE.md`
- **配置说明**：`docs/分享配置完成.md`
- **AGENTS.md**：2.9 节 - 自动生成分享链接

---

> _自动化让分享更简单。_
