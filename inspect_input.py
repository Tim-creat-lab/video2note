# -*- coding: utf-8 -*-
"""inspect_input: 盘点输入目录,分类文件并给出建议处理路线

用法: venv/Scripts/python.exe inspect_input.py [目录]
默认读取 config.toml 的 video_dir(当前 C:/study/cs/视频)。

输出:文件分类清单 + 建议路线。最终决策由 AI 做出(见 AGENTS.md 步骤 0)。
"""
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CFG = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))

KINDS = {
    "video": {".mp4", ".mkv", ".flv", ".mov", ".avi", ".webm", ".ts", ".rmvb"},
    "audio": {".mp3", ".m4a", ".wav", ".aac", ".flac", ".ogg"},
    "subtitle": {".srt", ".ass", ".vtt"},
    "slides": {".pptx", ".ppt", ".pdf"},
    "text": {".txt", ".md", ".docx"},
    "image": {".jpg", ".jpeg", ".png", ".webp"},
}


def classify(path: Path) -> str:
    ext = path.suffix.lower()
    for kind, exts in KINDS.items():
        if ext in exts:
            return kind
    return "unknown"


def main():
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(CFG["paths"]["video_dir"])
    if not d.exists():
        sys.exit(f"输入目录不存在: {d}")

    found = {}
    links = []
    for p in sorted(d.iterdir()):
        if p.is_file():
            kind = classify(p)
            # 文本类文件可能是"扔进来的链接":探测其中的 URL
            if kind in ("text", "unknown"):
                try:
                    urls = re.findall(r"https?://[^\s\"'\]]+", p.read_text(encoding="utf-8", errors="ignore"))
                    video_urls = [u for u in urls if "bilibili.com" in u or "youtu" in u]
                    if video_urls:
                        links.extend(video_urls)
                        continue  # 含链接的文本不当普通材料处理
                except Exception:
                    pass
            found.setdefault(kind, []).append(
                {"name": p.name, "size_mb": round(p.stat().st_size / 1048576, 1)})

    print(f"输入目录: {d}\n")
    if not found and not links:
        print("(目录为空,等待用户放入文件)")
        return
    for kind, files in found.items():
        print(f"[{kind}] {len(files)} 个")
        for f in files:
            print(f"  - {f['name']} ({f['size_mb']}MB)")
    if links:
        print(f"[link] {len(links)} 个(在文本文件中发现)")
        for u in links:
            print(f"  - {u}")

    # 建议路线(供 AI 参考,不替代判断)
    print("\n建议路线:")
    if links:
        print("- 检测到视频链接:按链接输入处理(video2note.py <链接>),从步骤 1 开始")
    n_video = len(found.get("video", []))
    if n_video > 1:
        print(f"! 检测到 {n_video} 个视频,需向用户确认处理哪一个(或逐个处理)")
    if found.get("subtitle"):
        print("- 有字幕文件:跳过 Whisper,清洗为 transcript 格式(AGENTS.md 步骤 0-B)")
    elif found.get("video") or found.get("audio"):
        print("- 无字幕:走 Whisper 转写(video2note.py)")
    if found.get("slides"):
        print("- 有 PPT/PDF:作为讲义第二信息源,拆页后参与讲义生成与插图(步骤 0-C)")
    if found.get("unknown"):
        print("- 有未识别文件,请人工判断用途")


if __name__ == "__main__":
    main()
