# AGENTS.md — video2note 项目指南

## 1. 项目目标

输入一个视频链接(或本地视频文件),产出**带课堂截图和图注的结构化 Markdown 讲义**,
讲义风格以项目根目录的 `prompt_notestyle.md` 为唯一准绳(连贯段落、深入讲解、
少列表少加粗、中文标点、LaTeX 公式、带时间戳)。

设计定位:AI 负责**内容保真与整理**(转写、截图、图注、初稿讲义),**用户本人是主要生成者**
(知识衍生、审查、增删改)。不要过度总结——保真优先于精炼。

## 2. 环境与工具

| 工具 | 位置 | 用途 |
|---|---|---|
| Python 3.14 venv | `venv/` | yt-dlp、scenedetect、opencv-python-headless |
| FFmpeg | `ffmpeg/bin/ffmpeg.exe` | 音频转码、视频合并 |
| whisper.cpp | `whisper/Release/whisper-cli.exe` | 本地 ASR(中文,CPU,免费) |
| Whisper 模型 | `models/ggml-small.bin`(466MB) | 可换 medium 提升术语准确率,转写时间 ×3 |
| Node.js + Gemini CLI | `C:\Program Files\nodejs`、`%APPDATA%\npm` | 图片理解(给截图配图注),API key 认证已配置 |
| Clash Verge 代理 | `127.0.0.1:7897` | Gemini 调用必需,规则模式即可,不用全局 |

代理用法:`~/.gemini/settings.json` 已内置 `proxy` 字段,直接调 `gemini` 即可;
如代理端口变化,改该文件或设环境变量 `HTTPS_PROXY`。

**密钥**:Gemini API Key 放在项目根目录 `.env`(格式见 `.env.example`,
`GEMINI_API_KEY=你的key`)。Gemini CLI 从项目根目录启动时自动加载。
`.env` 不进入任何版本控制/分享。

**自动装机**:`setup_tools.py` 检测全部工具(venv/ffmpeg/whisper/模型/Node/Gemini CLI),
缺失的自动下载安装,已有则跳过;只增不删。新机迁移:装 Python → 拷贝项目 →
运行 `setup_tools.py` → `.env` 填 key → 配代理,即可使用。

## 3. 目录结构

```
video2note/
├── config.toml            # 全部路径/参数配置(输入、输出、代理、模型、阈值)
├── .env                   # Gemini API Key(不入库;.env.example 是模板)
├── video2note.py          # 主流水线:链接/本地视频 → 转码 → whisper 转写 → transcript.txt
├── extract_keyframes.py   # 场景检测提取关键帧(取场景末帧+去重)
├── inspect_input.py       # 输入目录盘点与分类(步骤 0)
├── setup_tools.py         # 工具检测与自动下载(只增不删)
├── prompt_notestyle.md    # 讲义风格 Prompt(唯一准绳,可迭代)
├── gemini-go.cmd          # (可选)Gemini CLI 启动器;.env+settings.json 已足够,可不用
├── venv/ ffmpeg/ whisper/ models/   # 工具链(见上)
└── output/<BV号>/         # 每个视频的全部产物
    ├── video.mp4          # 视频(可删,B站可重下)
    ├── audio.m4a / audio.wav        # 音频中间文件(可删)
    ├── transcript.txt     # 带 [mm:ss] 时间戳的逐句转写稿(核心中间产物)
    ├── frames/HHMMSS.jpg  # 关键帧,按画面出现时间命名
    ├── captions/*.json    # 图注 {帧id: 描述文字}
    ├── chunks/part_N.txt  # 转写稿按 20 分钟切片
    ├── notes/part_N.md    # 分段讲义(图片已插入,路径 ../frames/)
    └── notes.md           # ★ 最终产物:合并讲义(带分层目录,图片路径 frames/)
```

## 4. 完整流程(已验证的 9 步)

前置:Clash Verge 运行中(规则模式);所有命令在项目根目录执行。

### 步骤 0:输入判别(AI 判断,不问用户)

用户的输入方式有两大类:
- **视频链接**:对话里直接粘贴 / 填在 config.toml 的 `[input] url` / 往输入目录扔一个
  内含链接的 txt——三种形式等价,inspect_input.py 会探测文本文件中的视频链接
- **往输入目录扔文件**(config.toml 的 `video_dir`,当前 `input`),文件类型不固定

先运行 `venv/Scripts/python.exe inspect_input.py` 盘点,然后按下表决策:

| 检测到的内容 | 处理路线 |
|---|---|
| 视频链接(任何形式) | 按链接输入处理(video2note.py <链接>),从步骤 1 开始 |
| 视频(.mp4/.mkv 等) | 主线输入,交给 video2note.py |
| 音频(.mp3/.m4a 等) | 同上(脚本内跳过视频提取,直接转码转写) |
| 字幕(.srt/.ass/.vtt) | **步骤 0-B:跳过 Whisper**,清洗成 `[mm:ss] 文本` 格式的 transcript.txt;同名视频只用于截图 |
| PPT/PDF | **步骤 0-C:第二信息源**,用 pdftoppm/拆页工具转图,讲义生成时与转写稿一起喂给 AI;插图环节优先用 PPT 页(比视频截图清晰) |
| 多个视频 | 向用户确认处理哪个,或逐个处理 |
| 只有 PPT 没有视频 | 跳过转写与截图,直接基于 PPT 生成讲义 |

判别原则:同名文件视为同一课程的一组材料(如 `lect01.mp4` + `lect01.srt` + `lect01.pdf`);
拿不准归属时在回复中说明假设,不要默默猜。

### 步骤 1:下载音频 + 转写(脚本已固化)

```bash
venv/Scripts/python.exe video2note.py "https://www.bilibili.com/video/BVxxxx/"
```

产出 `transcript.txt`。100 分钟视频:下载 ~16 秒,whisper small 8 线程 ~15 分钟。
本地视频同样走这个脚本:`venv/Scripts/python.exe video2note.py "input/xxx.mp4"`,
或在 config.toml 的 `[input] local_file` 填文件名(脚本自动完成转码+转写)。

**YouTube 链接同样可用**(yt-dlp 原生支持,产物目录以视频 ID 命名)。
注意:B 站下载直连即可;YouTube 下载需要代理,在终端设
`HTTPS_PROXY=http://127.0.0.1:7897`(端口见 config.toml)后再运行。

### 步骤 2:下载视频流(截图用)

```bash
venv/Scripts/python.exe -m yt_dlp -f "bv*[height<=720]+ba/bv*[height<=720]/b[height<=720]" \
  --merge-output-format mp4 --ffmpeg-location ffmpeg/bin \
  -o "output/<BV号>/video.%(ext)s" "<视频链接>"
```

### 步骤 3:提取关键帧

```bash
venv/Scripts/python.exe extract_keyframes.py output/<BV号>/video.mp4 output/<BV号>/frames
```

原理:PySceneDetect 场景检测 → 取每个场景**结束前 0.5 秒**的帧(PPT 动画播完的完整态)
→ 相邻帧去重。100 分钟录像约产出 15-40 张。可调参数(脚本顶部):
`MIN_SCENE_SEC`(短场景视为动画过渡)、`DEDUP_THRESHOLD`、`ContentDetector(threshold=27)`。

### 步骤 4:转写稿切片 + 并行生成分段讲义(Agent  swarm)

- 按 20 分钟切成 `chunks/part_N.txt`(约 5 段)
- 每段派一个子代理,用 `prompt_notestyle.md` 的 Prompt 写 `notes/part_N.md`
- 要求:首行 `## 主题 [起–止]`,小节 `### 标题 [mm:ss]`,简体中文,修正 ASR 错误
  (whisper small 输出繁体且术语错多,如 "Neo Wim"→Neovim),忠实原文不虚构,每段 1500 字以上
- 让每个子代理返回小节标题列表,供合并目录用

### 步骤 5:合并 notes.md

拼接 part_N.md,开头加视频信息 + 从 `##`/`###` 标题自动生成的分层目录。

### 步骤 6:并行生成图注(Agent swarm)

每个子代理负责 3 张图,逐张调用:

```bash
export PATH="/c/Program Files/nodejs:$HOME/AppData/Roaming/npm:$PATH" \
  HTTPS_PROXY=http://127.0.0.1:7897 HTTP_PROXY=http://127.0.0.1:7897 \
  GEMINI_CLI_TRUST_WORKSPACE=true
gemini -p "这是计算机课程录像的一帧,右侧是幻灯片或屏幕演示。请用 2-3 句简体中文描述画面内容:
重点转述右侧幻灯片的标题和要点;如果是代码或操作演示界面,说明在演示什么。只输出描述本身。
@C:\study\cs\video2note\output\<BV号>\frames\<文件名>"
```

结果写 `captions/<首帧名>.json`,格式 `{"HHMMSS": "描述"}`。

### 步骤 7:语义插图

**不要机械按时间戳插**——幻灯片切换滞后于口述。按「图注内容 ↔ 小节标题」语义对位,
图片插在小节标题行下方:

```markdown
![图注](../frames/HHMMSS.jpg)

*▲ 课堂画面 [hh:mm:ss]:图注*
```

### 步骤 8:重建 notes.md

重新拼接 part_N.md,把 `](../frames/` 替换为 `](frames/`(part 在 notes/ 子目录,路径深一级)。

### 步骤 9:清理(每次必做)

确认 notes.md 图片显示正常后,删除该视频目录下除 `notes.md` 和 `frames/` 以外的所有内容
(下载的音视频、whisper 输出、转写稿、切片、图注 JSON、分段讲义、候选帧池等):

```bash
cd output/<视频名>
find . -mindepth 1 -maxdepth 1 ! -name 'notes.md' ! -name 'frames' -exec rm -rf {} +
```

保留集只有两项,原因:
- `notes.md` — 最终产物
- `frames/` — notes.md 中图片引用的实际文件,删了图全挂

其余一律视为临时文件,包括但不限于:`video.mp4`、`audio.m4a`、`audio.wav`、
`whisper_out.json`、`info.json`、`transcript.txt`、`chunks/`、`captions/`、`notes/`、
`frames_pool/`。其中音视频文件最大,必须删;需要时链接可随时重下。
若用户明确要求保留转写稿等个别文件,从其要求。

## 5. 已踩过的坑(重要)

1. **whisper.cpp 必须用 `whisper-cli.exe`**,`main.exe` 已弃用且直接退出(exit 1)
2. **Gemini CLI 脚本调用必须设 `GEMINI_CLI_TRUST_WORKSPACE=true`**,否则目录信任检查 exit 55
3. **免费 API key 有日配额**(实测约 20 次/天后 429):一节课 18 张图贴着上限;
   批量处理多节课要控制节奏或等次日重置;兜底方案是让子代理用自己的视觉能力读图写图注
4. **GitHub 下载走 `https://ghfast.top/` 前缀镜像;HuggingFace 模型走 `https://hf-mirror.com`**
5. 控制台显示繁体/乱码是 GBK 终端的显示问题,文件本身是 UTF-8,用 Read 工具验证
6. Windows 上 `mv` 大目录可能 Permission denied(杀软占用),改用 `cp -r`
7. 转写稿中无法确证的术语(如具体模型版本号)在讲义中保留并标注,不要编造
8. B 站视频无需 cookie 即可下载 720p 以下;更高清晰度要登录 cookie

## 6. 配置文件:config.toml(已实施)

所有路径和参数集中在项目根目录的 `config.toml`,改这一个文件即可:

```toml
[input]                # 输入二选一:url 填 B 站链接直接粘贴;local_file 填本地视频文件名
[paths]                # output_dir 产物根目录;video_dir 本地视频目录(当前 input)
[network]              # proxy:Gemini 调用用的代理(Agent 配图注时取此值)
[asr]                  # model / language / threads
[keyframes]            # min_scene_sec / dedup_threshold / content_threshold
```

- `video2note.py` 和 `extract_keyframes.py` 启动时读取;命令行参数优先级高于配置文件
- 本地视频放进 `video_dir` 目录后,`local_file` 只写文件名即可
- Gemini 图注步骤由 Agent 执行(见步骤 6),Agent 从本文件读 proxy 和路径传给子代理

## 7. 已知改进方向(按优先级)

1. **字幕优先**:有 CC 字幕的视频用 yt-dlp 直接抓字幕,跳过 whisper(BiliNote 的核心工程细节)
2. 换 `ggml-medium.bin` 提升术语准确率(转写时间约 ×3)
3. 步骤 2/3/6(下载视频流、关键帧、图注)尚未固化进 video2note.py,目前按本文档手动执行
