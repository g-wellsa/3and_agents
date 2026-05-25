# 工作流：视频生成与编辑

**适用任务类型**：video_gen（视频生成、视频剪辑）  
**存储目录**：`videos/{任务 ID}/`  
**评估职能**：assessors/video.md

---

## 一、输入

从任务 JSON 中提取以下信息：

- **任务描述**（describe）：说明视频类型、内容主题、风格要求
- **最终诉求**（demand）：明确视频时长、分辨率、格式、交付标准
- **所需技能**（skills，可选）：指定使用的工具或模型（如 Stable Video Diffusion、FFmpeg）

---

## 二、执行步骤

### 第一步：需求分析

仔细阅读任务描述和最终诉求，明确以下内容：

- **视频类型**：文生视频 / 图生视频 / 视频剪辑 / 视频特效 / 字幕添加
- **技术选型**：
  - AI 生成：Stable Video Diffusion、Runway、Pika
  - 视频编辑：FFmpeg、Kdenlive、Shotcut
  - 字幕：FFmpeg、Aegisub
- **输出规格**：分辨率（1080p/4K）、帧率（24/30/60fps）、格式（MP4/MOV/GIF）
- **交付平台**：抖音（9:16）/ B 站（16:9）/ 小红书（1:1 或 3:4）

### 第二步：项目初始化

在 `./workspace/videos/` 目录下创建任务专属目录，目录名为任务 ID。

在任务目录下创建以下结构：
```
videos/{任务 ID}/
├── source/          # 原始素材（图片、视频、音频）
├── work/            # 工作文件（工程文件、中间产物）
├── output/          # 最终输出
├── scripts/         # 自动化脚本（如 FFmpeg 命令）
└── manifest.json    # 交付清单
```

### 第三步：素材准备

根据任务类型准备素材：

**AI 生成视频**：
- 准备提示词（prompt）和负面提示词（negative prompt）
- 准备参考图片（如有图生视频需求）
- 配置模型参数（步数、CFG、种子等）

**视频剪辑**：
- 收集原始视频片段
- 收集背景音乐、音效
- 准备字幕文件、Logo、水印

### 第四步：视频生成/编辑

#### 场景 A：AI 文生视频

```bash
# 使用 Stable Video Diffusion（示例）
python svd_inference.py \
  --prompt "你的提示词" \
  --negative-prompt "负面提示词" \
  --steps 25 \
  --cfg-scale 7.0 \
  --seed 42 \
  --output videos/{任务 ID}/output/video.mp4
```

**关键参数**：
- 视频时长：通常 2-5 秒（SVD 限制）
- 分辨率：576x1024 或 1024x576
- 帧率：6fps 或 14fps

#### 场景 B：AI 图生视频

```bash
# 使用 Stable Video Diffusion 图生视频
python svd_img2vid.py \
  --input-image source/reference.png \
  --motion-bucket-id 127 \
  --fps 6 \
  --output videos/{任务 ID}/output/video.mp4
```

#### 场景 C：视频剪辑（FFmpeg）

```bash
# 视频拼接
ffmpeg -f concat -safe 0 -i file_list.txt -c copy output.mp4

# 添加背景音乐
ffmpeg -i video.mp4 -i audio.mp3 -c:v copy -c:a aac -shortest output.mp4

# 添加字幕
ffmpeg -i video.mp4 -vf "subtitles=subs.srt" output.mp4

# 调整分辨率
ffmpeg -i input.mp4 -vf "scale=1920:1080" output.mp4

# 裁剪视频
ffmpeg -i input.mp4 -vf "crop=1080:1920:0:0" output.mp4

# 添加水印
ffmpeg -i input.mp4 -i logo.png -filter_complex "overlay=10:10" output.mp4

# 视频加速/慢放
ffmpeg -i input.mp4 -filter:v "setpts=0.5*PTS" output_fast.mp4
ffmpeg -i input.mp4 -filter:v "setpts=2.0*PTS" output_slow.mp4

# 提取音频
ffmpeg -i video.mp4 -q:a 0 -map a audio.mp3

# 视频转 GIF
ffmpeg -i input.mp4 -vf "fps=10,scale=320:-1" output.gif
```

#### 场景 D：视频特效

```bash
# 添加滤镜
ffmpeg -i input.mp4 -vf "eq=brightness=0.06:contrast=1.2:saturation=1.2" output.mp4

# 模糊背景
ffmpeg -i input.mp4 -vf "split[main][blur];[blur]scale=iw*0.5:ih*0.5,boxblur=20[blur];[main][blur]overlay" output.mp4

# 画中画
ffmpeg -i main.mp4 -i pip.mp4 -filter_complex "overlay=10:10" output.mp4
```

### 第五步：质量检查

**视频质量检查清单**：
- [ ] 分辨率符合要求（1080p/4K）
- [ ] 帧率稳定，无卡顿
- [ ] 音画同步（如有音频）
- [ ] 无明显 artifacts 或失真
- [ ] 字幕准确，无错别字
- [ ] 音量适中，无爆音
- [ ] 开头和结尾无黑边或闪烁

### 第六步：编写说明文档

在项目根目录创建 README.md 文件，包含：

- 视频简介：一句话说明视频内容
- 技术规格：分辨率、时长、帧率、格式
- 使用工具：FFmpeg 版本、AI 模型等
- 生成参数：提示词、种子值等（如适用）
- 注意事项：使用限制、版权说明

### 第七步：生成交付清单

在任务目录下创建 manifest.json 文件，记录：

- 任务基本信息（ID、名称、执行者、完成时间）
- 交付物清单（视频文件的名称、路径、大小、时长、描述）
- filebrowser 访问链接
- 执行摘要（简要说明完成的工作）

---

## 三、输出

任务完成后，`videos/{任务 ID}/` 目录应包含：

| 内容 | 说明 |
|------|------|
| output/*.mp4 | 最终视频文件（必须） |
| source/ | 原始素材（可选） |
| scripts/ | FFmpeg 脚本（可选） |
| README.md | 项目说明文档（建议） |
| manifest.json | 交付清单（必须） |

---

## 四、技术栈推荐

### AI 视频生成

| 工具 | 用途 | 特点 |
|------|------|------|
| Stable Video Diffusion | 文生视频/图生视频 | 开源，可本地运行，2-5 秒视频 |
| AnimateDiff | SD 动画生成 | 配合 Stable Diffusion 使用 |
| Deforum | SD 动画脚本 | 适合抽象艺术动画 |
| ComfyUI + SVD | 可视化工作流 | 节点式操作，易于复用 |

### 视频编辑

| 工具 | 用途 | 特点 |
|------|------|------|
| FFmpeg | 命令行视频处理 | 功能强大，适合自动化 |
| Kdenlive | 非线性编辑 | 开源，功能完整 |
| Shotcut | 视频编辑 | 跨平台，易上手 |
| DaVinci Resolve | 专业调色/剪辑 | 免费版功能强大 |

### 字幕处理

| 工具 | 用途 | 特点 |
|------|------|------|
| FFmpeg | 硬编码字幕 | 直接嵌入视频 |
| Aegisub | 字幕编辑 | 专业字幕工具 |
| Whisper | 语音转字幕 | AI 自动生成字幕 |

---

## 五、平台规格参考

### 抖音/TikTok
- 分辨率：1080x1920（9:16 竖屏）
- 时长：15 秒 - 10 分钟
- 格式：MP4
- 帧率：30fps 或 60fps

### B 站
- 分辨率：1920x1080（16:9 横屏）
- 时长：无限制
- 格式：MP4
- 帧率：24fps/30fps/60fps

### 小红书
- 分辨率：1080x1080（1:1）或 1080x1440（3:4）
- 时长：15 秒 - 15 分钟
- 格式：MP4
- 帧率：30fps

### YouTube
- 分辨率：1920x1080（16:9）或 3840x2160（4K）
- 时长：无限制
- 格式：MP4
- 帧率：24fps/30fps/60fps

---

## 六、评估

执行完成后，调用 `assessors/video.md` 进行验收评估。

**通过标准**：
- 视频质量良好，无明显缺陷
- 符合平台规格要求
- 音画同步（如有音频）
- 交付物齐全
- 综合评分 ≥85 分

---

## 七、示例

### 任务输入
- 描述：制作产品介绍视频，包含产品展示、功能演示、促销信息
- 诉求：1080x1920 竖屏，时长 30 秒，MP4 格式，适配抖音

### 输出结构
```
videos/task-20260405-001/
├── source/
│   ├── product_shot_1.mp4
│   ├── product_shot_2.mp4
│   ├── bgm.mp3
│   └── logo.png
├── work/
│   └── project.kdenlive
├── output/
│   └── product_intro.mp4  # 30 秒，1080x1920
├── scripts/
│   └── generate.sh  # FFmpeg 命令脚本
├── README.md
└── manifest.json
```

### FFmpeg 脚本示例
```bash
#!/bin/bash
# 拼接视频 + 添加背景音乐 + 添加水印

ffmpeg -y \
  -f concat -safe 0 -i <(echo "file 'source/product_shot_1.mp4'"; echo "file 'source/product_shot_2.mp4'") \
  -i source/bgm.mp3 \
  -i source/logo.png \
  -filter_complex "\
    [0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1[video]; \
    [video][2:v]overlay=10:10[outv]; \
    [1:a]volume=0.3[audio]" \
  -map "[outv]" -map "[audio]" \
  -c:v libx264 -preset fast -crf 23 \
  -c:a aac -b:a 128k \
  -shortest \
  -t 30 \
  output/product_intro.mp4
```

---

> _视频是信息的浓缩，每一帧都要有价值。_
