# -*- coding: utf-8 -*-
"""video2note: 视频(B 站链接或本地文件) -> 音频 -> Whisper 转写稿

用法(优先级从高到低):
    venv/Scripts/python.exe video2note.py <B站链接或本地视频路径>
    venv/Scripts/python.exe video2note.py          # 读取 config.toml 的 [input]

本地视频默认放在 config.toml 的 video_dir(当前为 C:/study/cs/视频),
在 local_file 里只写文件名即可,也可写完整路径。

产物(输出到 <output_dir>/<视频名>/):
    audio.wav        16kHz 单声道(whisper 输入)
    transcript.txt   带 [mm:ss] 时间戳的逐句转写稿
    info.json        视频元信息(仅链接输入)

后续步骤(关键帧提取、图注、讲义生成)见 AGENTS.md 第 4 节。
"""
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV_PY = ROOT / "venv" / "Scripts" / "python.exe"
FFMPEG = ROOT / "ffmpeg" / "bin" / "ffmpeg.exe"
WHISPER = ROOT / "whisper" / "Release" / "whisper-cli.exe"
CFG = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd[:6]), "...", flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def is_url(s: str) -> bool:
    return s.startswith("http")


def resolve_input(arg):
    """返回 (是否链接, 产物目录名, 视频路径或URL)"""
    source = arg or CFG["input"]["url"] or CFG["input"]["local_file"]
    if not source:
        sys.exit("未指定输入:请命令行传入链接/视频路径,或在 config.toml 的 [input] 中填写")
    if is_url(source):
        # B 站 BV 号或 YouTube 视频 ID 作为产物目录名
        m = re.search(r"(BV[0-9A-Za-z]+)", source) or re.search(r"(?:v=|youtu\.be/)([\w-]{11})", source)
        return True, (m.group(1) if m else "video"), source
    p = Path(source)
    if not p.is_absolute():
        p = Path(CFG["paths"]["video_dir"]) / source
    if not p.exists():
        sys.exit(f"找不到本地视频: {p}")
    return False, p.stem, p


def transcribe(out: Path, media: Path):
    wav = out / "audio.wav"
    if not wav.exists():
        run([FFMPEG, "-y", "-i", media, "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", wav])
    transcript = out / "transcript.txt"
    if not transcript.exists():
        model = ROOT / CFG["asr"]["model"]
        run([WHISPER, "-m", model, "-f", wav, "-l", CFG["asr"]["language"],
             "-oj", "-of", str(out / "whisper_out"), "-t", str(CFG["asr"]["threads"])])
        data = json.load(open(out / "whisper_out.json", encoding="utf-8"))
        lines = []
        for seg in data["transcription"]:
            t = int(seg["offsets"]["from"] / 1000)
            lines.append(f"[{t // 60:02d}:{t % 60:02d}] {seg['text'].strip()}")
        transcript.write_text("\n".join(lines), encoding="utf-8")
    print("完成:", transcript)


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    is_link, name, target = resolve_input(arg)
    out = ROOT / CFG["paths"]["output_dir"] / name
    out.mkdir(parents=True, exist_ok=True)

    if is_link:
        info_file = out / "info.json"
        if not info_file.exists():
            run([VENV_PY, "-m", "yt_dlp", "-j", "--no-download", target],
                stdout=open(info_file, "w", encoding="utf-8"))
        info = json.load(open(info_file, encoding="utf-8"))
        print("标题:", info.get("title"), "| 时长:", round(info.get("duration", 0) / 60, 1), "分钟")
        m4a = out / "audio.m4a"
        if not m4a.exists():
            run([VENV_PY, "-m", "yt_dlp", "-f", "30280/bestaudio",
                 "--no-playlist", "-o", str(m4a), target])
        transcribe(out, m4a)
        print("\n提示:如需截图,再用 yt_dlp 下载视频流(命令见 AGENTS.md 步骤 2)")
    else:
        print("本地视频:", target)
        transcribe(out, Path(target))
        print(f"\n下一步: venv/Scripts/python.exe extract_keyframes.py \"{target}\" \"{out / 'frames'}\"")


if __name__ == "__main__":
    main()
