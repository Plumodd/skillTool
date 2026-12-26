#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""拉片脚本共用的运行时路径解析。

所有机器相关位置都由环境变量在调用时指定，技能目录内不写死任何绝对路径：
  PULL_BASE        拉片工程工作目录（帧、镜头表、报告的落盘根），默认当前目录
  PULL_INPUT       输入视频文件路径（必填）
  PULL_DOCX        待追加的参考 docx 路径（docx 脚本用）
  PULL_DOCIMGS     docx 配图目录（docx 脚本用）
  EDS_SKILL_DIR    editor_sdk（本地文档编辑插件）目录，由调用方指定
  IMAGEIO_FFMPEG_EXE  ffmpeg 二进制显式覆盖
"""
import os
import shutil
import sys


def workdir():
    return os.environ.get("PULL_BASE", ".")


def input_video():
    v = os.environ.get("PULL_INPUT")
    if not v:
        print("[x] 缺少输入视频：请设置环境变量 PULL_INPUT", file=sys.stderr)
        sys.exit(2)
    return v


def env_path(name, default=None):
    return os.environ.get(name, default)


def find_ffmpeg():
    exe = os.environ.get("IMAGEIO_FFMPEG_EXE")
    if exe and os.path.isfile(exe):
        return exe
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return None
