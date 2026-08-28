# -*- coding: utf-8 -*-
"""setup_tools: 检测并自动下载项目所需的全部工具(只下载/安装,绝不删除)

用法: venv/Scripts/python.exe setup_tools.py      (或任意 Python 3.11+ 直接运行)

检测项(缺失才下载,已存在则跳过):
    venv + Python 依赖 / ffmpeg / whisper.cpp / whisper 模型 / Node.js / Gemini CLI
适用于新机迁移:装好 Python 后运行本脚本即可补齐一切。
"""
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV_PY = ROOT / "venv" / "Scripts" / "python.exe"
GH_MIRRORS = ["https://ghfast.top/", "https://mirror.ghproxy.com/", ""]

DOWNLOADS = {
    "ffmpeg": {
        "check": ROOT / "ffmpeg" / "bin" / "ffmpeg.exe",
        "url": "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip",
        "min_size": 50_000_000,
    },
    "whisper": {
        "check": ROOT / "whisper" / "Release" / "whisper-cli.exe",
        "url": "https://github.com/ggml-org/whisper.cpp/releases/latest/download/whisper-bin-x64.zip",
        "min_size": 1_000_000,
    },
    "model": {
        "check": ROOT / "models" / "ggml-small.bin",
        "url": "https://hf-mirror.com/ggerganov/whisper.cpp/resolve/main/ggml-small.bin",
        "min_size": 400_000_000,
    },
}

PY_PKGS = ["yt-dlp", "scenedetect", "opencv-python-headless"]


def download(url: str, dest: Path, min_size: int):
    """依次尝试各镜像前缀,成功为止。已存在且合格的文件直接跳过。"""
    if dest.exists() and dest.stat().st_size >= min_size:
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    mirrors = ["https://hf-mirror.com/", "https://huggingface.co/"] if "huggingface" in url or "hf-mirror" in url else GH_MIRRORS
    for prefix in mirrors:
        u = url if not prefix else (prefix + url if "github.com" in url else url.replace("hf-mirror.com", prefix.split("//")[1].rstrip("/")))
        try:
            print(f"  下载 {u}")
            with urllib.request.urlopen(u, timeout=60) as r, open(dest, "wb") as f:
                shutil.copyfileobj(r, f, 1024 * 1024)
            if dest.stat().st_size >= min_size:
                print(f"  完成 {dest.name} ({dest.stat().st_size // 1048576}MB)")
                return True
            dest.unlink()
        except Exception as e:
            print(f"  失败: {type(e).__name__},换下一个源")
    return False


def ensure_zip_tool(name, info, subdir):
    target = info["check"]
    if target.exists():
        print(f"[OK] {name} 已存在")
        return
    print(f"[..] {name} 缺失,开始下载")
    tmp = ROOT / f"_dl_{name}.zip"
    if not download(info["url"], tmp, info["min_size"]):
        print(f"[!!] {name} 下载失败,请手动安装(见 README)")
        return
    out = ROOT / f"_dl_{name}"
    with zipfile.ZipFile(tmp) as z:
        z.extractall(out)
    # 解压后找到目标可执行文件所在的顶层目录,移动到位(不覆盖已有文件)
    (ROOT / subdir).mkdir(exist_ok=True)
    for item in out.iterdir():
        src = item
        if item.is_dir() and not (item / "bin" if name == "ffmpeg" else item / "Release").exists() and len(list(out.iterdir())) > 1:
            continue
        inner = item / ("bin" if name == "ffmpeg" else "Release")
        if item.is_dir() and inner.exists():
            src = item
            break
    for entry in src.iterdir():
        dst = ROOT / subdir / entry.name
        if not dst.exists():
            shutil.move(str(entry), dst)
    shutil.rmtree(out, ignore_errors=True)
    tmp.unlink()
    print(f"[OK] {name} 安装完成 -> {subdir}/")


def ensure_model(info):
    if info["check"].exists():
        print("[OK] whisper 模型已存在")
        return
    print("[..] whisper 模型缺失,开始下载(约 466MB)")
    if download(info["url"], info["check"], info["min_size"]):
        print("[OK] 模型下载完成")
    else:
        print("[!!] 模型下载失败,可手动从 hf-mirror.com 下载 ggml-small.bin 放入 models/")


def ensure_venv():
    if VENV_PY.exists():
        print("[OK] venv 已存在")
    else:
        print("[..] 创建 venv")
        subprocess.run([sys.executable, "-m", "venv", str(ROOT / "venv")], check=True)
    py = str(VENV_PY) if VENV_PY.exists() else sys.executable
    r = subprocess.run([py, "-c", "import yt_dlp, scenedetect, cv2"], capture_output=True)
    if r.returncode != 0:
        print("[..] 安装 Python 依赖")
        subprocess.run([py, "-m", "pip", "install", "-q"] + PY_PKGS, check=True)
    print("[OK] Python 依赖就绪")


def ensure_node_and_gemini():
    node = shutil.which("node") or (Path(r"C:\Program Files\nodejs\node.exe").exists() and r"C:\Program Files\nodejs\node.exe")
    if node:
        print("[OK] Node.js 已存在")
    else:
        print("[..] Node.js 缺失,尝试 winget 安装")
        r = subprocess.run(["winget", "install", "--id", "OpenJS.NodeJS.LTS", "-e",
                            "--accept-source-agreements", "--accept-package-agreements", "--silent"],
                           capture_output=True)
        print("[OK] Node.js 安装完成(需重开终端生效)" if r.returncode == 0
              else "[!!] winget 安装失败,请手动到 nodejs.org 安装 LTS 版")
        return
    gemini = shutil.which("gemini") or (Path.home() / "AppData/Roaming/npm/gemini.cmd").exists()
    if gemini:
        print("[OK] Gemini CLI 已存在")
    else:
        print("[..] 安装 Gemini CLI")
        npm = shutil.which("npm") or r"C:\Program Files\nodejs\npm.cmd"
        r = subprocess.run([npm, "install", "-g", "@google/gemini-cli"], capture_output=True)
        print("[OK] Gemini CLI 安装完成" if r.returncode == 0 else "[!!] 安装失败,请手动 npm install -g @google/gemini-cli")


def main():
    (ROOT / "input").mkdir(exist_ok=True)
    (ROOT / "output").mkdir(exist_ok=True)
    print(f"项目目录: {ROOT}\n")
    ensure_venv()
    ensure_zip_tool("ffmpeg", DOWNLOADS["ffmpeg"], "ffmpeg")
    ensure_zip_tool("whisper", DOWNLOADS["whisper"], "whisper")
    ensure_model(DOWNLOADS["model"])
    ensure_node_and_gemini()
    print("\n检测完成。本脚本只下载/安装,不会删除任何文件。")


if __name__ == "__main__":
    main()
