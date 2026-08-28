# -*- coding: utf-8 -*-
"""从课程视频提取关键帧:场景检测 -> 取每个场景末帧(PPT 完整态) -> 去重

用法: venv/Scripts/python.exe extract_keyframes.py <视频路径> <输出目录>
产物: <输出目录>/HHMMSS.jpg (按画面出现时间命名)
"""
import sys
import tomllib
from pathlib import Path

import cv2
from scenedetect import SceneManager, open_video
from scenedetect.detectors import ContentDetector

CFG = tomllib.loads((Path(__file__).resolve().parent / "config.toml").read_text(encoding="utf-8"))
MIN_SCENE_SEC = CFG["keyframes"]["min_scene_sec"]       # 短于此秒数的场景视为动画过渡,跳过
DEDUP_THRESHOLD = CFG["keyframes"]["dedup_threshold"]   # 相邻帧平均绝对差低于此值视为重复
CONTENT_THRESHOLD = CFG["keyframes"]["content_threshold"]  # 场景检测灵敏度,越小越敏感


def mean_abs_diff(a, b):
    a = cv2.resize(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), (160, 90)).astype("float32")
    b = cv2.resize(cv2.cvtColor(b, cv2.COLOR_BGR2GRAY), (160, 90)).astype("float32")
    return abs(a - b).mean() / 255.0


def main(video_path: str, out_dir: str):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    video = open_video(video_path)
    manager = SceneManager()
    manager.add_detector(ContentDetector(threshold=CONTENT_THRESHOLD, min_scene_len=15))
    manager.detect_scenes(video, show_progress=True)
    scenes = manager.get_scene_list()
    print(f"检测到 {len(scenes)} 个场景")

    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    saved, last_frame = 0, None

    for start, end in scenes:
        if (end - start).get_seconds() < MIN_SCENE_SEC:
            continue
        # 取场景结束前 0.5 秒的画面:动画播放完毕、尚未翻页
        t = max(start.get_seconds(), end.get_seconds() - 0.5)
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
        ok, frame = cap.read()
        if not ok:
            continue
        if last_frame is not None and mean_abs_diff(frame, last_frame) < DEDUP_THRESHOLD:
            continue
        last_frame = frame
        ts = int(t)
        name = f"{ts // 3600:02d}{ts % 3600 // 60:02d}{ts % 60:02d}.jpg"
        cv2.imwrite(str(out / name), frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        saved += 1

    cap.release()
    print(f"保存 {saved} 张关键帧 -> {out}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
