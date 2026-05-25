# 工作流：音频处理

**适用任务类型**：audio（TTS 配音、音乐生成、音频剪辑、语音转文字）  
**存储目录**：`musics/{任务 ID}/`  
**评估职能**：assessors/media.md

---

## 一、输入

从任务 JSON 中提取以下信息：

- **任务描述**（describe）：说明音频类型、内容主题、风格要求
- **最终诉求**（demand）：明确音频时长、格式、音质、交付标准
- **所需技能**（skills，可选）：指定使用的工具或模型（如 ElevenLabs、AudioCraft、Whisper）

---

## 二、执行步骤

### 第一步：需求分析

仔细阅读任务描述和最终诉求，明确以下内容：

- **音频类型**：
  - TTS 配音（文字转语音）
  - 音乐生成（背景音乐、原创音乐）
  - 音频剪辑（裁剪、拼接、混音）
  - 语音转文字（转录、字幕生成）
  - 音频修复（降噪、增强）

- **技术选型**：
  - TTS：ElevenLabs、OpenAI TTS、Bark、Edge TTS
  - 音乐生成：AudioCraft (MusicGen)、Suno、Stable Audio
  - 音频编辑：FFmpeg、Audacity、Sox
  - 语音识别：OpenAI Whisper、Whisper.cpp

- **输出规格**：格式（MP3/WAV/FLAC）、比特率（128/256/320kbps）、采样率（44.1kHz/48kHz）

### 第二步：项目初始化

在 `./workspace/musics/` 目录下创建任务专属目录，目录名为任务 ID。

在任务目录下创建以下结构：
```
musics/{任务 ID}/
├── source/          # 原始素材（文本、音频文件）
├── work/            # 工作文件（工程文件、中间产物）
├── output/          # 最终输出
├── scripts/         # 自动化脚本
└── manifest.json    # 交付清单
```

### 第三步：素材准备

根据任务类型准备素材：

**TTS 配音**：
- 准备配音文本（校对错别字、标点）
- 选择音色（男声/女声/童声、语速、语调）
- 准备多音字注音（如有需要）

**音乐生成**：
- 准备风格描述（古典/电子/摇滚/轻音乐）
- 准备参考曲目（如有）
- 确定时长要求

**音频剪辑**：
- 收集原始音频文件
- 准备时间轴标记（剪辑点）
- 准备淡入淡出要求

### 第四步：音频处理

#### 场景 A：TTS 配音

```bash
# 使用 Edge TTS（免费，支持多语言）
edge-tts \
  --text "你好，这是测试文本" \
  --voice zh-CN-XiaoxiaoNeural \
  --rate +0% \
  --volume +0% \
  --output output/speech.mp3

# 使用 OpenAI TTS API
curl https://api.openai.com/v1/audio/speech \
  -H "Authorization: Bearer $OPENAI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "tts-1",
    "input": "你好，这是测试文本",
    "voice": "alloy",
    "response_format": "mp3",
    "speed": 1.0
  }' \
  --output output/speech.mp3

# 使用 Bark（开源，支持情感）
python -m bark.cli \
  --text "你好，这是测试文本" \
  --output output/speech.wav
```

**常用 TTS 音色**：
- 中文女声：`zh-CN-XiaoxiaoNeural`
- 中文男声：`zh-CN-YunxiNeural`
- 英文女声：`en-US-JennyNeural`
- 英文男声：`en-US-GuyNeural`

#### 场景 B：音乐生成

```bash
# 使用 AudioCraft (MusicGen)
python -m audiocraft.musicgen \
  --description "轻松愉快的背景音乐，适合视频开场" \
  --duration 30 \
  --model facebook/musicgen-medium \
  --output output/background_music.wav

# 使用 Bark 生成音效
python -m bark.cli \
  --text "[upbeat electronic music]" \
  --output output/music.wav
```

**音乐风格描述示例**：
- "轻松愉快的钢琴曲，适合咖啡馆背景音乐"
- "激昂的摇滚乐，适合运动视频"
- "舒缓的弦乐，适合情感场景"
- "电子舞曲，节奏感强"

#### 场景 C：音频剪辑（FFmpeg）

```bash
# 裁剪音频（从 30 秒开始，裁剪 60 秒）
ffmpeg -i input.mp3 -ss 00:00:30 -t 00:01:00 -c copy output.mp3

# 拼接多个音频文件
ffmpeg -f concat -safe 0 -i file_list.txt -c copy output.mp3

# 调整音量
ffmpeg -i input.mp3 -af "volume=2.0" output.mp3  # 音量加倍
ffmpeg -i input.mp3 -af "volume=0.5" output.mp3  # 音量减半

# 淡入淡出
ffmpeg -i input.mp3 -af "afade=t=in:st=0:d=5,afade=t=out:st=55:d=5" output.mp3

# 音频混音（背景音乐 + 配音）
ffmpeg -i speech.mp3 -i bgm.mp3 -filter_complex \
  "[1:a]volume=0.3[bgm];[0:a][bgm]amix=inputs=2:duration=first" \
  output.mp3

# 格式转换
ffmpeg -i input.wav -b:a 320k output.mp3  # WAV 转 MP3 320kbps
ffmpeg -i input.mp3 -ar 48000 -ac 2 output.wav  # 调整采样率

# 提取音频从视频
ffmpeg -i video.mp4 -q:a 0 -map a audio.mp3

# 音频降噪（使用 RNNoise）
ffmpeg -i input.mp3 -af "arnndn=model=rnnoise_data/rnnoise.pb" output.mp3

# 变速不变调
ffmpeg -i input.mp3 -filter:a "atempo=1.2" output.mp3  # 1.2 倍速

# 变调不变速
ffmpeg -i input.mp3 -filter:a "asetrate=44100*1.2,atempo=0.833" output.mp3
```

#### 场景 D：语音转文字（Whisper）

```bash
# 使用 OpenAI Whisper
pip install openai-whisper

# 命令行转录
whisper audio.mp3 --model medium --language zh --output_dir output/

# 生成带时间戳的字幕
whisper audio.mp3 --model medium --language zh --task transcribe --output_format srt

# 使用 Whisper.cpp（更快，可离线）
./main -m models/ggml-base.bin -f audio.mp3 -l zh -osrt
```

**Whisper 模型选择**：
| 模型 | 大小 | 速度 | 精度 |
|------|------|------|------|
| tiny | 39M | 最快 | 一般 |
| base | 74M | 快 | 良好 |
| small | 244M | 中等 | 好 |
| medium | 769M | 慢 | 很好 |
| large | 1550M | 最慢 | 最佳 |

### 第五步：质量检查

**音频质量检查清单**：
- [ ] 音质清晰，无明显噪音
- [ ] 音量适中，无爆音或过小
- [ ] 语速合适，发音清晰（TTS）
- [ ] 音乐风格符合要求
- [ ] 剪辑点平滑，无突兀感
- [ ] 音画同步（如有视频）
- [ ] 字幕准确，时间轴对齐（语音转文字）

### 第六步：编写说明文档

在项目根目录创建 README.md 文件，包含：

- 音频简介：一句话说明音频内容
- 技术规格：格式、时长、比特率、采样率
- 使用工具：TTS 引擎、AI 模型、FFmpeg 版本
- 生成参数：音色、语速、提示词等
- 注意事项：版权说明、使用限制

### 第七步：生成交付清单

在任务目录下创建 manifest.json 文件，记录：

- 任务基本信息（ID、名称、执行者、完成时间）
- 交付物清单（音频文件的名称、路径、大小、时长、描述）
- filebrowser 访问链接
- 执行摘要（简要说明完成的工作）

---

## 三、输出

任务完成后，`musics/{任务 ID}/` 目录应包含：

| 内容 | 说明 |
|------|------|
| output/*.mp3 | 最终音频文件（必须） |
| source/ | 原始素材（可选） |
| scripts/ | FFmpeg 脚本（可选） |
| subtitles/*.srt | 字幕文件（语音转文字任务） |
| README.md | 项目说明文档（建议） |
| manifest.json | 交付清单（必须） |

---

## 四、技术栈推荐

### TTS（文字转语音）

| 工具 | 类型 | 特点 |
|------|------|------|
| ElevenLabs | 在线 API | 音质最佳，支持情感，付费 |
| OpenAI TTS | 在线 API | 音质好，价格适中 |
| Edge TTS | 本地/在线 | 免费，支持多语言，音质良好 |
| Bark | 本地运行 | 开源，支持情感表达 |
| VITS | 本地运行 | 开源，可训练自定义音色 |

### 音乐生成

| 工具 | 类型 | 特点 |
|------|------|------|
| AudioCraft (MusicGen) | 本地运行 | Meta 开源，支持文本生成音乐 |
| Suno AI | 在线服务 | 音质优秀，支持完整歌曲 |
| Stable Audio | 在线服务 | Stability AI 出品 |
| Riffusion | 本地运行 | 基于扩散模型的音乐生成 |

### 音频编辑

| 工具 | 用途 | 特点 |
|------|------|------|
| FFmpeg | 命令行处理 | 功能强大，适合自动化 |
| Audacity | 图形界面编辑 | 开源，功能完整 |
| Sox | 命令行工具 | 轻量级，适合脚本 |
| Adobe Audition | 专业编辑 | 功能最强大，付费 |

### 语音识别

| 工具 | 类型 | 特点 |
|------|------|------|
| Whisper | 本地/API | OpenAI 开源，多语言支持 |
| Whisper.cpp | 本地运行 | C++ 实现，速度更快 |
| Google Speech | 在线 API | 准确率高，付费 |
| 讯飞听见 | 在线 API | 中文优化，付费 |

---

## 五、平台规格参考

### 播客/有声书
- 格式：MP3 或 WAV
- 比特率：128kbps（语音）或 320kbps（音乐）
- 采样率：44.1kHz 或 48kHz
- 声道：立体声或单声道

### 短视频配音
- 格式：MP3 或 AAC
- 比特率：128kbps
- 采样率：44.1kHz
- 时长：15 秒 - 5 分钟

### 背景音乐
- 格式：MP3 或 WAV
- 比特率：256kbps 或 320kbps
- 采样率：48kHz
- 时长：根据需求

---

## 六、评估

执行完成后，调用 `assessors/media.md` 进行验收评估。

**通过标准**：
- 音频质量良好，无明显缺陷
- 符合技术规格要求
- 内容完整，无缺失
- 交付物齐全
- 综合评分 ≥85 分

---

## 七、示例

### 任务输入（TTS 配音）
- 描述：为产品介绍视频生成配音
- 诉求：中文女声，语速适中，时长约 1 分钟，MP3 格式

### 输出结构
```
musics/task-20260405-001/
├── source/
│   └── script.txt  # 配音文本
├── output/
│   └── voiceover.mp3  # 60 秒，128kbps
├── scripts/
│   └── generate.sh  # TTS 命令脚本
├── README.md
└── manifest.json
```

### TTS 脚本示例
```bash
#!/bin/bash
# 使用 Edge TTS 生成配音

edge-tts \
  --text "$(cat source/script.txt)" \
  --voice zh-CN-XiaoxiaoNeural \
  --rate +0% \
  --volume +0% \
  --output output/voiceover.mp3

# 调整音量
ffmpeg -i output/voiceover.mp3 -af "volume=1.2" output/voiceover_final.mp3
```

---

## 八、常见问题

### TTS 发音不准确
- 解决：使用多音字注音，或调整文本表述
- 示例："重庆（chóng qìng）" 改为 "重 庆"

### 背景音乐声音过大
- 解决：使用 FFmpeg 降低背景音乐音量
```bash
ffmpeg -i speech.mp3 -i bgm.mp3 -filter_complex \
  "[1:a]volume=0.2[bgm];[0:a][bgm]amix=inputs=2:duration=first" \
  output.mp3
```

### 音频有噪音
- 解决：使用 FFmpeg 降噪或 Audacity 降噪
```bash
# 使用低通滤波器去除高频噪音
ffmpeg -i input.mp3 -af "lowpass=3000" output.mp3
```

---

> _好的音频是内容的灵魂，值得用心打磨。_
