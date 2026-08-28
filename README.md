# video2note

给一个视频链接(或本地视频文件),产出**带课堂截图和图注的结构化 Markdown 讲义**。

AI 负责内容保真与整理(转写、截图、图注、讲义初稿),你负责知识衍生与审查。
讲义风格由 `prompt_notestyle.md` 定义,可自由修改迭代。

## 特性

- 🔗 **四种输入方式**:粘贴链接 / 配置文件填链接 / 输入目录扔含链接的 txt / 输入目录扔课程文件
- 🌐 **支持 B 站和 YouTube**:yt-dlp 原生支持(YouTube 下载需要代理,B 站直连)
- 🧠 **AI 自动判别输入**:视频、音频、字幕(.srt/.ass/.vtt)、PPT/PDF 混放也能自动分类决策
- 🎙 **本地免费转写**:whisper.cpp CPU 运行,无需 GPU,无需付费 API
- 🖼 **自动配图**:PySceneDetect 提取关键帧,Gemini 生成图注,按语义插入讲义对应小节
- 📝 **讲义风格可定制**:改一个 `prompt_notestyle.md` 即可(默认风格参考 arthals 的 AI 笔记法)
- ⚙️ **单文件配置**:所有路径/参数集中在 `config.toml`
- 🛠 **一键装机**:`setup_tools.py` 自动检测下载全部依赖(只增不删)

## 快速开始(Windows)

前置条件:

- Python 3.11+(脚本用了内置 `tomllib`)
- 一个能访问 Google 的代理(仅 Gemini 配图注环节需要)
- Gemini API Key(免费申请:<https://aistudio.google.com/api-keys>)

安装:

```bash
# 1. 克隆后进入项目目录
cd video2note

# 2. 一键装机:自动下载 venv 依赖、ffmpeg、whisper.cpp、模型、Node.js、Gemini CLI
python setup_tools.py

# 3. 配置密钥和参数
cp .env.example .env          # 编辑 .env,填入 GEMINI_API_KEY
cp config.example.toml config.toml  # 按需修改(代理端口、输入输出目录等)

# 4. 在 ~/.gemini/settings.json 中配置代理(端口改成你的):
#    { "proxy": "http://127.0.0.1:7897" }
```

使用:

```bash
# 方式一:直接给链接
venv/Scripts/python.exe video2note.py "https://www.bilibili.com/video/BVxxxx/"

# 方式二:把课程文件(视频/字幕/PPT)扔进输入目录(默认 input/),然后
venv/Scripts/python.exe inspect_input.py   # AI 或你自己查看判别结果
```

转写完成后,按 `AGENTS.md` 的 9 步流程继续:关键帧提取 → AI 分段生成讲义 →
Gemini 配图注 → 语义插图 → 合并 → 清理。**AGENTS.md 是给 AI 助手看的完整操作手册**,
把它交给任意 AI 编程助手(Kimi Code / Claude Code / Codex / Gemini CLI)即可自动执行全流程。

## 目录结构

```
video2note/
├── config.example.toml    # 配置模板(输入、输出、代理、模型、阈值)
├── .env.example           # 密钥模板(GEMINI_API_KEY)
├── video2note.py          # 主流水线:链接/本地视频 → 转码 → whisper 转写
├── extract_keyframes.py   # 场景检测提取关键帧
├── inspect_input.py       # 输入目录盘点与分类
├── setup_tools.py         # 工具检测与自动下载(只增不删)
├── prompt_notestyle.md    # 讲义风格 Prompt(唯一准绳)
├── AGENTS.md              # 给 AI 助手的完整操作手册(9 步流程)
└── output/<视频名>/       # 每个视频的产物(最终只保留 notes.md + frames/)
```

## 成本

- 转写:本地 whisper.cpp,**免费**
- 讲义生成:由你选择的 AI 助手完成(可用免费的 Gemini CLI 额度)
- 图注:Gemini API 免费档约 20 次/天,一节课够用;大批量可绑卡领 $300 试用金

## 说明

- 目前仅测试过 Windows;ffmpeg/whisper.cpp 换成对应平台版本后理论上跨平台
- 本项目由 AI 辅助开发(vibe coding),欢迎 issue 和 PR
